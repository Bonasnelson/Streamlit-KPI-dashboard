from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parents[1] / "app.py")


def run(page: str | None = None, **state) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=60)
    for key, value in state.items():
        app.session_state[key] = value
    app.run()
    if page:
        app.switch_page(page).run()
    return app


@pytest.mark.parametrize("page", [None, "views/product.py", "views/operations.py"])
def test_page_renders_four_kpis(page):
    app = run(page)
    assert not app.exception
    assert len(app.metric) == 4


@pytest.mark.parametrize("picks", [
    {"month": "2026-09"},
    {"category": "Home", "product": "Kettle"},
    {"region": "East"},
])
@pytest.mark.parametrize("page", [None, "views/product.py", "views/operations.py"])
def test_pages_render_with_picks(page, picks):
    app = run(page, picks=picks)
    assert not app.exception
    assert len(app.metric) == 4


def test_pick_outside_sidebar_choice_shows_empty_state():
    app = run(picks={"region": "East"}, region=["North"])
    assert not app.exception
    assert app.info[0].value == "No orders match these filters."


def test_chip_removes_its_pick():
    app = run(picks={"region": "East"})
    app.button(key="chip_region").click().run()
    assert app.session_state["picks"] == {}
