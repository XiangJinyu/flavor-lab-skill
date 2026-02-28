# flavor-lab-skill

A Claude Code skill for flavor research and recipe development.
Analyze ingredients at the molecular level to build better recipes —
cocktails, milk tea, bubble tea, coffee drinks, lattes, sauces, spice blends, dishes, and more.

## What it does

- **Flavor pairing** — find which ingredients share flavor molecules and pair well together
- **Recipe analysis** — understand why a recipe works (or doesn't) at the molecular level
- **Ingredient substitution** — find the closest replacement when an ingredient is unavailable
- **Flavor gap filling** — given a recipe, suggest what to add to achieve a target flavor (floral, smoky, fruity, etc.)
- **Cocktail lookup** — fetch recipes from CocktailDB and analyze them molecularly
- **Full-database scan** — search across 935 ingredients to find the best match for any flavor goal

## Data sources

| Source | What it provides |
|---|---|
| [FlavorDB](https://cosylab.iiitd.edu.in/flavordb2/) | 935 ingredients × 1,791 flavor molecules (local CSV, no network needed) |
| [FlavorDB2](https://cosylab.iiitd.edu.in/flavordb2/) | Live scrape for richer molecule data |
| [CocktailDB](https://www.thecocktaildb.com/) | 600+ cocktail recipes with ingredients and measures |
| [PubChem](https://pubchem.ncbi.nlm.nih.gov/) | Human sensory descriptions per molecule (taste, odor) |
| [USDA FoodData](https://fdc.nal.usda.gov/) | Compound concentrations in real foods (caffeine, polyphenols, etc.) |

## Installation

```bash
# Clone into your Claude skills directory
git clone https://github.com/your-username/flavor-lab-skill ~/.claude/skills/flavor-lab-skill

# Install Python dependencies
pip install requests pandas beautifulsoup4
```

The FlavorDB CSV files are bundled — no API keys required to get started.

## Usage

Once installed, Claude Code will automatically load this skill when you ask
flavor or recipe-related questions. You can also invoke it manually:

```
/flavor-lab-skill
```

### Example prompts

**Cocktails**
> "My Negroni is too bitter. What can I add to bring in some citrus notes without breaking the recipe?"

> "Design a coffee cocktail that pairs well with dark chocolate."

> "What ingredients share the most flavor molecules with Campari?"

**Milk tea / bubble tea**
> "I want to make a jasmine milk tea. How compatible is jasmine with black tea and milk?"

> "What can I add to my brown sugar boba to give it a subtle floral note?"

**Coffee**
> "My latte is too bitter. Which floral ingredient has the highest molecular compatibility with espresso?"

> "What spice would complement a cold brew the most based on shared flavor molecules?"

**General recipe development**
> "Find the best herb to pair with lamb based on shared flavor molecules."

> "I'm designing a smoky BBQ sauce. Which fruit has the most shared molecules with smoked paprika?"

> "Substitute for truffle in a pasta dish — what has the closest flavor profile?"

## How it works

Every ingredient contains dozens to hundreds of volatile organic compounds.
When two ingredients share many of the same molecules, they tend to pair well —
this is the [flavor pairing hypothesis](https://en.wikipedia.org/wiki/Flavor_pairing)
used by chefs like Heston Blumenthal and researchers in molecular gastronomy.

This skill gives Claude access to the raw molecular data and lets it reason
freely: computing set intersections, filtering by flavor descriptor keywords
(floral, smoky, sweet, bitter…), scanning the full database, and combining
multiple data sources to produce grounded, molecular-level recommendations.

### Example output

```
Passionfruit × Latte compatibility: 25% (69 shared molecules)

Key shared molecules (flavor bridge):
  Geranyl Acetate  [floral, rose, waxy]
  Geraniol         [floral, rose, citrus]
  1-Hexanol        [green, herbaceous]

New floral molecules passionfruit would add: 27
  Beta-Ionone             [violet, flower, floral]   ← highlight
  2-Cyclohexylethyl acetate [rose]
  3-Phenylpropanoic acid  [rose, sweet]

Sweet molecules that also help mask bitterness: 17

Recommendation: add 10–15 ml passionfruit pulp (not juice — you want
the seeds for texture and full aroma). Replaces part of the sugar syrup,
so adjust sweetness down slightly.
```

## File structure

```
flavor-lab-skill/
├── SKILL.md        # Skill instructions loaded by Claude
├── tools.py        # Atomic data-fetching functions
├── flavordb.csv    # 935 ingredients (bundled, ~460 KB)
├── molecules.csv   # 1,791 flavor molecules (bundled, ~140 KB)
└── README.md
```

## Tools reference

| Function | Data source | Description |
|---|---|---|
| `get_molecules(food)` | FlavorDB CSV | All flavor molecules for an ingredient |
| `search_foods(query, category)` | FlavorDB CSV | Search ingredients by name or category |
| `get_molecules_v2(food)` | FlavorDB2 (live) | Richer molecule data via web scrape |
| `get_cocktail(name)` | CocktailDB API | Cocktail recipe with ingredients and measures |
| `search_cocktails_by_ingredient(ing)` | CocktailDB API | Find cocktails containing an ingredient |
| `get_molecule_sensory(cid)` | PubChem API | Taste, odor, and physical description of a molecule |
| `search_molecule_by_name(name)` | PubChem API | Look up a molecule's CID, formula, and SMILES |
| `get_food_composition(food)` | USDA FoodData API | Nutrient and compound concentrations |

## Limitations

- FlavorDB records molecular **presence**, not concentration — it tells you
  what's in an ingredient, not how much
- High shared-molecule count = likely compatibility, not a guarantee
  — always validate with real tasting
- Taste perception is nonlinear; suggested ratios need human calibration
- Some niche ingredients (certain Asian herbs, regional spices) may be absent
  from the database

## Related

- [FlavorDB2 paper (2024)](https://pubmed.ncbi.nlm.nih.gov/39318152/)
- [Flavor pairing hypothesis — Wikipedia](https://en.wikipedia.org/wiki/Flavor_pairing)
- [Anthropic Claude Code skills documentation](https://code.claude.com/docs/en/skills)
