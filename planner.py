"""Profile validation, Gemini prompt/response handling and a rule-based fallback."""
import json
import os
import re
import requests

COMMUTES = {"walk_cycle": "walk or cycle", "public": "bus/metro/train", "two_wheeler": "two-wheeler", "car": "car"}
HOMES = {"apartment": "apartment", "house": "independent house"}
LANGS = {"en": "English", "hi": "Hindi", "or": "Odia"}
HOUSEHOLD = {"children", "elderly", "breathing"}
SECTIONS = ("routines", "indoor", "alternatives")


def validate_profile(data):
    """Whitelist every field so free text never reaches the prompt except the city
    (which is only used for geocoding, not placed in the prompt)."""
    if not isinstance(data, dict):
        raise ValueError("Send a JSON object.")
    city = str(data.get("city", "")).strip()
    if not 2 <= len(city) <= 60 or not re.fullmatch(r"[\w .,'\-]+", city):
        raise ValueError("Enter a city name (2-60 letters).")
    commute = data.get("commute", "public")
    home = data.get("home", "apartment")
    lang = data.get("language", "en")
    if commute not in COMMUTES or home not in HOMES or lang not in LANGS:
        raise ValueError("Choose one of the listed options.")
    household = data.get("household", [])
    if not isinstance(household, list) or not set(household) <= HOUSEHOLD:
        raise ValueError("Invalid household selection.")
    return {"city": city, "commute": commute, "home": home, "language": lang,
            "household": sorted(set(household)), "purifier": bool(data.get("purifier"))}


def build_prompt(profile, air):
    return (
        "You are an urban air-quality advisor for Indian families. Reply with JSON only.\n"
        f"Current US AQI: {air['aqi']} ({air['label']}), PM2.5: {air['pm25']} ug/m3, PM10: {air['pm10']} ug/m3 "
        f"in {air['place']}.\n"
        f"Household: {', '.join(profile['household']) or 'adults only'}. Commute: {COMMUTES[profile['commute']]}. "
        f"Home: {HOMES[profile['home']]}. Air purifier: {'yes' if profile['purifier'] else 'no'}.\n"
        f"Write all text in {LANGS[profile['language']]}.\n"
        'Schema: {"summary": str, "routines": [item], "indoor": [item], "alternatives": [item]} where '
        'item = {"title": str, "action": str, "impact": str}. 3 items per list. '
        '"impact" must explain, in plain words, what this choice changes for exposure or emissions. '
        "Do not invent statistics; use qualitative or well-established claims only. "
        "Prefer low-cost, practical steps. Do not give medical diagnoses."
    )


def _clean(plan):
    """Keep only expected keys/types and cap lengths."""
    if not isinstance(plan, dict) or not isinstance(plan.get("summary"), str):
        raise ValueError("bad plan")
    out = {"summary": plan["summary"][:400]}
    for s in SECTIONS:
        items = plan.get(s)
        if not isinstance(items, list) or not items:
            raise ValueError("bad plan")
        out[s] = [{k: str(i.get(k, ""))[:300] for k in ("title", "action", "impact")}
                  for i in items[:5] if isinstance(i, dict)]
    return out


def call_gemini(prompt):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}},
        timeout=25,
    )
    r.raise_for_status()
    return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])


def fallback_plan(profile, air):
    """Deterministic advice used when Gemini is unavailable, so the app never dead-ends."""
    tier = 0 if air["aqi"] <= 100 else 1 if air["aqi"] <= 200 else 2
    routines = [
        ("Pick your outdoor window", "Do walks and exercise when the air is cleanest, usually after midday in winter.",
         "Winter smog is usually worst in the early morning and night, so timing alone lowers what you breathe in."),
        ("Combine errands", "Bundle trips into one outing instead of several short ones.",
         "Fewer cold starts and less idling means fewer tailpipe emissions in your lane."),
    ]
    if profile["commute"] in ("car", "two_wheeler"):
        routines.append(("Share or switch one trip a week", "Carpool or take metro/bus for one regular trip.",
                         "A shared ride removes a vehicle's emissions from the same road."))
    else:
        routines.append(("Keep leaving the car behind", "Stay with walking, cycling or public transport.",
                         "You already avoid adding vehicle exhaust to the street air."))
    if tier >= 1:
        routines.insert(0, ("Wear a fitted N95/FFP2 outdoors", "Choose a snug mask over a loose cloth one.",
                            "A well-fitted respirator filters most fine particles (PM2.5); loose masks leak at the edges."))
    if "children" in profile["household"] or "elderly" in profile["household"] or "breathing" in profile["household"]:
        routines.insert(0, ("Protect sensitive family members", "Keep children, elders and anyone with breathing trouble indoors on high-AQI hours.",
                            "These groups feel the effects of fine particles sooner and more strongly."))
    indoor = [
        ("Ventilate briefly at the cleanest hour", "Open windows for 10-15 minutes at midday, then close them.",
         "You refresh indoor air without letting smog in all day."),
        ("Use the kitchen exhaust", "Run the chimney or exhaust fan while cooking and for 10 minutes after.",
         "Cooking is a major indoor source of particles; venting removes them at the source."),
        ("Wet-mop instead of sweeping", "Damp-mop floors and wipe surfaces.",
         "Sweeping lifts settled dust back into the air you breathe."),
    ]
    if profile["purifier"]:
        indoor[0] = ("Run the purifier in the room you use most", "Keep doors closed and use it where the family sleeps.",
                     "A purifier works best in a closed room where the air is recirculated.")
    elif tier >= 1:
        indoor.append(("Seal door and window gaps", "Use draught strips on gaps and keep one room as the clean room.",
                       "Fewer leaks means less outdoor smog enters that room."))
    alternatives = [
        ("Switch to a cleaner cooking fuel", "Use LPG, PNG or induction where you can.",
         "Burning wood, dung or coal indoors produces far more particles than gas or electric cooking."),
        ("Never burn waste or leaves", "Take garden waste to a composting point and report open burning.",
         "Open burning is a direct local source of PM2.5 that your neighbours also breathe."),
        ("Plant and keep low-maintenance greenery", "Choose hardy local plants for balcony or courtyard.",
         "Plants won't clean a room alone, but they reduce dust and help local heat and shade."),
    ]
    mk = lambda rows: [{"title": t, "action": a, "impact": i} for t, a, i in rows[:4]]
    return {"summary": f"AQI in {air['place']} is {air['aqi']} ({air['label']}). Here is a plan for your household today.",
            "routines": mk(routines), "indoor": mk(indoor), "alternatives": mk(alternatives)}


def generate_plan(profile, air):
    try:
        plan = call_gemini(build_prompt(profile, air))
        if plan:
            return _clean(plan), "gemini"
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        pass
    return fallback_plan(profile, air), "fallback"
