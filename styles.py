CARD = {
    "background": "white",
    "borderRadius": "8px",
    "padding": "1.5rem",
    "boxShadow": "0 1px 4px rgba(0,0,0,.08)",
    "marginBottom": "1.5rem",
}
INPUT_STYLE = {
    "width": "100%",
    "padding": "8px 10px",
    "borderRadius": "5px",
    "border": "1px solid #ccc",
    "marginBottom": "10px",
    "fontFamily": "inherit",
    "fontSize": ".95rem",
}
BTN = {
    "padding": "8px 18px",
    "background": "#2563eb",
    "color": "white",
    "border": "none",
    "borderRadius": "5px",
    "cursor": "pointer",
    "fontSize": ".9rem",
}
BTN_GREEN = {**BTN, "background": "#16a34a"}
BTN_RED   = {**BTN, "background": "#dc2626"}
BTN_GRAY  = {**BTN, "background": "#6b7280"}

_BASE_CARD = {
    "background": "white", "borderRadius": "8px", "padding": "1.5rem",
    "boxShadow": "0 1px 4px rgba(0,0,0,.08)", "marginBottom": "1.5rem",
}
EDIT_CARD_HIDDEN  = {**_BASE_CARD, "display": "none",  "maxWidth": "660px", "borderLeft": "4px solid #2563eb"}
EDIT_CARD_VISIBLE = {**_BASE_CARD, "display": "block", "maxWidth": "660px", "borderLeft": "4px solid #2563eb"}
EDIT_COLL_HIDDEN  = {**_BASE_CARD, "display": "none",  "maxWidth": "660px", "borderLeft": "4px solid #7c3aed"}
EDIT_COLL_VISIBLE = {**_BASE_CARD, "display": "block", "maxWidth": "660px", "borderLeft": "4px solid #7c3aed"}
