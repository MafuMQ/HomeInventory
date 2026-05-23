# Home Inventory — Meal Cost Calculator

A local web app for tracking ingredient prices, building meals, and calculating the cost of meal plans per person and period.

Built with [Plotly Dash](https://dash.plotly.com/) and SQLite.

---

## Features

| Tab | What it does |
|---|---|
| **Ingredients** | View, edit, add, and delete ingredients with price-per-unit. Live bar chart of prices. |
| **Meals & Cost** | Create meals from ingredients. Edit or delete existing meals. Cost breakdown with charts. |
| **Collections** | Group meals into collections per person and period (day / week / month / quarter / year). Cost breakdown per collection. |
| **Import / Export** | Export any table to CSV for backup. Re-import CSVs to restore data. |

### Create / Edit UX
- Meals and collections are created through expandable forms (hidden by default, toggled by a button).
- Ingredient and meal lists inside forms support inline quantity editing and individual removal.

---

## Setup

**Requirements:** Python 3.11+

```bash
# 1. Clone / download the repo
cd HomeInventory

# 2. Install dependencies
pip install dash pandas plotly

# 3. Run
python app.py
```

Open **http://127.0.0.1:8050/** in your browser.

---

## Project Structure

```
HomeInventory/
├── app.py          # Entry point — initialises Dash, DB, and layout
├── db.py           # All SQLite logic: CRUD, CSV export/import
├── layout.py       # All tab layouts and component helpers
├── callbacks.py    # All Dash callbacks
├── styles.py       # Shared CSS-in-Python style dictionaries
├── schema.sql      # Database schema (auto-applied on first run)
├── prices.csv      # Seed data — 20 ingredients loaded on first run
└── inventory.db    # SQLite database (created automatically, git-ignored)
```

---

## Database Schema

```
ingredients       id, name, unit, price_per_unit
meals             id, name, description
meal_ingredients  meal_id, ingredient_id, quantity
collections       id, person_name, period
collection_meals  collection_id, meal_id, quantity
```

Foreign keys are enforced. Deleting an ingredient cascades to `meal_ingredients`; deleting a meal cascades to `meal_ingredients` and `collection_meals`.

---

## Import / Export

All five tables can be exported individually as CSV from the **Import / Export** tab.

Re-importing follows a strict dependency order:

1. **Ingredients** (`ingredients.csv`) — required first; re-importing clears all downstream data.
2. **Meals** (`meals.csv` + `meal_ingredients.csv`) — both files required together; requires ingredients to exist in the database.
3. **Collections** (`collections.csv` + `collection_meals.csv`) — both files required together; requires meals to exist in the database.

CSV column reference:

| File | Columns |
|---|---|
| `ingredients.csv` | `name, unit, price_per_unit` |
| `meals.csv` | `name, description` |
| `meal_ingredients.csv` | `meal_name, ingredient_name, quantity` |
| `collections.csv` | `person_name, period` |
| `collection_meals.csv` | `person_name, period, meal_name, quantity` |

---

## Currency

All prices are displayed in **South African Rand (R)**.
