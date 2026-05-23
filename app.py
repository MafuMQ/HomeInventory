import dash

from callbacks import register_callbacks
from db import init_db, seed_ingredients
from layout import build_layout

app = dash.Dash(__name__, suppress_callback_exceptions=True, title="Meal Cost Calculator")

init_db()
seed_ingredients()
build_layout(app)
register_callbacks(app)

if __name__ == "__main__":
    app.run(debug=True)
