import pytest
import aqi as aqi_mod
import planner
import app as app_mod

AIR = {"place": "Delhi, India", "aqi": 320, "pm25": 210.0, "pm10": 300.0, "band": 5, "label": "Hazardous", "colour": "#4E0D1F"}
GOOD = {"city": "Delhi", "commute": "car", "home": "apartment", "language": "en", "household": ["children"], "purifier": False}


@pytest.mark.parametrize("value,band", [(0, 0), (50, 0), (51, 1), (150, 2), (151, 3), (250, 4), (301, 5)])
def test_categorize_boundaries(value, band):
    assert aqi_mod.categorize(value)[0] == band


def test_categorize_rejects_bad_input():
    with pytest.raises(ValueError):
        aqi_mod.categorize(-1)


@pytest.mark.parametrize("bad", [{"city": ""}, {"city": "<script>"}, {"city": "Delhi", "commute": "rocket"},
                                 {"city": "Delhi", "household": ["x"]}, {"city": "Delhi", "language": "xx"}, "str"])
def test_validate_rejects(bad):
    with pytest.raises(ValueError):
        planner.validate_profile(bad)


def test_validate_accepts_and_dedupes():
    p = planner.validate_profile({"city": "Bhubaneswar", "household": ["elderly", "elderly"]})
    assert p["household"] == ["elderly"] and p["language"] == "en"


@pytest.mark.parametrize("value", [30, 150, 320])
def test_fallback_has_all_sections_with_impact(value):
    plan = planner.fallback_plan(GOOD, dict(AIR, aqi=value))
    for s in planner.SECTIONS:
        assert plan[s] and all(i["impact"] and i["action"] for i in plan[s])


def test_fallback_adds_mask_when_unhealthy():
    titles = [i["title"] for i in planner.fallback_plan(GOOD, AIR)["routines"]]
    assert any("N95" in t for t in titles)


def test_prompt_sets_language_and_json():
    prompt = planner.build_prompt(dict(GOOD, language="hi"), AIR)
    assert "Hindi" in prompt and "JSON" in prompt


def test_clean_rejects_malformed_model_output():
    with pytest.raises(ValueError):
        planner._clean({"summary": "x"})


def test_generate_plan_falls_back_without_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    _, source = planner.generate_plan(GOOD, AIR)
    assert source == "fallback"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(app_mod, "fetch_air_quality", lambda city: AIR)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app_mod._hits.clear()
    return app_mod.app.test_client()


def test_plan_endpoint_ok(client):
    r = client.post("/api/plan", json={"city": "Delhi"})
    assert r.status_code == 200 and r.json["air"]["aqi"] == 320 and r.json["plan"]["routines"]


def test_plan_endpoint_validation_error(client):
    assert client.post("/api/plan", json={"city": "!"}).status_code == 400


def test_upstream_error_maps_to_502(client, monkeypatch):
    def boom(city):
        raise aqi_mod.AirQualityError("down")
    monkeypatch.setattr(app_mod, "fetch_air_quality", boom)
    assert client.post("/api/plan", json={"city": "Delhi"}).status_code == 502


def test_rate_limit(client):
    codes = [client.post("/api/plan", json={"city": "Delhi"}).status_code for _ in range(22)]
    assert codes[-1] == 429


def test_security_headers_and_health(client):
    r = client.get("/healthz")
    assert r.json == {"status": "ok"} and "Content-Security-Policy" in r.headers
    assert client.get("/").status_code == 200
