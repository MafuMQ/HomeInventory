import csv
import io as _io
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH  = "inventory.db"
CSV_PATH = "ingredients.csv"

# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    schema = Path("schema.sql").read_text()
    with get_db() as conn:
        conn.executescript(schema)
        conn.commit()


def seed_ingredients() -> None:
    csv_file = Path(CSV_PATH)
    if not csv_file.exists():
        return
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM ingredients").fetchone()
        if row["cnt"] > 0:
            return
        with open(csv_file, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = [
                (r["name"].strip(), r["unit"].strip(), float(r["price_per_unit"]))
                for r in reader
            ]
        conn.executemany(
            "INSERT INTO ingredients (name, unit, price_per_unit) VALUES (?, ?, ?)",
            rows,
        )
        conn.commit()


# ---------------------------------------------------------------------------
# Ingredient queries
# ---------------------------------------------------------------------------

def fetch_ingredients():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, name, unit, price_per_unit FROM ingredients ORDER BY name"
        ).fetchall()
    return [dict(r) for r in rows]


def insert_ingredient(name: str, unit: str, price_per_unit: float):
    with get_db() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO ingredients (name, unit, price_per_unit) VALUES (?, ?, ?)",
                (name, unit, price_per_unit),
            )
            conn.commit()
            return cur.lastrowid, None
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            return None, str(exc)


def update_ingredient(ing_id: int, name: str, unit: str, price_per_unit: float):
    with get_db() as conn:
        conn.execute(
            "UPDATE ingredients SET name = ?, unit = ?, price_per_unit = ? WHERE id = ?",
            (name, unit, price_per_unit, ing_id),
        )
        conn.commit()


def delete_ingredient(ing_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM ingredients WHERE id = ?", (ing_id,))
        conn.commit()


# ---------------------------------------------------------------------------
# Meal queries
# ---------------------------------------------------------------------------

def fetch_meals():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, name, description FROM meals ORDER BY name"
        ).fetchall()
    return [dict(r) for r in rows]


def fetch_meal_cost(meal_id: int):
    with get_db() as conn:
        meal = conn.execute(
            "SELECT id, name FROM meals WHERE id = ?", (meal_id,)
        ).fetchone()
        if not meal:
            return None
        rows = conn.execute(
            """
            SELECT
                i.name  AS ingredient_name,
                i.unit,
                mi.quantity,
                i.price_per_unit,
                ROUND(mi.quantity * i.price_per_unit, 4) AS line_cost
            FROM meal_ingredients mi
            JOIN ingredients i ON i.id = mi.ingredient_id
            WHERE mi.meal_id = ?
            ORDER BY i.name
            """,
            (meal_id,),
        ).fetchall()
    breakdown = [dict(r) for r in rows]
    total = round(sum(r["line_cost"] for r in breakdown), 4)
    return {"meal_name": meal["name"], "total": total, "breakdown": breakdown}


def fetch_meal_ingredients(meal_id: int):
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT i.id AS ingredient_id, i.name, i.unit, mi.quantity
            FROM meal_ingredients mi
            JOIN ingredients i ON i.id = mi.ingredient_id
            WHERE mi.meal_id = ?
            ORDER BY i.name
            """,
            (meal_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def insert_meal(name: str, description, ingredient_pairs):
    with get_db() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO meals (name, description) VALUES (?, ?)",
                (name, description),
            )
            meal_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO meal_ingredients (meal_id, ingredient_id, quantity) VALUES (?, ?, ?)",
                [(meal_id, ing_id, qty) for ing_id, qty in ingredient_pairs],
            )
            conn.commit()
            return meal_id, None
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            return None, str(exc)


def update_meal(meal_id: int, name: str, description, ingredient_pairs):
    with get_db() as conn:
        try:
            conn.execute(
                "UPDATE meals SET name = ?, description = ? WHERE id = ?",
                (name, description, meal_id),
            )
            conn.execute("DELETE FROM meal_ingredients WHERE meal_id = ?", (meal_id,))
            conn.executemany(
                "INSERT INTO meal_ingredients (meal_id, ingredient_id, quantity) VALUES (?, ?, ?)",
                [(meal_id, ing_id, qty) for ing_id, qty in ingredient_pairs],
            )
            conn.commit()
            return None
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            return str(exc)


def delete_meal(meal_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM meals WHERE id = ?", (meal_id,))
        conn.commit()


# ---------------------------------------------------------------------------
# Collection queries
# ---------------------------------------------------------------------------

def fetch_collections():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, person_name, period FROM collections ORDER BY person_name"
        ).fetchall()
    return [dict(r) for r in rows]


def fetch_collection_meals_list(collection_id: int):
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT m.id AS meal_id, m.name AS meal_name, cm.quantity
            FROM collection_meals cm
            JOIN meals m ON m.id = cm.meal_id
            WHERE cm.collection_id = ?
            ORDER BY m.name
            """,
            (collection_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def fetch_collection_cost(collection_id: int):
    with get_db() as conn:
        coll = conn.execute(
            "SELECT id, person_name, period FROM collections WHERE id = ?",
            (collection_id,),
        ).fetchone()
        if not coll:
            return None
        rows = conn.execute(
            """
            SELECT
                m.id   AS meal_id,
                m.name AS meal_name,
                cm.quantity AS meal_quantity,
                ROUND(SUM(mi.quantity * i.price_per_unit), 4)               AS meal_unit_cost,
                ROUND(cm.quantity * SUM(mi.quantity * i.price_per_unit), 4) AS meal_total_cost
            FROM collection_meals cm
            JOIN meals            m  ON m.id  = cm.meal_id
            JOIN meal_ingredients mi ON mi.meal_id = m.id
            JOIN ingredients      i  ON i.id  = mi.ingredient_id
            WHERE cm.collection_id = ?
            GROUP BY cm.meal_id, m.name, cm.quantity
            ORDER BY m.name
            """,
            (collection_id,),
        ).fetchall()
    breakdown = [dict(r) for r in rows]
    total = round(sum(r["meal_total_cost"] for r in breakdown), 4)
    return {
        "person_name": coll["person_name"],
        "period":      coll["period"],
        "total":       total,
        "breakdown":   breakdown,
    }


def insert_collection(person_name: str, period: str, meal_pairs):
    with get_db() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO collections (person_name, period) VALUES (?, ?)",
                (person_name, period),
            )
            coll_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO collection_meals (collection_id, meal_id, quantity) VALUES (?, ?, ?)",
                [(coll_id, meal_id, qty) for meal_id, qty in meal_pairs],
            )
            conn.commit()
            return coll_id, None
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            return None, str(exc)


def update_collection(coll_id: int, person_name: str, period: str, meal_pairs):
    with get_db() as conn:
        try:
            conn.execute(
                "UPDATE collections SET person_name = ?, period = ? WHERE id = ?",
                (person_name, period, coll_id),
            )
            conn.execute("DELETE FROM collection_meals WHERE collection_id = ?", (coll_id,))
            conn.executemany(
                "INSERT INTO collection_meals (collection_id, meal_id, quantity) VALUES (?, ?, ?)",
                [(coll_id, meal_id, qty) for meal_id, qty in meal_pairs],
            )
            conn.commit()
            return None
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            return str(exc)


def delete_collection(coll_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM collections WHERE id = ?", (coll_id,))
        conn.commit()


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

def export_ingredients_csv() -> str:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT name, unit, price_per_unit FROM ingredients ORDER BY name"
        ).fetchall()
    buf = _io.StringIO()
    w = csv.writer(buf)
    w.writerow(["name", "unit", "price_per_unit"])
    for r in rows:
        w.writerow([r["name"], r["unit"], r["price_per_unit"]])
    return buf.getvalue()


def export_meals_csv() -> str:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT name, description FROM meals ORDER BY name"
        ).fetchall()
    buf = _io.StringIO()
    w = csv.writer(buf)
    w.writerow(["name", "description"])
    for r in rows:
        w.writerow([r["name"], r["description"] or ""])
    return buf.getvalue()


def export_meal_ingredients_csv() -> str:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT m.name AS meal_name, i.name AS ingredient_name, mi.quantity
            FROM meal_ingredients mi
            JOIN meals       m ON m.id = mi.meal_id
            JOIN ingredients i ON i.id = mi.ingredient_id
            ORDER BY m.name, i.name
            """
        ).fetchall()
    buf = _io.StringIO()
    w = csv.writer(buf)
    w.writerow(["meal_name", "ingredient_name", "quantity"])
    for r in rows:
        w.writerow([r["meal_name"], r["ingredient_name"], r["quantity"]])
    return buf.getvalue()


def export_collections_csv() -> str:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT person_name, period FROM collections ORDER BY person_name"
        ).fetchall()
    buf = _io.StringIO()
    w = csv.writer(buf)
    w.writerow(["person_name", "period"])
    for r in rows:
        w.writerow([r["person_name"], r["period"]])
    return buf.getvalue()


def export_collection_meals_csv() -> str:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT c.person_name, c.period, m.name AS meal_name, cm.quantity
            FROM collection_meals cm
            JOIN collections c ON c.id = cm.collection_id
            JOIN meals       m ON m.id = cm.meal_id
            ORDER BY c.person_name, c.period, m.name
            """
        ).fetchall()
    buf = _io.StringIO()
    w = csv.writer(buf)
    w.writerow(["person_name", "period", "meal_name", "quantity"])
    for r in rows:
        w.writerow([r["person_name"], r["period"], r["meal_name"], r["quantity"]])
    return buf.getvalue()


# ---------------------------------------------------------------------------
# CSV import
# ---------------------------------------------------------------------------

def import_ingredients_csv(content: str):
    """Replace ALL data with new ingredients. Returns (count, error)."""
    content = content.lstrip("\ufeff")
    rows = []
    for r in csv.DictReader(_io.StringIO(content)):
        try:
            rows.append((r["name"].strip(), r["unit"].strip(), float(r["price_per_unit"])))
        except (KeyError, ValueError) as exc:
            return 0, f"Invalid row: {exc}"
    with get_db() as conn:
        try:
            conn.execute("DELETE FROM collection_meals")
            conn.execute("DELETE FROM collections")
            conn.execute("DELETE FROM meal_ingredients")
            conn.execute("DELETE FROM meals")
            conn.execute("DELETE FROM ingredients")
            conn.executemany(
                "INSERT INTO ingredients (name, unit, price_per_unit) VALUES (?, ?, ?)",
                rows,
            )
            conn.commit()
            return len(rows), None
        except Exception as exc:
            conn.rollback()
            return 0, str(exc)


def import_meals_csv(meals_content: str, meal_ings_content: str):
    """Replace meals & collections from CSV. Ingredients must exist. Returns (count, error)."""
    meals_content     = meals_content.lstrip("\ufeff")
    meal_ings_content = meal_ings_content.lstrip("\ufeff")
    meal_rows = []
    for r in csv.DictReader(_io.StringIO(meals_content)):
        try:
            meal_rows.append((r["name"].strip(), r.get("description", "").strip()))
        except KeyError as exc:
            return 0, f"Invalid meals row: {exc}"
    mi_rows = []
    for r in csv.DictReader(_io.StringIO(meal_ings_content)):
        try:
            mi_rows.append((
                r["meal_name"].strip(),
                r["ingredient_name"].strip(),
                float(r["quantity"]),
            ))
        except (KeyError, ValueError) as exc:
            return 0, f"Invalid meal_ingredients row: {exc}"
    with get_db() as conn:
        try:
            ing_map = {
                r["name"]: r["id"]
                for r in conn.execute("SELECT id, name FROM ingredients").fetchall()
            }
            if not ing_map:
                return 0, "No ingredients in database — import ingredients first."
            conn.execute("DELETE FROM collection_meals")
            conn.execute("DELETE FROM collections")
            conn.execute("DELETE FROM meal_ingredients")
            conn.execute("DELETE FROM meals")
            meal_id_map = {}
            for name, desc in meal_rows:
                cur = conn.execute(
                    "INSERT INTO meals (name, description) VALUES (?, ?)", (name, desc)
                )
                meal_id_map[name] = cur.lastrowid
            pairs = []
            for meal_name, ing_name, qty in mi_rows:
                meal_id = meal_id_map.get(meal_name)
                ing_id  = ing_map.get(ing_name)
                if not meal_id:
                    conn.rollback()
                    return 0, f"Meal not found in meals.csv: {meal_name!r}"
                if not ing_id:
                    conn.rollback()
                    return 0, f"Ingredient not in database: {ing_name!r}"
                pairs.append((meal_id, ing_id, qty))
            conn.executemany(
                "INSERT INTO meal_ingredients (meal_id, ingredient_id, quantity) VALUES (?, ?, ?)",
                pairs,
            )
            conn.commit()
            return len(meal_rows), None
        except Exception as exc:
            conn.rollback()
            return 0, str(exc)


def import_collections_csv(colls_content: str, coll_meals_content: str):
    """Replace collections from CSV. Meals must exist. Returns (count, error)."""
    colls_content      = colls_content.lstrip("\ufeff")
    coll_meals_content = coll_meals_content.lstrip("\ufeff")
    coll_rows = []
    for r in csv.DictReader(_io.StringIO(colls_content)):
        try:
            coll_rows.append((r["person_name"].strip(), r["period"].strip()))
        except KeyError as exc:
            return 0, f"Invalid collections row: {exc}"
    cm_rows = []
    for r in csv.DictReader(_io.StringIO(coll_meals_content)):
        try:
            cm_rows.append((
                r["person_name"].strip(),
                r["period"].strip(),
                r["meal_name"].strip(),
                float(r["quantity"]),
            ))
        except (KeyError, ValueError) as exc:
            return 0, f"Invalid collection_meals row: {exc}"
    with get_db() as conn:
        try:
            meal_map = {
                r["name"]: r["id"]
                for r in conn.execute("SELECT id, name FROM meals").fetchall()
            }
            if not meal_map:
                return 0, "No meals in database — import meals first."
            conn.execute("DELETE FROM collection_meals")
            conn.execute("DELETE FROM collections")
            coll_id_map = {}
            for person_name, period in coll_rows:
                cur = conn.execute(
                    "INSERT INTO collections (person_name, period) VALUES (?, ?)",
                    (person_name, period),
                )
                coll_id_map[(person_name, period)] = cur.lastrowid
            pairs = []
            for person_name, period, meal_name, qty in cm_rows:
                coll_id = coll_id_map.get((person_name, period))
                meal_id = meal_map.get(meal_name)
                if not coll_id:
                    conn.rollback()
                    return 0, f"Collection not found in CSV: {person_name!r} / {period!r}"
                if not meal_id:
                    conn.rollback()
                    return 0, f"Meal not in database: {meal_name!r}"
                pairs.append((coll_id, meal_id, qty))
            conn.executemany(
                "INSERT INTO collection_meals (collection_id, meal_id, quantity) VALUES (?, ?, ?)",
                pairs,
            )
            conn.commit()
            return len(coll_rows), None
        except Exception as exc:
            conn.rollback()
            return 0, str(exc)
