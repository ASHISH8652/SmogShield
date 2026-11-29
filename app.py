import time
from collections import defaultdict, deque

from flask import Flask, jsonify, render_template, request

from aqi import AirQualityError, fetch_air_quality
from planner import generate_plan, validate_profile

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024  # requests are tiny; reject anything larger

RATE_LIMIT, WINDOW = 20, 60  # 20 plan requests per IP per minute
_hits = defaultdict(deque)


def _client_ip():
    fwd = request.headers.get("X-Forwarded-For", "")
    return fwd.split(",")[0].strip() or request.remote_addr or "unknown"


def _rate_limited(ip):
    now, q = time.time(), _hits[ip]
    while q and now - q[0] > WINDOW:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


@app.after_request
def security_headers(resp):
    resp.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/healthz")
def healthz():
    return jsonify(status="ok")


@app.post("/api/plan")
def plan():
    if _rate_limited(_client_ip()):
        return jsonify(error="Too many requests. Please wait a minute."), 429
    try:
        profile = validate_profile(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    try:
        air = fetch_air_quality(profile["city"])
    except AirQualityError as exc:
        return jsonify(error=str(exc)), 502
    result, source = generate_plan(profile, air)
    return jsonify(air=air, plan=result, source=source)


if __name__ == "__main__":
    app.run(debug=False)
