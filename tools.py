"""
flavor-lab-skill/tools.py

Atomic data-fetching tools for flavor research.
Each function does one thing: fetch data, normalize the format, return.
Agents are free to combine these however they need.
"""

import ast
import io
import json
import re
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────

SKILL_DIR          = Path(__file__).parent
FLAVORDB_FOODS_URL = "https://raw.githubusercontent.com/tarek-kerbedj/flavor_db2.0/master/flavordb.csv"
FLAVORDB_MOLS_URL  = "https://raw.githubusercontent.com/tarek-kerbedj/flavor_db2.0/master/molecules.csv"
FLAVORDB2_BASE     = "https://cosylab.iiitd.edu.in/flavordb2"
COCKTAILDB_BASE    = "https://www.thecocktaildb.com/api/json/v1/1"
PUBCHEM_BASE       = "https://pubchem.ncbi.nlm.nih.gov/rest"
USDA_BASE          = "https://api.nal.usda.gov/fdc/v1"

_CACHE = {}  # in-process cache to avoid re-downloading


# ─────────────────────────────────────────────
# 1. FlavorDB — ingredients and flavor molecules
# ─────────────────────────────────────────────

def load_flavordb():
    """
    Load the FlavorDB dataset. Reads from local CSV files if available,
    otherwise downloads and saves them for future use.

    Returns:
        (foods_df, mol_map)
        foods_df : pandas.DataFrame with columns: entity_id, alias, category, molecules
        mol_map  : dict mapping pubchem_id (str) -> {name: str, flavors: set[str]}
    """
    if "flavordb" in _CACHE:
        return _CACHE["flavordb"]

    try:
        import pandas as pd
    except ImportError:
        sys.exit("pandas is required: pip install pandas")

    local_foods = SKILL_DIR / "flavordb.csv"
    local_mols  = SKILL_DIR / "molecules.csv"

    if local_foods.exists() and local_mols.exists():
        foods_df = pd.read_csv(local_foods)
        mols_df  = pd.read_csv(local_mols)
    else:
        foods_df = pd.read_csv(io.StringIO(
            requests.get(FLAVORDB_FOODS_URL, timeout=20).text
        ))
        mols_df = pd.read_csv(io.StringIO(
            requests.get(FLAVORDB_MOLS_URL, timeout=20).text
        ))
        foods_df.to_csv(local_foods, index=False)
        mols_df.to_csv(local_mols, index=False)

    mol_map = {}
    for _, row in mols_df.iterrows():
        try:
            flavors = ast.literal_eval(str(row["flavor profile"]))
        except Exception:
            flavors = set()
        mol_map[str(row["pubchem id"])] = {
            "name":    row["common name"],
            "flavors": set(flavors) if isinstance(flavors, (set, list)) else set(),
        }

    _CACHE["flavordb"] = (foods_df, mol_map)
    return foods_df, mol_map


def get_molecules(food_name: str) -> dict:
    """
    Get all flavor molecules for a given ingredient.

    Args:
        food_name: Ingredient name in English. Supports partial match,
                   e.g. "coffee", "green tea", "jasmine".

    Returns:
        {
          "food":      str,         # matched name in the database
          "category":  str,         # ingredient category
          "count":     int,         # total number of molecules
          "molecules": {
            "<pubchem_id>": {
              "name":    str,
              "flavors": list[str]  # flavor descriptors e.g. ["floral", "sweet", "rose"]
            }, ...
          }
        }
        Returns None if ingredient is not found.
    """
    foods_df, mol_map = load_flavordb()

    mask = foods_df["alias"].str.lower().str.contains(food_name.lower(), na=False)
    rows = foods_df[mask]
    if rows.empty:
        return None

    row = rows.iloc[0]
    try:
        mol_ids = ast.literal_eval(str(row["molecules"]))
    except Exception:
        mol_ids = []

    molecules = {}
    for mid in mol_ids:
        try:
            mid_str = str(int(float(mid)))
        except Exception:
            continue
        if mid_str in mol_map:
            m = mol_map[mid_str]
            molecules[mid_str] = {
                "name":    m["name"],
                "flavors": sorted(m["flavors"]),
            }

    return {
        "food":      row["alias"],
        "category":  str(row["category"]),
        "count":     len(molecules),
        "molecules": molecules,
    }


def search_foods(query: str = "", category: str = "") -> list:
    """
    Search ingredients in FlavorDB by name or category.

    Args:
        query:    Partial name to search for (optional).
        category: Category filter (optional). Common values:
                  fruit, vegetable, spice, herb, meat, dairy, nut, seed,
                  flower, beverage, beverage-caffeinated, beverage-alcoholic,
                  grain, fungus, fish, essential-oil, plant

    Returns:
        List of {"food": str, "category": str, "molecule_count": int},
        sorted by molecule count descending.
    """
    foods_df, mol_map = load_flavordb()

    df = foods_df.copy()
    if query:
        df = df[df["alias"].str.lower().str.contains(query.lower(), na=False)]
    if category:
        df = df[df["category"].str.lower().str.contains(category.lower(), na=False)]

    results = []
    for _, row in df.iterrows():
        try:
            count = len(ast.literal_eval(str(row["molecules"])))
        except Exception:
            count = 0
        results.append({
            "food":           row["alias"],
            "category":       str(row["category"]),
            "molecule_count": count,
        })

    return sorted(results, key=lambda x: x["molecule_count"], reverse=True)


# ─────────────────────────────────────────────
# 2. FlavorDB2 website — richer, more up-to-date data
# ─────────────────────────────────────────────

def get_molecules_v2(food_name: str) -> dict:
    """
    Scrape flavor molecules from the FlavorDB2 website.
    More complete than the CSV (e.g. coffee has 269 molecules vs fewer in CSV).
    Slower due to network scraping — use get_molecules() first, fall back here
    when you need more coverage.

    Args:
        food_name: Ingredient name in English.

    Returns:
        Same format as get_molecules(), or None if not found.
    """
    headers = {"User-Agent": "Mozilla/5.0", "Referer": FLAVORDB2_BASE + "/"}

    r = requests.get(
        f"{FLAVORDB2_BASE}/entities",
        params={"entity": food_name},
        headers=headers,
        timeout=12,
    )
    if r.status_code != 200:
        return None

    data = r.json()
    if isinstance(data, str):
        data = json.loads(data)
    if not data:
        return None

    entity    = data[0]
    entity_id = entity["entity_id"]

    r2 = requests.get(
        f"{FLAVORDB2_BASE}/entity_details",
        params={"id": entity_id},
        headers=headers,
        timeout=15,
    )
    soup   = BeautifulSoup(r2.text, "html.parser")
    tables = soup.find_all("table")
    if len(tables) < 2:
        return None

    molecules = {}
    for row in tables[1].find_all("tr")[1:]:
        cols = row.find_all("td")
        if len(cols) < 3:
            continue
        name    = cols[0].text.strip()
        pub_id  = cols[1].text.strip()
        flavors = [f.strip() for f in re.sub(r"\s+", " ", cols[2].text).split(",")
                   if f.strip() and f.strip() != "Not Available"]
        molecules[pub_id] = {"name": name, "flavors": flavors}

    return {
        "food":      entity["entity_alias_readable"],
        "category":  entity["category_readable"],
        "count":     len(molecules),
        "molecules": molecules,
    }


# ─────────────────────────────────────────────
# 3. CocktailDB — cocktail recipes
# ─────────────────────────────────────────────

def get_cocktail(name: str) -> dict:
    """
    Look up a cocktail recipe by name.

    Args:
        name: Cocktail name, e.g. "negroni", "espresso martini", "mojito".

    Returns:
        {
          "name":         str,
          "category":     str,
          "glass":        str,
          "instructions": str,
          "ingredients":  [{"ingredient": str, "measure": str}, ...]
        }
        Returns None if not found.
    """
    r = requests.get(
        f"{COCKTAILDB_BASE}/search.php",
        params={"s": name},
        timeout=10,
    )
    drinks = r.json().get("drinks") or []
    if not drinks:
        return None

    d           = drinks[0]
    ingredients = []
    for i in range(1, 16):
        ing = d.get(f"strIngredient{i}")
        mea = d.get(f"strMeasure{i}")
        if ing and ing.strip():
            ingredients.append({
                "ingredient": ing.strip(),
                "measure":    (mea or "").strip(),
            })

    return {
        "name":         d["strDrink"],
        "category":     d.get("strCategory", ""),
        "glass":        d.get("strGlass", ""),
        "instructions": d.get("strInstructions", ""),
        "ingredients":  ingredients,
    }


def search_cocktails_by_ingredient(ingredient: str) -> list:
    """
    Find all cocktails that contain a given ingredient.

    Args:
        ingredient: e.g. "gin", "coffee", "lemon juice"

    Returns:
        [{"name": str, "id": str}, ...]
    """
    r      = requests.get(f"{COCKTAILDB_BASE}/filter.php", params={"i": ingredient}, timeout=10)
    drinks = r.json().get("drinks") or []
    return [{"name": d["strDrink"], "id": d["idDrink"]} for d in drinks]


# ─────────────────────────────────────────────
# 4. PubChem — single-molecule sensory data
# ─────────────────────────────────────────────

def get_molecule_sensory(pubchem_id: int) -> dict:
    """
    Get human sensory descriptions for a single molecule (taste, odor, appearance).

    Args:
        pubchem_id: PubChem CID, e.g. 2519 (caffeine), 6549 (linalool).

    Returns:
        {
          "cid":                  int,
          "name":                 str or None,
          "taste":                str or None,   # e.g. "Bitter taste"
          "odor":                 str or None,   # e.g. "Floral, woody"
          "physical_description": str or None,
        }
    """
    r = requests.get(
        f"{PUBCHEM_BASE}/pug_view/data/compound/{pubchem_id}/JSON",
        params={"heading": "Experimental Properties"},
        timeout=12,
    )
    result = {"cid": pubchem_id, "name": None, "taste": None,
              "odor": None, "physical_description": None}
    if r.status_code != 200:
        return result

    text = r.text
    for field, heading in [
        ("taste",                "Taste"),
        ("odor",                 "Odor"),
        ("physical_description", "Physical Description"),
    ]:
        match = re.search(
            rf'"TOCHeading":\s*"{heading}".*?"String":\s*"([^"]+)"',
            text, re.DOTALL,
        )
        if match:
            result[field] = match.group(1)[:200]

    name_match = re.search(r'"RecordTitle":\s*"([^"]+)"', text)
    if name_match:
        result["name"] = name_match.group(1)

    return result


def search_molecule_by_name(name: str) -> dict:
    """
    Look up a molecule by name to get its PubChem CID and basic properties.

    Args:
        name: Molecule name, e.g. "linalool", "caffeine", "vanillin".

    Returns:
        {"cid": int, "name": str, "formula": str, "smiles": str}
        Returns None if not found.
    """
    r = requests.get(
        f"{PUBCHEM_BASE}/pug/compound/name/{requests.utils.quote(name)}/JSON",
        timeout=10,
    )
    if r.status_code != 200:
        return None

    compounds = r.json().get("PC_Compounds", [])
    if not compounds:
        return None

    c       = compounds[0]
    cid     = c["id"]["id"]["cid"]
    formula = None
    smiles  = None

    for prop in c.get("props", []):
        label      = prop.get("urn", {}).get("label", "")
        name_field = prop.get("urn", {}).get("name", "")
        val        = prop.get("value", {})
        if label == "Molecular Formula":
            formula = val.get("sval")
        if label == "SMILES" and name_field == "Canonical":
            smiles = val.get("sval")

    return {"cid": cid, "name": name, "formula": formula, "smiles": smiles}


# ─────────────────────────────────────────────
# 5. USDA FoodData — nutrient and compound concentrations
# ─────────────────────────────────────────────

def get_food_composition(food_name: str, api_key: str = "DEMO_KEY") -> dict:
    """
    Get the nutritional composition of a food, including concentrations of
    compounds like caffeine, polyphenols, etc. from the USDA database.

    Args:
        food_name: e.g. "brewed coffee", "green tea", "whole milk"
        api_key:   USDA FoodData Central API key. Defaults to DEMO_KEY
                   (rate-limited). Get a free key at https://fdc.nal.usda.gov/

    Returns:
        {
          "food":      str,
          "fdc_id":    int,
          "nutrients": [{"name": str, "amount": float, "unit": str}, ...]
        }
        Returns None if not found.
    """
    r = requests.get(
        f"{USDA_BASE}/foods/search",
        params={"query": food_name, "dataType": "SR Legacy",
                "pageSize": 1, "api_key": api_key},
        timeout=12,
    )
    if r.status_code != 200:
        return None

    foods = r.json().get("foods", [])
    if not foods:
        return None

    f         = foods[0]
    nutrients = [
        {"name": n["nutrientName"], "amount": n.get("value", 0), "unit": n.get("unitName", "")}
        for n in f.get("foodNutrients", [])
        if n.get("value", 0) != 0
    ]

    return {"food": f["description"], "fdc_id": f["fdcId"], "nutrients": nutrients}


# ─────────────────────────────────────────────
# Quick smoke test — run this file directly to verify everything works
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("1. get_molecules:", end=" ")
    r = get_molecules("coffee")
    print(f"coffee — {r['count']} molecules  ✓")

    print("2. search_foods:", end=" ")
    r = search_foods(category="spice")
    print(f"{len(r)} spices found  ✓")

    print("3. get_cocktail:", end=" ")
    r = get_cocktail("negroni")
    print(f"{r['name']} — {len(r['ingredients'])} ingredients  ✓")

    print("4. get_molecule_sensory:", end=" ")
    r = get_molecule_sensory(2519)
    print(f"caffeine — taste='{r['taste']}'  ✓")

    print("5. get_food_composition:", end=" ")
    r = get_food_composition("brewed coffee")
    print(f"{r['food'][:40]} — {len(r['nutrients'])} nutrients  ✓")
