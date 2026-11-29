# SmogShield - Urban Air Quality Assistant

A GenAI assistant that helps families and communities get through severe winter smog.
Enter a city and a few household details; SmogShield reads the live air quality and returns
**low-emission daily routines, indoor air hacks and sustainable alternatives**, each with a
plain-language **"Why it matters"** line explaining the direct impact of the choice.

Built for Hack2skill PromptWars, Challenge 6.

## How it works
1. `aqi.py` geocodes the city and reads live US AQI / PM2.5 / PM10 from Open-Meteo (no key needed), cached for 15 minutes.
2. `planner.py` validates the profile, builds a constrained prompt and calls **Google Gemini** for a JSON plan in English, Hindi or Odia.
3. The model output is schema-checked and trimmed. If Gemini is unavailable, a deterministic rule-based plan is returned so the app still works.
4. `static/app.js` renders the plan with `textContent` only (no HTML injection).

## Problem statement alignment
| Requirement | Where |
|---|---|
| Navigate severe winter smog | Live AQI + AQI-tiered advice (mask, timing, staying indoors) |
| Low-emission daily routines | `routines` section, adapted to commute mode |
| Indoor air quality hacks | `indoor` section, adapted to home type and purifier |
| Sustainable alternatives | `alternatives` section (cooking fuel, no open burning, greenery) |
| Tailored to location and lifestyle | City, commute, home, household, language inputs |
| Explain direct impact of choices | Every item has an `impact` explanation |

## Run locally
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add GEMINI_API_KEY, then: export $(cat .env | xargs)
python app.py                   # http://127.0.0.1:5000
pytest -q
```

## Deploy (Render)
New Web Service from this repo; build `pip install -r requirements.txt`; start `gunicorn app:app`;
set `GEMINI_API_KEY` as an environment variable. Health check path: `/healthz`.

## Quality notes
- **Security:** key only in env vars; strict input whitelist (the city is never placed in the prompt); 8 KB request cap; per-IP rate limit; CSP, nosniff and no-referrer headers; no inline scripts.
- **Efficiency:** AQI cache (15 min), short prompt, JSON-mode output, 8 s / 25 s upstream timeouts.
- **Testing:** `tests/test_core.py` covers AQI bands, validation, prompt, fallback, malformed model output, endpoint errors, rate limit and headers.
- **Accessibility:** semantic landmarks, labelled controls, skip link, `aria-live` results, visible focus, reduced-motion support, AQI shown as a number and a word (never colour alone), responsive layout.

## Limits
Guidance is general, not medical advice. AQI comes from a modelled forecast source and may differ from a nearby ground monitor.
