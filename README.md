# SmogShield: Urban Air Quality Assistant

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Flask](https://img.shields.io/badge/flask-3.0-lightgrey)
![Gemini](https://img.shields.io/badge/GenAI-Google%20Gemini-4285F4)
![Tests](https://img.shields.io/badge/tests-27%20passing-brightgreen)

A GenAI assistant that helps families and communities navigate severe winter smog. Enter a city and a few household details. SmogShield reads the live air quality and returns a personalised plan of **low-emission daily routines, indoor air quality hacks and sustainable alternatives**. Every recommendation includes a plain-language **"Why it matters"** explanation of the direct impact of that choice.

Built for Hack2skill **PromptWars, Challenge 6: Urban Air Quality Assistant**.

- **Live demo:** YOUR-DEPLOYED-LINK
- **Demo video:** YOUR-VIDEO-LINK
- **Repository:** https://github.com/YOUR-USERNAME/smogshield

---

## Table of Contents
1. [Features](#features)
2. [How It Works](#how-it-works)
3. [Problem Statement Alignment](#problem-statement-alignment)
4. [Tech Stack](#tech-stack)
5. [Project Structure](#project-structure)
6. [Getting Started](#getting-started)
7. [API Reference](#api-reference)
8. [Testing](#testing)
9. [Deployment](#deployment)
10. [Security](#security)
11. [Accessibility](#accessibility)
12. [Efficiency](#efficiency)
13. [Limitations](#limitations)
14. [Roadmap](#roadmap)

---

## Features
- **Live air quality:** US AQI, PM2.5 and PM10 for any city, with a plain-language category.
- **Personalised plans:** tailored to commute mode, home type, household (children, older adults, breathing trouble) and purifier ownership.
- **Impact explained:** every action carries a "Why it matters" line.
- **Multilingual:** English, Hindi and Odia output.
- **Resilient:** a deterministic rule-based plan is returned if the AI service is unavailable.
- **Safe by design:** whitelisted inputs, schema-checked model output, rate limiting and strict security headers.

## How It Works
```
User input ──► Validation ──► Geocode + live AQI (Open-Meteo, cached 15 min)
                                   │
                                   ▼
                     Prompt builder (whitelisted fields only)
                                   │
                                   ▼
                     Google Gemini (JSON mode) ──► Schema check
                                   │                    │ fails / unavailable
                                   ▼                    ▼
                              Personalised plan   Rule-based fallback plan
                                   │
                                   ▼
                      UI rendered with textContent (no HTML injection)
```

## Problem Statement Alignment
| Requirement | Implementation |
|---|---|
| Navigate severe winter smog | Live AQI with tiered advice (masks, timing, staying indoors) |
| Low-emission daily routines | `routines` section, adapted to commute mode |
| Indoor air quality hacks | `indoor` section, adapted to home type and purifier |
| Sustainable alternatives | `alternatives` section (cooking fuel, no open burning, greenery) |
| Tailored to location and lifestyle | City, commute, home, household and language inputs |
| Explain direct impact of choices | Every item includes an `impact` explanation |

## Tech Stack
- **Backend:** Python, Flask, Gunicorn
- **GenAI:** Google Gemini API (`gemini-2.5-flash`, JSON response mode)
- **Data:** Open-Meteo Geocoding and Air Quality APIs (no API key required)
- **Frontend:** semantic HTML, vanilla CSS and JavaScript (no build step)
- **Testing:** pytest

## Project Structure
```
smogshield/
├── app.py              # Flask app, routes, rate limiting, security headers
├── aqi.py              # Geocoding, live AQI lookup, AQI bands, TTL cache
├── planner.py          # Input validation, Gemini prompt/call, fallback plan
├── templates/
│   └── index.html      # Accessible single-page UI
├── static/
│   ├── style.css
│   └── app.js          # Form handling and safe rendering
├── tests/
│   └── test_core.py    # 27 unit and endpoint tests
├── requirements.txt
├── Procfile            # Gunicorn start command
├── .env.example        # Environment variable template
└── README.md
```

## Getting Started

### Prerequisites
- Python 3.10+
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey) (optional; without it the app uses the rule-based fallback)

### Installation
```bash
git clone https://github.com/YOUR-USERNAME/smogshield.git
cd smogshield
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Configuration
```bash
cp .env.example .env
```
| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | No | Enables AI-generated plans. Never commit this value. |
| `GEMINI_MODEL` | No | Defaults to `gemini-2.5-flash`. |

Load the variables, then start the app:
```bash
export $(grep -v '^#' .env | xargs)      # Windows PowerShell: set each variable with $env:NAME="value"
python app.py
```
Open http://127.0.0.1:5000.

## API Reference

### `POST /api/plan`
**Request body**
```json
{
  "city": "Delhi",
  "commute": "public",
  "home": "apartment",
  "household": ["children", "elderly"],
  "purifier": false,
  "language": "en"
}
```
| Field | Allowed values |
|---|---|
| `city` | 2–60 characters (letters, spaces, `. , ' -`) |
| `commute` | `walk_cycle`, `public`, `two_wheeler`, `car` |
| `home` | `apartment`, `house` |
| `household` | any of `children`, `elderly`, `breathing` |
| `purifier` | boolean |
| `language` | `en`, `hi`, `or` |

**Response `200`**
```json
{
  "air": { "place": "Delhi, India", "aqi": 182, "label": "Unhealthy", "colour": "#C62828", "pm25": 96.4, "pm10": 140.2 },
  "plan": {
    "summary": "...",
    "routines":     [{ "title": "...", "action": "...", "impact": "..." }],
    "indoor":       [{ "title": "...", "action": "...", "impact": "..." }],
    "alternatives": [{ "title": "...", "action": "...", "impact": "..." }]
  },
  "source": "gemini"
}
```
`source` is `gemini` for AI-generated plans or `fallback` for the rule-based plan.

**Errors:** `400` invalid input, `429` rate limit exceeded, `502` air quality data unavailable.

### `GET /healthz`
Returns `{"status": "ok"}` for health checks.

## Testing
```bash
pytest -q
```
The suite covers AQI band boundaries, input validation (including malicious input), prompt construction, fallback plan completeness, rejection of malformed model output, endpoint success and error paths, rate limiting and security headers. External APIs are mocked, so tests run offline.

## Deployment
Deployed on [Render](https://render.com):
1. Create a **Web Service** from this repository.
2. Build command: `pip install -r requirements.txt`
3. Start command: `gunicorn app:app`
4. Add the `GEMINI_API_KEY` environment variable.
5. Set the health check path to `/healthz`.

## Security
- API key stored only in environment variables; `.env` is git-ignored.
- Every user field except the city is checked against a fixed whitelist. The city is used only for geocoding and is never inserted into the AI prompt, which limits prompt injection.
- Model output is parsed as JSON, schema-checked, type-checked and length-capped before it reaches the browser.
- The UI renders with `textContent`, never `innerHTML`, which prevents XSS.
- Requests are capped at 8 KB and rate limited per IP (20 per minute).
- Headers: `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy`. No inline scripts are used.

## Accessibility
- Semantic landmarks, labelled form controls and a skip link.
- `aria-live` results region with `aria-busy` while loading.
- Visible keyboard focus and `prefers-reduced-motion` support.
- AQI is shown as a number and a word, never by colour alone.
- Responsive layout, system fonts and high-contrast text.

## Efficiency
- AQI results are cached for 15 minutes per city.
- Short, structured prompts with JSON-mode output.
- Strict upstream timeouts (8 s for data, 25 s for the AI call).
- No frontend build step or third-party scripts.

## Limitations
- Recommendations are general guidance, **not medical advice**.
- AQI comes from a modelled data source and may differ from a nearby ground monitor.
- Impact explanations are qualitative and do not claim exact exposure numbers.

## Roadmap
- Neighbourhood-level data from ground monitors (for example CPCB stations).
- Community mode for schools and housing societies.
- Push alerts when AQI crosses a chosen threshold.
- Offline-friendly installable web app.

## Acknowledgements
Air quality data by [Open-Meteo](https://open-meteo.com). Plans generated with Google Gemini. Built with AI assistance for the Hack2skill PromptWars challenge.
