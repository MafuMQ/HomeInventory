import base64
import dash
import pandas as pd
import plotly.express as px
from dash import ALL, ctx, dash_table, dcc, html, Input, Output, State

from db import (
    delete_collection, delete_meal,
    delete_ingredient, insert_ingredient, update_ingredient,
    fetch_collection_cost, fetch_collection_meals_list, fetch_collections,
    fetch_ingredients, fetch_meal_cost, fetch_meal_ingredients, fetch_meals,
    insert_collection, update_collection,
    insert_meal, update_meal,
    export_ingredients_csv, export_meals_csv, export_meal_ingredients_csv,
    export_collections_csv, export_collection_meals_csv,
    import_ingredients_csv, import_meals_csv, import_collections_csv,
)
from layout import (
    _collections_tab, _meals_tab,
    _ingredients_tab, _import_export_tab,
    _coll_meal_list_items, _create_coll_meal_list_items,
    _create_ing_list_items, _edit_coll_meal_list_items,
    _edit_ing_list_items, _ing_list_items, _ings_bar,
)
from styles import (
    BTN, BTN_GREEN, BTN_RED, BTN_GRAY,
    EDIT_CARD_HIDDEN, EDIT_CARD_VISIBLE,
    EDIT_COLL_HIDDEN, EDIT_COLL_VISIBLE,
)


def _sync_qtys_from_inputs(store, inputs_list_entry, id_key="ingredient_id"):
    """Sync qty edits from pattern-matched DOM inputs back into the store."""
    qty_map = {}
    for inp in inputs_list_entry:
        try:
            qty_map[inp["id"]["index"]] = float(inp["value"])
        except (TypeError, ValueError, KeyError):
            pass
    return [
        {**item, "quantity": qty_map.get(item[id_key], item["quantity"])}
        for item in store
    ]


def register_callbacks(app):

    # -----------------------------------------------------------------------
    # Tab renderer
    # -----------------------------------------------------------------------

    @app.callback(
        Output("tab-content", "children"),
        Input("tabs", "value"),
        State("meal-ing-store", "data"),
    )
    def render_tab(tab, stored_ings):
        stored_ings = stored_ings or []
        if tab == "tab-ingredients":
            return _ingredients_tab()
        if tab == "tab-meals":
            return _meals_tab(stored_ings)
        if tab == "tab-collections":
            return _collections_tab()
        if tab == "tab-import-export":
            return _import_export_tab()
        return html.Div()

    # -----------------------------------------------------------------------
    # Meals tab: toggle create form
    # -----------------------------------------------------------------------

    @app.callback(
        Output("create-meal-form", "style"),
        Input("toggle-create-meal-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def toggle_create_meal_form(n):
        return {"display": "block"} if n % 2 == 1 else {"display": "none"}

    # -----------------------------------------------------------------------
    # Ingredients tab: save edits / delete rows
    # -----------------------------------------------------------------------

    @app.callback(
        Output("ingredients-table", "data"),
        Output("ings-bar-chart",    "figure"),
        Output("ings-save-msg",     "children"),
        Input("save-ings-btn", "n_clicks"),
        State("ingredients-table", "data"),
        prevent_initial_call=True,
    )
    def save_ingredients(_, table_data):
        table_data = table_data or []
        db_ids     = {r["id"] for r in fetch_ingredients()}
        table_ids  = {row["id"] for row in table_data if row.get("id")}
        errors = []
        for ing_id in db_ids - table_ids:
            delete_ingredient(ing_id)
        for row in table_data:
            ing_id = row.get("id")
            if not ing_id:
                continue
            try:
                name  = str(row.get("name", "")).strip()
                unit  = str(row.get("unit", "")).strip()
                price = float(row.get("price_per_unit", 0))
            except (ValueError, TypeError):
                errors.append(f"Invalid data in row for '{row.get('name', '?')}'")
                continue
            if not name or not unit or price < 0:
                errors.append(f"Bad data for '{name or '?'}'")
                continue
            update_ingredient(ing_id, name, unit, price)
        refreshed = fetch_ingredients()
        msg = (html.Span("✓ Saved.", style={"color": "green"})
               if not errors
               else html.Span("; ".join(errors), style={"color": "red"}))
        return refreshed, _ings_bar(refreshed), msg

    # -----------------------------------------------------------------------
    # Ingredients tab: add new row
    # -----------------------------------------------------------------------

    @app.callback(
        Output("ingredients-table", "data",     allow_duplicate=True),
        Output("ings-bar-chart",    "figure",   allow_duplicate=True),
        Output("add-ing-row-msg",   "children"),
        Output("new-ing-name",      "value"),
        Output("new-ing-unit",      "value"),
        Output("new-ing-price",     "value"),
        Input("add-ing-row-btn", "n_clicks"),
        State("new-ing-name",  "value"),
        State("new-ing-unit",  "value"),
        State("new-ing-price", "value"),
        prevent_initial_call=True,
    )
    def add_ingredient_row(_, name, unit, price):
        no_upd = dash.no_update
        if not name or not name.strip():
            return no_upd, no_upd, html.Span("Name is required.", style={"color": "red"}), no_upd, no_upd, no_upd
        if not unit or not unit.strip():
            return no_upd, no_upd, html.Span("Unit is required.", style={"color": "red"}), no_upd, no_upd, no_upd
        if price is None or float(price) < 0:
            return no_upd, no_upd, html.Span("Valid price required.", style={"color": "red"}), no_upd, no_upd, no_upd
        _, err = insert_ingredient(name.strip(), unit.strip(), float(price))
        if err:
            return no_upd, no_upd, html.Span(f"Error: {err}", style={"color": "red"}), no_upd, no_upd, no_upd
        refreshed = fetch_ingredients()
        return (refreshed, _ings_bar(refreshed),
                html.Span(f"✓ Added '{name.strip()}'.", style={"color": "green"}),
                "", "", None)

    # -----------------------------------------------------------------------
    # Create Meal tab
    # -----------------------------------------------------------------------

    @app.callback(
        Output("meal-ing-store",   "data"),
        Output("ing-list-display", "children"),
        Input("add-ing-btn", "n_clicks"),
        State("ing-select",       "value"),
        State("ing-qty",          "value"),
        State("meal-ing-store",   "data"),
        State({"type": "create-ing-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def add_ingredient(_, ing_id, qty, current, _existing_qtys):
        current = _sync_qtys_from_inputs(current or [], ctx.states_list[3])
        if not ing_id or not qty or float(qty) <= 0:
            return current, _create_ing_list_items(current)
        ing_map = {i["id"]: i for i in fetch_ingredients()}
        ing = ing_map.get(ing_id)
        if not ing:
            return current, _create_ing_list_items(current)
        updated = [x for x in current if x["ingredient_id"] != ing_id]
        updated.append({"ingredient_id": ing_id, "name": ing["name"],
                         "unit": ing["unit"], "quantity": float(qty)})
        return updated, _create_ing_list_items(updated)

    @app.callback(
        Output("create-meal-msg",   "children"),
        Output("meal-ing-store",    "data",     allow_duplicate=True),
        Output("ing-list-display",  "children", allow_duplicate=True),
        Input("create-meal-btn", "n_clicks"),
        State("new-meal-name",   "value"),
        State("new-meal-desc",   "value"),
        State("meal-ing-store",  "data"),
        State({"type": "create-ing-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def submit_meal(_, name, desc, ing_list, _qtys):
        ing_list = _sync_qtys_from_inputs(ing_list or [], ctx.states_list[3])
        if not name or not name.strip():
            return html.Span("Meal name is required.", style={"color": "red"}), ing_list, _create_ing_list_items(ing_list)
        if not ing_list:
            return html.Span("Add at least one ingredient.", style={"color": "red"}), ing_list, _create_ing_list_items(ing_list)
        pairs = [(item["ingredient_id"], item["quantity"]) for item in ing_list]
        meal_id, err = insert_meal(name.strip(), desc or None, pairs)
        if err:
            return html.Span(f"Error: {err}", style={"color": "red"}), ing_list, _create_ing_list_items(ing_list)
        return (
            html.Span(f"✓ Meal '{name.strip()}' created (ID {meal_id}).", style={"color": "green"}),
            [],
            _create_ing_list_items([]),
        )

    # -----------------------------------------------------------------------
    # Create Meal tab: remove ingredient from list
    # -----------------------------------------------------------------------

    @app.callback(
        Output("meal-ing-store",   "data",     allow_duplicate=True),
        Output("ing-list-display", "children", allow_duplicate=True),
        Input({"type": "create-ing-rm", "index": ALL}, "n_clicks"),
        State("meal-ing-store", "data"),
        State({"type": "create-ing-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def remove_create_ingredient(n_clicks_list, store, _qtys):
        if not any(n for n in n_clicks_list if n):
            raise dash.exceptions.PreventUpdate
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            raise dash.exceptions.PreventUpdate
        store = _sync_qtys_from_inputs(store or [], ctx.states_list[1])
        updated = [x for x in store if x["ingredient_id"] != triggered["index"]]
        return updated, _create_ing_list_items(updated)

    # -----------------------------------------------------------------------
    # Meals tab: row selection
    # -----------------------------------------------------------------------

    @app.callback(
        Output("edit-meal-btn",   "disabled"),
        Output("edit-meal-btn",   "style"),
        Output("delete-meal-btn", "disabled"),
        Output("delete-meal-btn", "style"),
        Input("meals-table", "selected_rows"),
        prevent_initial_call=True,
    )
    def toggle_action_buttons(selected_rows):
        enabled = bool(selected_rows)
        edit_s = {**BTN,    "marginRight": "8px", "opacity": "1" if enabled else "0.45"}
        del_s  = {**BTN_RED,                      "opacity": "1" if enabled else "0.45"}
        return not enabled, edit_s, not enabled, del_s

    # -----------------------------------------------------------------------
    # Meals tab: edit panel
    # -----------------------------------------------------------------------

    @app.callback(
        Output("edit-panel",           "style"),
        Output("edit-meal-name",        "value"),
        Output("edit-meal-desc",        "value"),
        Output("meal-edit-ing-store",   "data"),
        Output("edit-ing-list-display", "children"),
        Output("editing-meal-id",       "data"),
        Output("edit-meal-msg",         "children"),
        Input("edit-meal-btn",   "n_clicks"),
        Input("cancel-edit-btn", "n_clicks"),
        State("meals-table", "selected_rows"),
        State("meals-table", "data"),
        prevent_initial_call=True,
    )
    def toggle_edit_panel(_edit, _cancel, selected_rows, table_data):
        if ctx.triggered_id == "cancel-edit-btn":
            return EDIT_CARD_HIDDEN, "", "", [], _edit_ing_list_items([]), None, ""
        if ctx.triggered_id == "edit-meal-btn" and selected_rows:
            row      = table_data[selected_rows[0]]
            meal_id  = row["id"]
            existing = fetch_meal_ingredients(meal_id)
            return (
                EDIT_CARD_VISIBLE, row["name"], row.get("description") or "",
                existing, _edit_ing_list_items(existing), meal_id, "",
            )
        raise dash.exceptions.PreventUpdate

    @app.callback(
        Output("meal-edit-ing-store",   "data",     allow_duplicate=True),
        Output("edit-ing-list-display", "children", allow_duplicate=True),
        Input("edit-add-ing-btn", "n_clicks"),
        State("edit-ing-select",     "value"),
        State("edit-ing-qty",        "value"),
        State("meal-edit-ing-store", "data"),
        State({"type": "edit-ing-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def add_edit_ingredient(_, ing_id, qty, current, _existing_qtys):
        current = _sync_qtys_from_inputs(current or [], ctx.states_list[3])
        if not ing_id or not qty or float(qty) <= 0:
            return current, _edit_ing_list_items(current)
        ing_map = {i["id"]: i for i in fetch_ingredients()}
        ing = ing_map.get(ing_id)
        if not ing:
            return current, _edit_ing_list_items(current)
        updated = [x for x in current if x["ingredient_id"] != ing_id]
        updated.append({"ingredient_id": ing_id, "name": ing["name"],
                         "unit": ing["unit"], "quantity": float(qty)})
        return updated, _edit_ing_list_items(updated)

    @app.callback(
        Output("meals-table",      "data"),
        Output("meals-table",      "selected_rows"),
        Output("meal-select",      "options"),
        Output("edit-panel",       "style",    allow_duplicate=True),
        Output("edit-meal-msg",    "children", allow_duplicate=True),
        Output("meals-action-msg", "children"),
        Input("save-edit-btn", "n_clicks"),
        State("editing-meal-id",     "data"),
        State("edit-meal-name",      "value"),
        State("edit-meal-desc",      "value"),
        State("meal-edit-ing-store", "data"),
        State({"type": "edit-ing-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def save_edit(_, meal_id, name, desc, ing_list, _qtys):
        ing_list = _sync_qtys_from_inputs(ing_list or [], ctx.states_list[4])
        no_upd   = dash.no_update
        if not meal_id:
            return no_upd, no_upd, no_upd, no_upd, html.Span("No meal selected.", style={"color": "red"}), ""
        if not name or not name.strip():
            return no_upd, no_upd, no_upd, no_upd, html.Span("Meal name is required.", style={"color": "red"}), ""
        if not ing_list:
            return no_upd, no_upd, no_upd, no_upd, html.Span("At least one ingredient required.", style={"color": "red"}), ""
        pairs = [(item["ingredient_id"], item["quantity"]) for item in ing_list]
        err   = update_meal(meal_id, name.strip(), desc or None, pairs)
        if err:
            return no_upd, no_upd, no_upd, no_upd, html.Span(f"Error: {err}", style={"color": "red"}), ""
        updated_meals = fetch_meals()
        opts = [{"label": m["name"], "value": m["id"]} for m in updated_meals]
        return updated_meals, [], opts, EDIT_CARD_HIDDEN, "", html.Span("✓ Meal updated.", style={"color": "green"})

    # -----------------------------------------------------------------------
    # Meals tab: remove ingredient from edit list
    # -----------------------------------------------------------------------

    @app.callback(
        Output("meal-edit-ing-store",   "data",     allow_duplicate=True),
        Output("edit-ing-list-display", "children", allow_duplicate=True),
        Input({"type": "edit-ing-rm", "index": ALL}, "n_clicks"),
        State("meal-edit-ing-store", "data"),
        State({"type": "edit-ing-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def remove_edit_ingredient(n_clicks_list, store, _qtys):
        if not any(n for n in n_clicks_list if n):
            raise dash.exceptions.PreventUpdate
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            raise dash.exceptions.PreventUpdate
        store = _sync_qtys_from_inputs(store or [], ctx.states_list[1])
        updated = [x for x in store if x["ingredient_id"] != triggered["index"]]
        return updated, _edit_ing_list_items(updated)

    # -----------------------------------------------------------------------
    # Meals tab: delete
    # -----------------------------------------------------------------------

    @app.callback(
        Output("delete-confirm",    "displayed"),
        Output("delete-confirm",    "message"),
        Output("pending-delete-id", "data"),
        Input("delete-meal-btn", "n_clicks"),
        State("meals-table", "selected_rows"),
        State("meals-table", "data"),
        prevent_initial_call=True,
    )
    def trigger_delete(_, selected_rows, table_data):
        if not selected_rows:
            raise dash.exceptions.PreventUpdate
        row = table_data[selected_rows[0]]
        return True, f"Delete meal '{row['name']}'? This cannot be undone.", row["id"]

    @app.callback(
        Output("meals-table",      "data",          allow_duplicate=True),
        Output("meals-table",      "selected_rows", allow_duplicate=True),
        Output("meal-select",      "options",       allow_duplicate=True),
        Output("meals-action-msg", "children",      allow_duplicate=True),
        Output("pending-delete-id","data",          allow_duplicate=True),
        Input("delete-confirm", "submit_n_clicks"),
        State("pending-delete-id", "data"),
        prevent_initial_call=True,
    )
    def execute_delete(_, meal_id):
        if not meal_id:
            raise dash.exceptions.PreventUpdate
        delete_meal(meal_id)
        updated_meals = fetch_meals()
        opts = [{"label": m["name"], "value": m["id"]} for m in updated_meals]
        return updated_meals, [], opts, html.Span("✓ Meal deleted.", style={"color": "green"}), None

    # -----------------------------------------------------------------------
    # Meals tab: cost breakdown
    # -----------------------------------------------------------------------

    @app.callback(
        Output("cost-output", "children"),
        Input("meal-select", "value"),
        prevent_initial_call=True,
    )
    def show_cost(meal_id):
        if not meal_id:
            return ""
        data = fetch_meal_cost(meal_id)
        if not data:
            return html.P("Meal not found.", style={"color": "red"})
        df  = pd.DataFrame(data["breakdown"])
        bar = px.bar(df, x="ingredient_name", y="line_cost",
                     title="Cost by Ingredient",
                     labels={"ingredient_name": "Ingredient", "line_cost": "Cost (R)"},
                     color="line_cost", color_continuous_scale="Oranges")
        bar.update_layout(coloraxis_showscale=False, xaxis_title="", margin=dict(t=50))
        pie = px.pie(df, names="ingredient_name", values="line_cost",
                     title="Cost Distribution", hole=0.35)
        pie.update_traces(textinfo="label+percent")
        return html.Div([
            html.H4(f"Total Cost: R{data['total']:.4f}",
                    style={"color": "#16a34a", "fontSize": "1.2rem", "marginBottom": "1rem"}),
            dash_table.DataTable(
                data=data["breakdown"],
                columns=[
                    {"name": "Ingredient",       "id": "ingredient_name"},
                    {"name": "Quantity",          "id": "quantity"},
                    {"name": "Unit",              "id": "unit"},
                    {"name": "Price / Unit (R)",  "id": "price_per_unit"},
                    {"name": "Line Cost (R)",     "id": "line_cost"},
                ],
                sort_action="native",
                style_cell={"textAlign": "left", "padding": "8px"},
                style_header={"fontWeight": "bold", "backgroundColor": "#f0f4f8"},
                style_table={"marginBottom": "1.5rem"},
            ),
            html.Div([
                dcc.Graph(figure=bar, style={"flex": "1"}),
                dcc.Graph(figure=pie, style={"flex": "1"}),
            ], style={"display": "flex", "gap": "1rem"}),
        ])

    # -----------------------------------------------------------------------
    # Collections tab: row selection
    # -----------------------------------------------------------------------

    @app.callback(
        Output("edit-coll-btn",   "disabled"),
        Output("edit-coll-btn",   "style"),
        Output("delete-coll-btn", "disabled"),
        Output("delete-coll-btn", "style"),
        Input("colls-table", "selected_rows"),
        prevent_initial_call=True,
    )
    def toggle_coll_buttons(selected_rows):
        enabled = bool(selected_rows)
        edit_s = {**BTN,    "marginRight": "8px", "opacity": "1" if enabled else "0.45"}
        del_s  = {**BTN_RED,                      "opacity": "1" if enabled else "0.45"}
        return not enabled, edit_s, not enabled, del_s

    # -----------------------------------------------------------------------
    # Collections tab: toggle create form
    # -----------------------------------------------------------------------

    @app.callback(
        Output("create-coll-form", "style"),
        Input("toggle-create-coll-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def toggle_create_coll_form(n):
        return {"display": "block"} if n % 2 == 1 else {"display": "none"}

    # -----------------------------------------------------------------------
    # Collections tab: create
    # -----------------------------------------------------------------------

    @app.callback(
        Output("coll-create-meal-store", "data"),
        Output("create-coll-meal-list",  "children"),
        Input("create-coll-add-btn", "n_clicks"),
        State("create-coll-meal-select", "value"),
        State("create-coll-qty",         "value"),
        State("coll-create-meal-store",  "data"),
        State({"type": "create-coll-meal-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def add_coll_create_meal(_, meal_id, qty, current, _existing_qtys):
        current = _sync_qtys_from_inputs(current or [], ctx.states_list[3], "meal_id")
        if not meal_id or not qty or float(qty) <= 0:
            return current, _create_coll_meal_list_items(current)
        meal_map = {m["id"]: m for m in fetch_meals()}
        meal = meal_map.get(meal_id)
        if not meal:
            return current, _create_coll_meal_list_items(current)
        updated = [x for x in current if x["meal_id"] != meal_id]
        updated.append({"meal_id": meal_id, "meal_name": meal["name"], "quantity": float(qty)})
        return updated, _create_coll_meal_list_items(updated)

    @app.callback(
        Output("coll-create-meal-store",  "data",     allow_duplicate=True),
        Output("create-coll-meal-list",   "children", allow_duplicate=True),
        Input({"type": "create-coll-meal-rm", "index": ALL}, "n_clicks"),
        State("coll-create-meal-store", "data"),
        State({"type": "create-coll-meal-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def remove_create_coll_meal(n_clicks_list, store, _qtys):
        if not any(n for n in n_clicks_list if n):
            raise dash.exceptions.PreventUpdate
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            raise dash.exceptions.PreventUpdate
        store = _sync_qtys_from_inputs(store or [], ctx.states_list[1], "meal_id")
        updated = [x for x in store if x["meal_id"] != triggered["index"]]
        return updated, _create_coll_meal_list_items(updated)

    @app.callback(
        Output("create-coll-msg",         "children"),
        Output("coll-create-meal-store",  "data",     allow_duplicate=True),
        Output("create-coll-meal-list",   "children", allow_duplicate=True),
        Output("colls-table",             "data",     allow_duplicate=True),
        Output("coll-cost-select",        "options",  allow_duplicate=True),
        Input("create-coll-btn", "n_clicks"),
        State("create-coll-person",     "value"),
        State("create-coll-period",     "value"),
        State("coll-create-meal-store", "data"),
        State({"type": "create-coll-meal-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def submit_collection(_, person, period, meal_list, _qtys):
        meal_list = _sync_qtys_from_inputs(meal_list or [], ctx.states_list[3], "meal_id")
        if not person or not person.strip():
            return html.Span("Person name is required.", style={"color": "red"}), meal_list, _create_coll_meal_list_items(meal_list), dash.no_update, dash.no_update
        if not period:
            return html.Span("Period is required.", style={"color": "red"}), meal_list, _create_coll_meal_list_items(meal_list), dash.no_update, dash.no_update
        if not meal_list:
            return html.Span("Add at least one meal.", style={"color": "red"}), meal_list, _create_coll_meal_list_items(meal_list), dash.no_update, dash.no_update
        pairs = [(item["meal_id"], item["quantity"]) for item in meal_list]
        coll_id, err = insert_collection(person.strip(), period, pairs)
        if err:
            return html.Span(f"Error: {err}", style={"color": "red"}), meal_list, _create_coll_meal_list_items(meal_list), dash.no_update, dash.no_update
        updated_colls = fetch_collections()
        opts = [{"label": f"{c['person_name']} — {c['period']}", "value": c["id"]} for c in updated_colls]
        return (
            html.Span(f"✓ Collection created for '{person.strip()}' (ID {coll_id}).", style={"color": "green"}),
            [], _create_coll_meal_list_items([]), updated_colls, opts,
        )

    # -----------------------------------------------------------------------
    # Collections tab: edit panel
    # -----------------------------------------------------------------------

    @app.callback(
        Output("edit-coll-panel",      "style"),
        Output("edit-coll-person",     "value"),
        Output("edit-coll-period",     "value"),
        Output("coll-edit-meal-store", "data"),
        Output("edit-coll-meal-list",  "children"),
        Output("editing-coll-id",      "data"),
        Output("edit-coll-msg",        "children"),
        Input("edit-coll-btn",        "n_clicks"),
        Input("cancel-coll-edit-btn", "n_clicks"),
        State("colls-table", "selected_rows"),
        State("colls-table", "data"),
        prevent_initial_call=True,
    )
    def toggle_coll_edit_panel(_edit, _cancel, selected_rows, table_data):
        if ctx.triggered_id == "cancel-coll-edit-btn":
            return EDIT_COLL_HIDDEN, "", None, [], _edit_coll_meal_list_items([]), None, ""
        if ctx.triggered_id == "edit-coll-btn" and selected_rows:
            row      = table_data[selected_rows[0]]
            coll_id  = row["id"]
            existing = fetch_collection_meals_list(coll_id)
            return (
                EDIT_COLL_VISIBLE, row["person_name"], row["period"],
                existing, _edit_coll_meal_list_items(existing), coll_id, "",
            )
        raise dash.exceptions.PreventUpdate

    @app.callback(
        Output("coll-edit-meal-store", "data",     allow_duplicate=True),
        Output("edit-coll-meal-list",  "children", allow_duplicate=True),
        Input("edit-coll-add-btn", "n_clicks"),
        State("edit-coll-meal-select", "value"),
        State("edit-coll-qty",         "value"),
        State("coll-edit-meal-store",  "data"),
        State({"type": "edit-coll-meal-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def add_coll_edit_meal(_, meal_id, qty, current, _existing_qtys):
        current = _sync_qtys_from_inputs(current or [], ctx.states_list[3], "meal_id")
        if not meal_id or not qty or float(qty) <= 0:
            return current, _edit_coll_meal_list_items(current)
        meal_map = {m["id"]: m for m in fetch_meals()}
        meal = meal_map.get(meal_id)
        if not meal:
            return current, _edit_coll_meal_list_items(current)
        updated = [x for x in current if x["meal_id"] != meal_id]
        updated.append({"meal_id": meal_id, "meal_name": meal["name"], "quantity": float(qty)})
        return updated, _edit_coll_meal_list_items(updated)

    @app.callback(
        Output("colls-table",          "data",          allow_duplicate=True),
        Output("colls-table",          "selected_rows", allow_duplicate=True),
        Output("coll-cost-select",     "options",       allow_duplicate=True),
        Output("edit-coll-panel",      "style",         allow_duplicate=True),
        Output("edit-coll-msg",        "children",      allow_duplicate=True),
        Output("colls-action-msg",     "children",      allow_duplicate=True),
        Input("save-coll-edit-btn", "n_clicks"),
        State("editing-coll-id",      "data"),
        State("edit-coll-person",     "value"),
        State("edit-coll-period",     "value"),
        State("coll-edit-meal-store", "data"),
        State({"type": "edit-coll-meal-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def save_coll_edit(_, coll_id, person, period, meal_list, _qtys):
        meal_list = _sync_qtys_from_inputs(meal_list or [], ctx.states_list[4], "meal_id")
        no_upd = dash.no_update
        if not coll_id:
            return no_upd, no_upd, no_upd, no_upd, html.Span("No collection selected.", style={"color": "red"}), ""
        if not person or not person.strip():
            return no_upd, no_upd, no_upd, no_upd, html.Span("Person name is required.", style={"color": "red"}), ""
        if not period:
            return no_upd, no_upd, no_upd, no_upd, html.Span("Period is required.", style={"color": "red"}), ""
        if not meal_list:
            return no_upd, no_upd, no_upd, no_upd, html.Span("At least one meal required.", style={"color": "red"}), ""
        pairs = [(item["meal_id"], item["quantity"]) for item in meal_list]
        err = update_collection(coll_id, person.strip(), period, pairs)
        if err:
            return no_upd, no_upd, no_upd, no_upd, html.Span(f"Error: {err}", style={"color": "red"}), ""
        updated_colls = fetch_collections()
        opts = [{"label": f"{c['person_name']} — {c['period']}", "value": c["id"]} for c in updated_colls]
        return updated_colls, [], opts, EDIT_COLL_HIDDEN, "", html.Span("✓ Collection updated.", style={"color": "green"})

    # -----------------------------------------------------------------------
    # Collections tab: remove meal from edit list
    # -----------------------------------------------------------------------

    @app.callback(
        Output("coll-edit-meal-store", "data",     allow_duplicate=True),
        Output("edit-coll-meal-list",  "children", allow_duplicate=True),
        Input({"type": "edit-coll-meal-rm", "index": ALL}, "n_clicks"),
        State("coll-edit-meal-store", "data"),
        State({"type": "edit-coll-meal-qty", "index": ALL}, "value"),
        prevent_initial_call=True,
    )
    def remove_edit_coll_meal(n_clicks_list, store, _qtys):
        if not any(n for n in n_clicks_list if n):
            raise dash.exceptions.PreventUpdate
        triggered = ctx.triggered_id
        if not isinstance(triggered, dict):
            raise dash.exceptions.PreventUpdate
        store = _sync_qtys_from_inputs(store or [], ctx.states_list[1], "meal_id")
        updated = [x for x in store if x["meal_id"] != triggered["index"]]
        return updated, _edit_coll_meal_list_items(updated)

    # -----------------------------------------------------------------------
    # Collections tab: delete
    # -----------------------------------------------------------------------

    @app.callback(
        Output("delete-coll-confirm",    "displayed"),
        Output("delete-coll-confirm",    "message"),
        Output("pending-delete-coll-id", "data"),
        Input("delete-coll-btn", "n_clicks"),
        State("colls-table", "selected_rows"),
        State("colls-table", "data"),
        prevent_initial_call=True,
    )
    def trigger_coll_delete(_, selected_rows, table_data):
        if not selected_rows:
            raise dash.exceptions.PreventUpdate
        row = table_data[selected_rows[0]]
        return (
            True,
            f"Delete collection for '{row['person_name']} ({row['period']})'? This cannot be undone.",
            row["id"],
        )

    @app.callback(
        Output("colls-table",            "data",          allow_duplicate=True),
        Output("colls-table",            "selected_rows", allow_duplicate=True),
        Output("coll-cost-select",       "options",       allow_duplicate=True),
        Output("colls-action-msg",       "children",      allow_duplicate=True),
        Output("pending-delete-coll-id", "data",          allow_duplicate=True),
        Input("delete-coll-confirm", "submit_n_clicks"),
        State("pending-delete-coll-id", "data"),
        prevent_initial_call=True,
    )
    def execute_coll_delete(_, coll_id):
        if not coll_id:
            raise dash.exceptions.PreventUpdate
        delete_collection(coll_id)
        updated_colls = fetch_collections()
        opts = [{"label": f"{c['person_name']} — {c['period']}", "value": c["id"]} for c in updated_colls]
        return updated_colls, [], opts, html.Span("✓ Collection deleted.", style={"color": "green"}), None

    # -----------------------------------------------------------------------
    # Collections tab: cost breakdown
    # -----------------------------------------------------------------------

    @app.callback(
        Output("coll-cost-output", "children"),
        Input("coll-cost-select", "value"),
        prevent_initial_call=True,
    )
    def show_coll_cost(coll_id):
        if not coll_id:
            return ""
        data = fetch_collection_cost(coll_id)
        if not data:
            return html.P("Collection not found.", style={"color": "red"})
        if not data["breakdown"]:
            return html.P("This collection has no meals or meal cost data.", style={"color": "#888"})
        df  = pd.DataFrame(data["breakdown"])
        bar = px.bar(
            df, x="meal_name", y="meal_total_cost",
            title=f"Cost by Meal — {data['person_name']} ({data['period']})",
            labels={"meal_name": "Meal", "meal_total_cost": "Total Cost (R)"},
            color="meal_total_cost", color_continuous_scale="Purples",
            text="meal_quantity",
        )
        bar.update_traces(texttemplate="×%{text}", textposition="outside")
        bar.update_layout(coloraxis_showscale=False, xaxis_title="", margin=dict(t=60))
        pie = px.pie(df, names="meal_name", values="meal_total_cost",
                     title="Cost Distribution", hole=0.35)
        pie.update_traces(textinfo="label+percent")
        return html.Div([
            html.H4(
                f"Total ({data['period']}): R{data['total']:.2f}",
                style={"color": "#7c3aed", "fontSize": "1.2rem", "marginBottom": "1rem"},
            ),
            dash_table.DataTable(
                data=data["breakdown"],
                columns=[
                    {"name": "Meal",          "id": "meal_name"},
                    {"name": "Qty",           "id": "meal_quantity"},
                    {"name": "Unit Cost (R)", "id": "meal_unit_cost"},
                    {"name": "Total Cost (R)","id": "meal_total_cost"},
                ],
                sort_action="native",
                style_cell={"textAlign": "left", "padding": "8px"},
                style_header={"fontWeight": "bold", "backgroundColor": "#f5f3ff"},
                style_table={"marginBottom": "1.5rem"},
            ),
            html.Div([
                dcc.Graph(figure=bar, style={"flex": "1"}),
                dcc.Graph(figure=pie, style={"flex": "1"}),
            ], style={"display": "flex", "gap": "1rem"}),
        ])

    # -----------------------------------------------------------------------
    # Import / Export tab: upload filename display
    # -----------------------------------------------------------------------

    @app.callback(
        Output("upload-ingredients-filename",  "children"),
        Output("upload-meals-filename",         "children"),
        Output("upload-meal-ings-filename",     "children"),
        Output("upload-collections-filename",   "children"),
        Output("upload-coll-meals-filename",    "children"),
        Input("upload-ingredients",  "filename"),
        Input("upload-meals",         "filename"),
        Input("upload-meal-ings",     "filename"),
        Input("upload-collections",   "filename"),
        Input("upload-coll-meals",    "filename"),
    )
    def show_upload_filenames(fn1, fn2, fn3, fn4, fn5):
        def label(fn):
            return f"✓ {fn}" if fn else ""
        return label(fn1), label(fn2), label(fn3), label(fn4), label(fn5)

    # -----------------------------------------------------------------------
    # Import / Export tab: exports
    # -----------------------------------------------------------------------

    @app.callback(
        Output("dl-ingredients", "data"),
        Input("export-ingredients-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def dl_ingredients(_):
        return dcc.send_string(export_ingredients_csv(), "ingredients.csv")

    @app.callback(
        Output("dl-meals", "data"),
        Input("export-meals-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def dl_meals(_):
        return dcc.send_string(export_meals_csv(), "meals.csv")

    @app.callback(
        Output("dl-meal-ings", "data"),
        Input("export-meal-ings-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def dl_meal_ings(_):
        return dcc.send_string(export_meal_ingredients_csv(), "meal_ingredients.csv")

    @app.callback(
        Output("dl-collections", "data"),
        Input("export-collections-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def dl_collections(_):
        return dcc.send_string(export_collections_csv(), "collections.csv")

    @app.callback(
        Output("dl-coll-meals", "data"),
        Input("export-coll-meals-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def dl_coll_meals(_):
        return dcc.send_string(export_collection_meals_csv(), "collection_meals.csv")

    # -----------------------------------------------------------------------
    # Import / Export tab: imports
    # -----------------------------------------------------------------------

    def _decode(contents):
        _, b64 = contents.split(",", 1)
        return base64.b64decode(b64).decode("utf-8")

    @app.callback(
        Output("import-ing-msg", "children"),
        Input("import-ingredients-btn", "n_clicks"),
        State("upload-ingredients", "contents"),
        prevent_initial_call=True,
    )
    def do_import_ingredients(_, contents):
        if not contents:
            return "⚠ No file uploaded."
        count, err = import_ingredients_csv(_decode(contents))
        return f"✓ Imported {count} ingredients." if not err else f"✗ {err}"

    @app.callback(
        Output("import-meals-msg", "children"),
        Input("import-meals-btn", "n_clicks"),
        State("upload-meals",     "contents"),
        State("upload-meal-ings", "contents"),
        prevent_initial_call=True,
    )
    def do_import_meals(_, meals_c, meal_ings_c):
        if not meals_c or not meal_ings_c:
            return "⚠ Both meals.csv and meal_ingredients.csv must be uploaded."
        count, err = import_meals_csv(_decode(meals_c), _decode(meal_ings_c))
        return f"✓ Imported {count} meals." if not err else f"✗ {err}"

    @app.callback(
        Output("import-collections-msg", "children"),
        Input("import-collections-btn", "n_clicks"),
        State("upload-collections", "contents"),
        State("upload-coll-meals",  "contents"),
        prevent_initial_call=True,
    )
    def do_import_collections(_, colls_c, coll_meals_c):
        if not colls_c or not coll_meals_c:
            return "⚠ Both collections.csv and collection_meals.csv must be uploaded."
        count, err = import_collections_csv(_decode(colls_c), _decode(coll_meals_c))
        return f"✓ Imported {count} collections." if not err else f"✗ {err}"
