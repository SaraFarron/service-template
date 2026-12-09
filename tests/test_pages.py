from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_home_page_renders_htmx_button() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert 'hx-get="/partials/time"' in response.text


def test_time_partial_is_a_fragment() -> None:
    response = client.get("/partials/time")

    assert response.status_code == 200
    assert "Server time:" in response.text
    assert "<html" not in response.text
