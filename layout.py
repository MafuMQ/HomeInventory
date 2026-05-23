import pandas as pd
import plotly.express as px
from dash import dash_table, dcc, html

from db import fetch_collections, fetch_ingredients, fetch_meals
from styles import (
    BTN, BTN_GREEN, BTN_RED, BTN_GRAY,
    CARD, INPUT_STYLE,
    EDIT_CARD_HIDDEN, EDIT_COLL_HIDDEN,
)

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _ing_list_items(ing_list):
    if not ing_list:
        return html.P("No ingredients added yet.", style={"color": "#888", "margin": 0})
    return html.Ul(
        [html.Li(f"{item['name']} — {item['quantity']} {item['unit']}") for item in ing_list],
        style={"margin": 0, "paddingLeft": "1.5rem"},
    )


def _create_ing_list_items(ing_list):
    """Interactive ingredient list for the Create Meal tab."""
    if not ing_list:
        return html.P("No ingredients added yet.", style={"color": "#888", "margin": 0})
    rows = []
    for item in ing_list:
        ing_id = item["ingredient_id"]
        rows.append(html.Div([
            html.Span(item["name"],
                      style={"flex": "1", "fontWeight": "500", "minWidth": "80px"}),
            dcc.Input(
                id={"type": "create-ing-qty", "index": ing_id},
                type="number", value=item["quantity"],
                min=0.001, step=0.001,
                style={"width": "80px", "padding": "5px 8px", "borderRadius": "4px",
                       "border": "1px solid #ccc", "fontSize": "0.9rem"},
            ),
            html.Span(item["unit"],
                      style={"color": "#6b7280", "minWidth": "36px",
                             "fontSize": "0.85rem"}),
            html.Button(
                "✕",
                id={"type": "create-ing-rm", "index": ing_id},
                n_clicks=0,
                style={**BTN_RED, "padding": "3px 9px", "fontSize": "0.82rem",
                       "lineHeight": "1"},
            ),
        ], style={"display": "flex", "alignItems": "center", "gap": "8px",
                  "padding": "6px 0", "borderBottom": "1px solid #f0f4f8"}))
    return html.Div(rows)


def _coll_meal_list_items(meal_list):
    if not meal_list:
        return html.P("No meals added yet.", style={"color": "#888", "margin": 0})
    return html.Ul(
        [html.Li(f"{item['meal_name']} × {item['quantity']}") for item in meal_list],
        style={"margin": 0, "paddingLeft": "1.5rem"},
    )

def _edit_ing_list_items(ing_list):
    """Interactive ingredient list for the Edit Meal panel."""
    if not ing_list:
        return html.P("No ingredients added yet.", style={"color": "#888", "margin": 0})
    rows = []
    for item in ing_list:
        ing_id = item["ingredient_id"]
        rows.append(html.Div([
            html.Span(item["name"],
                      style={"flex": "1", "fontWeight": "500", "minWidth": "80px"}),
            dcc.Input(
                id={"type": "edit-ing-qty", "index": ing_id},
                type="number", value=item["quantity"],
                min=0.001, step=0.001,
                style={"width": "80px", "padding": "5px 8px", "borderRadius": "4px",
                       "border": "1px solid #ccc", "fontSize": "0.9rem"},
            ),
            html.Span(item["unit"],
                      style={"color": "#6b7280", "minWidth": "36px",
                             "fontSize": "0.85rem"}),
            html.Button(
                "\u2715",
                id={"type": "edit-ing-rm", "index": ing_id},
                n_clicks=0,
                style={**BTN_RED, "padding": "3px 9px", "fontSize": "0.82rem",
                       "lineHeight": "1"},
            ),
        ], style={"display": "flex", "alignItems": "center", "gap": "8px",
                  "padding": "6px 0", "borderBottom": "1px solid #f0f4f8"}))
    return html.Div(rows)


def _edit_coll_meal_list_items(meal_list):
    """Interactive meal list for the Edit Collection panel."""
    if not meal_list:
        return html.P("No meals added yet.", style={"color": "#888", "margin": 0})
    rows = []
    for item in meal_list:
        meal_id = item["meal_id"]
        rows.append(html.Div([
            html.Span(item["meal_name"],
                      style={"flex": "1", "fontWeight": "500", "minWidth": "80px"}),
            dcc.Input(
                id={"type": "edit-coll-meal-qty", "index": meal_id},
                type="number", value=item["quantity"],
                min=1, step=1,
                style={"width": "70px", "padding": "5px 8px", "borderRadius": "4px",
                       "border": "1px solid #ccc", "fontSize": "0.9rem"},
            ),
            html.Button(
                "\u2715",
                id={"type": "edit-coll-meal-rm", "index": meal_id},
                n_clicks=0,
                style={**BTN_RED, "padding": "3px 9px", "fontSize": "0.82rem",
                       "lineHeight": "1"},
            ),
        ], style={"display": "flex", "alignItems": "center", "gap": "8px",
                  "padding": "6px 0", "borderBottom": "1px solid #f0f4f8"}))
    return html.Div(rows)


def _create_coll_meal_list_items(meal_list):
    """Interactive meal list for the Create Collection form."""
    if not meal_list:
        return html.P("No meals added yet.", style={"color": "#888", "margin": 0})
    rows = []
    for item in meal_list:
        meal_id = item["meal_id"]
        rows.append(html.Div([
            html.Span(item["meal_name"],
                      style={"flex": "1", "fontWeight": "500", "minWidth": "80px"}),
            dcc.Input(
                id={"type": "create-coll-meal-qty", "index": meal_id},
                type="number", value=item["quantity"],
                min=1, step=1,
                style={"width": "70px", "padding": "5px 8px", "borderRadius": "4px",
                       "border": "1px solid #ccc", "fontSize": "0.9rem"},
            ),
            html.Button(
                "\u2715",
                id={"type": "create-coll-meal-rm", "index": meal_id},
                n_clicks=0,
                style={**BTN_RED, "padding": "3px 9px", "fontSize": "0.82rem",
                       "lineHeight": "1"},
            ),
        ], style={"display": "flex", "alignItems": "center", "gap": "8px",
                  "padding": "6px 0", "borderBottom": "1px solid #f0f4f8"}))
    return html.Div(rows)

# ---------------------------------------------------------------------------
# Tab builders
# ---------------------------------------------------------------------------

def _ings_bar(ingredients):
    df = pd.DataFrame(ingredients) if ingredients else pd.DataFrame(
        columns=["id", "name", "unit", "price_per_unit"]
    )
    bar = px.bar(
        df.sort_values("price_per_unit"),
        x="price_per_unit", y="name", orientation="h",
        title="Price per Unit",
        labels={"price_per_unit": "Price (R)", "name": ""},
        color="price_per_unit", color_continuous_scale="Blues",
    )
    bar.update_layout(coloraxis_showscale=False, height=530, margin=dict(l=160, t=50))
    return bar


def _ingredients_tab():
    ingredients = fetch_ingredients()
    _input = {
        **INPUT_STYLE,
        "width": "auto",
        "marginBottom": 0,
        "flex": "1",
        "minWidth": "120px",
    }
    return html.Div([
        html.Div(style=CARD, children=[
            html.H2("All Ingredients", style={"marginBottom": "1rem"}),
            dash_table.DataTable(
                id="ingredients-table",
                data=ingredients,
                columns=[
                    {"name": "ID",               "id": "id",             "editable": False},
                    {"name": "Name",             "id": "name",           "editable": True},
                    {"name": "Unit",             "id": "unit",           "editable": True},
                    {"name": "Price / Unit (R)", "id": "price_per_unit", "editable": True,
                     "type": "numeric"},
                ],
                editable=True,
                row_deletable=True,
                sort_action="native",
                page_size=20,
                style_cell={"textAlign": "left", "padding": "8px"},
                style_header={"fontWeight": "bold", "backgroundColor": "#f0f4f8"},
                style_data_conditional=[{
                    "if": {"column_id": "id"},
                    "color": "#9ca3af",
                    "fontStyle": "italic",
                }],
            ),
            html.Div([
                html.Button("Save Changes", id="save-ings-btn",
                            style={**BTN_GREEN, "marginTop": "1rem"}),
                html.Span(id="ings-save-msg", style={"marginLeft": "1rem",
                                                      "lineHeight": "2.4rem"}),
            ]),
            html.Hr(style={"margin": "1.5rem 0"}),
            html.H3("Add New Ingredient", style={"marginBottom": "0.8rem",
                                                  "fontSize": "1rem", "fontWeight": "600"}),
            html.Div([
                dcc.Input(id="new-ing-name",  type="text",   placeholder="Name *",
                          style=_input),
                dcc.Input(id="new-ing-unit",  type="text",   placeholder="Unit *",
                          style={**_input, "maxWidth": "120px"}),
                dcc.Input(id="new-ing-price", type="number", placeholder="Price/unit *",
                          min=0, step=0.01, style={**_input, "maxWidth": "140px"}),
                html.Button("Add", id="add-ing-row-btn", style=BTN_GREEN),
            ], style={"display": "flex", "gap": "8px", "alignItems": "center",
                      "flexWrap": "wrap"}),
            html.Span(id="add-ing-row-msg",
                      style={"display": "block", "marginTop": "0.5rem"}),
        ]),
        html.Div(style=CARD, children=[
            dcc.Graph(id="ings-bar-chart", figure=_ings_bar(ingredients)),
        ]),
    ])



def _meals_tab(stored_ings=None):
    stored_ings = stored_ings or []
    meals = fetch_meals()
    ingredients = fetch_ingredients()
    cost_options = [{"label": m["name"], "value": m["id"]} for m in meals]
    ing_options  = [{"label": f"{i['name']} ({i['unit']})", "value": i["id"]}
                    for i in ingredients]
    return html.Div([
        html.Div(id="create-meal-form", style={"display": "none"}, children=[
        html.Div(style={**CARD, "maxWidth": "660px"}, children=[
            html.H2("Create New Meal", style={"marginBottom": "1.2rem"}),
            html.Label("Meal Name *", style={"fontWeight": "600"}),
            dcc.Input(id="new-meal-name", type="text",
                      placeholder="e.g. Pasta Carbonara", style=INPUT_STYLE),
            html.Label("Description", style={"fontWeight": "600"}),
            dcc.Textarea(id="new-meal-desc", placeholder="Optional…",
                         style={**INPUT_STYLE, "height": "70px", "resize": "vertical"}),
            html.Label("Add Ingredient", style={"fontWeight": "600"}),
            html.Div([
                dcc.Dropdown(id="ing-select", options=ing_options,
                             placeholder="Select ingredient…",
                             style={"flex": "1", "minWidth": "0"}),
                dcc.Input(id="ing-qty", type="number", placeholder="Qty",
                          min=0.001, step=0.001, value=1,
                          style={"width": "90px", "padding": "8px",
                                 "borderRadius": "5px", "border": "1px solid #ccc"}),
                html.Button("Add", id="add-ing-btn", n_clicks=0, style=BTN_GREEN),
            ], style={"display": "flex", "gap": "10px", "alignItems": "center",
                      "marginBottom": "12px"}),
            html.Div(id="ing-list-display",
                     children=_create_ing_list_items(stored_ings),
                     style={"background": "#f9fafb", "borderRadius": "6px",
                            "padding": "10px", "minHeight": "50px", "marginBottom": "14px"}),
            html.Button("Create Meal", id="create-meal-btn", n_clicks=0, style=BTN),
            html.Div(id="create-meal-msg", style={"marginTop": "10px", "fontWeight": "600"}),
        ]),
        ]),  # end create-meal-form
        # ── Meals table ──────────────────────────────────────────────────────
        html.Div(style=CARD, children=[
            html.H2("All Meals", style={"marginBottom": "1rem"}),
            html.Div([
                html.Button("＋  Create New Meal", id="toggle-create-meal-btn",
                            n_clicks=0, style={**BTN_GREEN, "marginRight": "8px"}),
                html.Button("✏️  Edit Selected", id="edit-meal-btn", n_clicks=0,
                            disabled=True,
                            style={**BTN, "marginRight": "8px", "opacity": "0.45"}),
                html.Button("🗑️  Delete Selected", id="delete-meal-btn", n_clicks=0,
                            disabled=True, style={**BTN_RED, "opacity": "0.45"}),
            ], style={"marginBottom": "1rem"}),
            dash_table.DataTable(
                id="meals-table", data=meals,
                columns=[
                    {"name": "ID",          "id": "id"},
                    {"name": "Name",        "id": "name"},
                    {"name": "Description", "id": "description"},
                ],
                row_selectable="single", selected_rows=[], sort_action="native",
                style_cell={"textAlign": "left", "padding": "8px"},
                style_header={"fontWeight": "bold", "backgroundColor": "#f0f4f8"},
                style_data_conditional=[{
                    "if": {"state": "selected"},
                    "backgroundColor": "#dbeafe", "border": "1px solid #2563eb",
                }],
            ),
            dcc.ConfirmDialog(id="delete-confirm", message=""),
            html.Div(id="meals-action-msg", style={"marginTop": "10px", "fontWeight": "600"}),
        ]),
        # ── Edit panel ───────────────────────────────────────────────────────
        html.Div(id="edit-panel", style=EDIT_CARD_HIDDEN, children=[
            html.H2("Edit Meal", style={"marginBottom": "1.2rem"}),
            html.Label("Meal Name *", style={"fontWeight": "600"}),
            dcc.Input(id="edit-meal-name", type="text", style=INPUT_STYLE),
            html.Label("Description", style={"fontWeight": "600"}),
            dcc.Textarea(id="edit-meal-desc",
                         style={**INPUT_STYLE, "height": "70px", "resize": "vertical"}),
            html.Label("Add / Update Ingredient", style={"fontWeight": "600"}),
            html.Div([
                dcc.Dropdown(id="edit-ing-select", options=ing_options,
                             placeholder="Select ingredient…",
                             style={"flex": "1", "minWidth": "0"}),
                dcc.Input(id="edit-ing-qty", type="number", placeholder="Qty",
                          min=0.001, step=0.001, value=1,
                          style={"width": "90px", "padding": "8px",
                                 "borderRadius": "5px", "border": "1px solid #ccc"}),
                html.Button("Add", id="edit-add-ing-btn", n_clicks=0, style=BTN_GREEN),
            ], style={"display": "flex", "gap": "10px", "alignItems": "center",
                      "marginBottom": "12px"}),
            html.Div(id="edit-ing-list-display",
                     style={"background": "#f9fafb", "borderRadius": "6px",
                            "padding": "10px", "minHeight": "50px", "marginBottom": "14px"}),
            html.Div([
                html.Button("Save Changes", id="save-edit-btn", n_clicks=0,
                            style={**BTN, "marginRight": "8px"}),
                html.Button("Cancel", id="cancel-edit-btn", n_clicks=0, style=BTN_GRAY),
            ]),
            html.Div(id="edit-meal-msg", style={"marginTop": "10px", "fontWeight": "600"}),
        ]),
        # ── Cost breakdown ───────────────────────────────────────────────────
        html.Div(style=CARD, children=[
            html.H2("Cost Breakdown", style={"marginBottom": "1rem"}),
            dcc.Dropdown(id="meal-select", options=cost_options,
                         placeholder="Select a meal to view its cost…"),
            html.Div(id="cost-output", style={"marginTop": "1.5rem"}),
        ]),
    ])


def _collections_tab():
    collections = fetch_collections()
    meals       = fetch_meals()
    meal_opts   = [{"label": m["name"], "value": m["id"]} for m in meals]
    coll_opts   = [{"label": f"{c['person_name']} — {c['period']}", "value": c["id"]}
                   for c in collections]
    period_opts = [
        {"label": "Day",     "value": "day"},
        {"label": "Week",    "value": "week"},
        {"label": "Month",   "value": "month"},
        {"label": "Quarter", "value": "quarter"},
        {"label": "Year",    "value": "year"},
    ]
    return html.Div([
        # ── Create Collection ────────────────────────────────────────────────
        html.Div(id="create-coll-form", style={"display": "none"}, children=[
        html.Div(style={**CARD, "maxWidth": "660px"}, children=[
            html.H2("Create Collection", style={"marginBottom": "1.2rem"}),
            html.Label("Person Name *", style={"fontWeight": "600"}),
            dcc.Input(id="create-coll-person", type="text", placeholder="e.g. John",
                      style=INPUT_STYLE),
            html.Label("Period *", style={"fontWeight": "600"}),
            dcc.Dropdown(id="create-coll-period", options=period_opts, value="month",
                         clearable=False, style={"marginBottom": "10px"}),
            html.Label("Add Meal", style={"fontWeight": "600", "marginTop": "6px",
                                          "display": "block"}),
            html.Div([
                dcc.Dropdown(id="create-coll-meal-select", options=meal_opts,
                             placeholder="Select meal…",
                             style={"flex": "1", "minWidth": "0"}),
                dcc.Input(id="create-coll-qty", type="number", placeholder="Qty",
                          min=1, step=1, value=1,
                          style={"width": "80px", "padding": "8px",
                                 "borderRadius": "5px", "border": "1px solid #ccc"}),
                html.Button("Add", id="create-coll-add-btn", n_clicks=0, style=BTN_GREEN),
            ], style={"display": "flex", "gap": "10px", "alignItems": "center",
                      "marginBottom": "12px", "marginTop": "6px"}),
            html.Div(id="create-coll-meal-list",
                     children=_create_coll_meal_list_items([]),
                     style={"background": "#f9fafb", "borderRadius": "6px",
                            "padding": "10px", "minHeight": "50px", "marginBottom": "14px"}),
            html.Button("Create Collection", id="create-coll-btn", n_clicks=0, style=BTN),
            html.Div(id="create-coll-msg", style={"marginTop": "10px", "fontWeight": "600"}),
        ]),
        ]),  # end create-coll-form
        # ── All Collections ──────────────────────────────────────────────────
        html.Div(style=CARD, children=[
            html.H2("All Collections", style={"marginBottom": "1rem"}),
            html.Div([
                html.Button("＋  Create Collection", id="toggle-create-coll-btn",
                            n_clicks=0, style={**BTN_GREEN, "marginRight": "8px"}),
                html.Button("✏️  Edit Selected", id="edit-coll-btn", n_clicks=0,
                            disabled=True,
                            style={**BTN, "marginRight": "8px", "opacity": "0.45"}),
                html.Button("🗑️  Delete Selected", id="delete-coll-btn", n_clicks=0,
                            disabled=True, style={**BTN_RED, "opacity": "0.45"}),
            ], style={"marginBottom": "1rem"}),
            dash_table.DataTable(
                id="colls-table", data=collections,
                columns=[
                    {"name": "ID",     "id": "id"},
                    {"name": "Person", "id": "person_name"},
                    {"name": "Period", "id": "period"},
                ],
                row_selectable="single", selected_rows=[], sort_action="native",
                style_cell={"textAlign": "left", "padding": "8px"},
                style_header={"fontWeight": "bold", "backgroundColor": "#f5f3ff"},
                style_data_conditional=[{
                    "if": {"state": "selected"},
                    "backgroundColor": "#ede9fe", "border": "1px solid #7c3aed",
                }],
            ),
            dcc.ConfirmDialog(id="delete-coll-confirm", message=""),
            html.Div(id="colls-action-msg", style={"marginTop": "10px", "fontWeight": "600"}),
        ]),
        # ── Edit Collection panel ────────────────────────────────────────────
        html.Div(id="edit-coll-panel", style=EDIT_COLL_HIDDEN, children=[
            html.H2("Edit Collection", style={"marginBottom": "1.2rem"}),
            html.Label("Person Name *", style={"fontWeight": "600"}),
            dcc.Input(id="edit-coll-person", type="text", style=INPUT_STYLE),
            html.Label("Period *", style={"fontWeight": "600"}),
            dcc.Dropdown(id="edit-coll-period", options=period_opts, clearable=False,
                         style={"marginBottom": "10px"}),
            html.Label("Add / Update Meal", style={"fontWeight": "600", "marginTop": "6px",
                                                    "display": "block"}),
            html.Div([
                dcc.Dropdown(id="edit-coll-meal-select", options=meal_opts,
                             placeholder="Select meal…",
                             style={"flex": "1", "minWidth": "0"}),
                dcc.Input(id="edit-coll-qty", type="number", placeholder="Qty",
                          min=1, step=1, value=1,
                          style={"width": "80px", "padding": "8px",
                                 "borderRadius": "5px", "border": "1px solid #ccc"}),
                html.Button("Add", id="edit-coll-add-btn", n_clicks=0, style=BTN_GREEN),
            ], style={"display": "flex", "gap": "10px", "alignItems": "center",
                      "marginBottom": "12px", "marginTop": "6px"}),
            html.Div(id="edit-coll-meal-list",
                     style={"background": "#f9fafb", "borderRadius": "6px",
                            "padding": "10px", "minHeight": "50px", "marginBottom": "14px"}),
            html.Div([
                html.Button("Save Changes", id="save-coll-edit-btn", n_clicks=0,
                            style={**BTN, "marginRight": "8px"}),
                html.Button("Cancel", id="cancel-coll-edit-btn", n_clicks=0, style=BTN_GRAY),
            ]),
            html.Div(id="edit-coll-msg", style={"marginTop": "10px", "fontWeight": "600"}),
        ]),
        # ── Cost Breakdown ───────────────────────────────────────────────────
        html.Div(style=CARD, children=[
            html.H2("Collection Cost Breakdown", style={"marginBottom": "1rem"}),
            dcc.Dropdown(id="coll-cost-select", options=coll_opts,
                         placeholder="Select a collection to view its total cost…"),
            html.Div(id="coll-cost-output", style={"marginTop": "1.5rem"}),
        ]),
    ])


# ---------------------------------------------------------------------------
# Import / Export tab
# ---------------------------------------------------------------------------

def _import_export_tab():
    def _upload_zone(label, upload_id):
        return html.Div([
            dcc.Upload(
                id=upload_id,
                children=html.Div(["Drop or click — ", html.Strong(label)]),
                style={
                    "width": "100%", "height": "54px", "lineHeight": "54px",
                    "borderWidth": "1px", "borderStyle": "dashed", "borderRadius": "5px",
                    "textAlign": "center", "cursor": "pointer",
                    "background": "#f9fafb", "color": "#6b7280", "boxSizing": "border-box",
                },
                multiple=False,
            ),
            html.Div(
                id=f"{upload_id}-filename",
                style={"fontSize": "0.82rem", "color": "#059669",
                       "marginTop": "3px", "minHeight": "18px"},
            ),
        ])

    sep = {"marginBottom": "1.5rem", "paddingBottom": "1.5rem",
           "borderBottom": "1px solid #e5e7eb"}

    return html.Div([
        # ── Export ──────────────────────────────────────────────────────
        html.Div(style=CARD, children=[
            html.H2("Export to CSV", style={"marginBottom": "0.75rem"}),
            html.P("Download each table as a CSV file.",
                   style={"color": "#6b7280", "marginBottom": "1rem"}),
            html.Div([
                html.Button("Ingredients",      id="export-ingredients-btn", n_clicks=0, style=BTN),
                html.Button("Meals",            id="export-meals-btn",       n_clicks=0, style=BTN),
                html.Button("Meal Ingredients", id="export-meal-ings-btn",   n_clicks=0, style=BTN),
                html.Button("Collections",      id="export-collections-btn", n_clicks=0, style=BTN),
                html.Button("Collection Meals", id="export-coll-meals-btn",  n_clicks=0, style=BTN),
            ], style={"display": "flex", "flexWrap": "wrap", "gap": "8px"}),
            dcc.Download(id="dl-ingredients"),
            dcc.Download(id="dl-meals"),
            dcc.Download(id="dl-meal-ings"),
            dcc.Download(id="dl-collections"),
            dcc.Download(id="dl-coll-meals"),
        ]),
        # ── Import ──────────────────────────────────────────────────────
        html.Div(style=CARD, children=[
            html.H2("Import from CSV", style={"marginBottom": "0.5rem"}),
            html.P(
                "⚠️  Importing replaces all existing data for that group and everything that depends on it.",
                style={"color": "#b45309", "fontWeight": "600", "marginBottom": "1.5rem"},
            ),
            # ─ Section 1: Ingredients
            html.Div(style=sep, children=[
                html.H3("1 — Ingredients",
                        style={"marginBottom": "0.4rem", "color": "#1e3a5f"}),
                html.P("Replaces all ingredients (and clears meals & collections).",
                       style={"color": "#6b7280", "fontSize": "0.88rem", "marginBottom": "0.75rem"}),
                _upload_zone("ingredients.csv", "upload-ingredients"),
                html.Button("Import Ingredients", id="import-ingredients-btn",
                            n_clicks=0, style={**BTN_GREEN, "marginTop": "10px"}),
                html.Div(id="import-ing-msg",
                         style={"marginTop": "8px", "fontWeight": "600", "fontSize": "0.9rem"}),
            ]),
            # ─ Section 2: Meals
            html.Div(style=sep, children=[
                html.H3("2 — Meals  (both files required)",
                        style={"marginBottom": "0.4rem", "color": "#1e3a5f"}),
                html.P("Requires ingredients in DB. Replaces meals & collections.",
                       style={"color": "#6b7280", "fontSize": "0.88rem", "marginBottom": "0.75rem"}),
                html.Div([
                    html.Div(_upload_zone("meals.csv",             "upload-meals"),     style={"flex": "1"}),
                    html.Div(_upload_zone("meal_ingredients.csv",  "upload-meal-ings"), style={"flex": "1"}),
                ], style={"display": "flex", "gap": "1rem"}),
                html.Button("Import Meals", id="import-meals-btn",
                            n_clicks=0, style={**BTN_GREEN, "marginTop": "10px"}),
                html.Div(id="import-meals-msg",
                         style={"marginTop": "8px", "fontWeight": "600", "fontSize": "0.9rem"}),
            ]),
            # ─ Section 3: Collections
            html.Div(children=[
                html.H3("3 — Collections  (both files required)",
                        style={"marginBottom": "0.4rem", "color": "#1e3a5f"}),
                html.P("Requires meals in DB. Replaces collections only.",
                       style={"color": "#6b7280", "fontSize": "0.88rem", "marginBottom": "0.75rem"}),
                html.Div([
                    html.Div(_upload_zone("collections.csv",     "upload-collections"), style={"flex": "1"}),
                    html.Div(_upload_zone("collection_meals.csv", "upload-coll-meals"),  style={"flex": "1"}),
                ], style={"display": "flex", "gap": "1rem"}),
                html.Button("Import Collections", id="import-collections-btn",
                            n_clicks=0, style={**BTN_GREEN, "marginTop": "10px"}),
                html.Div(id="import-collections-msg",
                         style={"marginTop": "8px", "fontWeight": "600", "fontSize": "0.9rem"}),
            ]),
        ]),
    ])


# ---------------------------------------------------------------------------
# Layout factory
# ---------------------------------------------------------------------------

def build_layout(app):
    from dash import dcc, html

    app.layout = html.Div(
        [
            html.H1(
                "Meal Cost Calculator",
                style={
                    "textAlign": "center", "padding": "1.2rem 0", "color": "#1e3a5f",
                    "borderBottom": "2px solid #e5e7eb", "marginBottom": "1.5rem",
                },
            ),
            dcc.Tabs(
                id="tabs", value="tab-ingredients",
                style={"marginBottom": "1rem"},
                children=[
                    dcc.Tab(label="Ingredients",    value="tab-ingredients"),
                    dcc.Tab(label="Meals & Cost",    value="tab-meals"),
                    dcc.Tab(label="Collections",     value="tab-collections"),
                    dcc.Tab(label="Import / Export", value="tab-import-export"),
                ],
            ),
            html.Div(id="tab-content"),
            # Persistent stores
            dcc.Store(id="meal-ing-store",         data=[]),
            dcc.Store(id="meal-edit-ing-store",    data=[]),
            dcc.Store(id="editing-meal-id",        data=None),
            dcc.Store(id="pending-delete-id",      data=None),
            dcc.Store(id="coll-create-meal-store", data=[]),
            dcc.Store(id="coll-edit-meal-store",   data=[]),
            dcc.Store(id="editing-coll-id",        data=None),
            dcc.Store(id="pending-delete-coll-id", data=None),
        ],
        style={
            "maxWidth": "1150px", "margin": "0 auto",
            "fontFamily": "system-ui, sans-serif",
            "padding": "0 1rem", "background": "#f4f6f9", "minHeight": "100vh",
        },
    )
