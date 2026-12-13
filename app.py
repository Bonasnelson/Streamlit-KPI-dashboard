"""KPI dashboard: run with `streamlit run app.py`."""

import streamlit as st

import filters

st.set_page_config(page_title="KPI dashboard", page_icon=":material/monitoring:",
                   layout="wide")

page = st.navigation([
    st.Page("views/revenue.py", title="Revenue", icon=":material/payments:", default=True),
    st.Page("views/product.py", title="Product", icon=":material/inventory_2:"),
    st.Page("views/operations.py", title="Operations", icon=":material/local_shipping:"),
])
filters.sidebar()
st.title(page.title)
filters.focus()  # drops a month pick that left the period, before the chips show it
filters.chips()
start, end = filters.focus()
st.caption(f"{start:%d %b %Y} to {end:%d %b %Y}")
page.run()
