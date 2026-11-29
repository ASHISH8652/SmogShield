"""SmogShield - Streamlit app. Run: streamlit run app.py"""
import html
import os
import time

import pandas as pd
import streamlit as st

from aqi import AirQualityError, fetch_air_quality, fmt_hour
from planner import COMMUTES, HOMES, LANGS, generate_plan, validate_profile

st.set_page_config(page_title="SmogShield", page_icon="🌫️", layout="wide")

HOUSEHOLD = {"children": "Children", "elderly": "Older adults", "breathing": "Someone with breathing trouble"}
GROUPS = (("routines", "Daily routines"), ("indoor", "Indoor air"), ("alternatives", "Cleaner alternatives"))
MAX_CALLS_PER_MINUTE = 10


def load_secrets():
    """Expose Streamlit secrets as env vars so planner.py can read them."""
    for name in ("GEMINI_API_KEY", "GEMINI_MODEL"):
        try:
            value = st.secrets.get(name)
        except Exception:  # no secrets file configured
            value = None
        if value and not os.environ.get(name):
            os.environ[name] = str(value)


def throttled():
    """Per-session limit so one visitor cannot burn the API quota."""
    now = time.time()
    calls = [t for t in st.session_state.get("calls", []) if now - t < 60]
    if len(calls) >= MAX_CALLS_PER_MINUTE:
        return True
    st.session_state["calls"] = calls + [now]
    return False


def plan_text(air, plan):
    lines = [f"SmogShield plan: {air['place']} (AQI {air['aqi']}, {air['label']})", "", plan["summary"], ""]
    for key, title in GROUPS:
        lines.append(title.upper())
        for it in plan[key]:
            lines += [f"- {it['title']}: {it['action']} Why it matters: {it['impact']}"]
        lines.append("")
    return "\n".join(lines)


def render(air, plan, source):
    st.markdown(
        f"<div style='border-left:12px solid {air['colour']};background:#fff;padding:1rem 1.25rem;border-radius:6px'>"
        f"<div style='font:700 3.5rem/1 Georgia,serif'>{int(air['aqi'])}</div>"
        f"<div style='font-weight:700;font-size:1.15rem'>{html.escape(air['label'])} air in {html.escape(air['place'])}</div>"
        f"</div>",
        unsafe_allow_html=True,
    )
    st.write(plan["summary"])
    w = air.get("window")
    if w:
        st.success(f"Cleanest time to go out today: {fmt_hour(w['best_start'])} to {fmt_hour(w['best_start'] + w['span'])} "
                   f"(forecast AQI about {w['best_avg']}, versus about {w['worst_avg']} around {fmt_hour(w['worst_start'])}).")
    if air.get("hourly"):
        st.caption("Forecast AQI by hour today (local time)")
        st.line_chart(pd.DataFrame(air["hourly"]).set_index("hour"), height=200)
    for key, title in GROUPS:
        st.subheader(title)
        for item in plan[key]:
            with st.container(border=True):
                st.markdown(f"**{item['title']}**")
                st.write(item["action"])
                st.markdown(f"*Why it matters:* {item['impact']}")
    st.download_button("Download plan (.txt)", plan_text(air, plan), file_name="smogshield_plan.txt")
    st.caption(
        "Plan source: " + ("Google Gemini" if source == "gemini" else "built-in rules (AI unavailable)")
        + ". Air data: Open-Meteo. General guidance, not medical advice."
    )


def main():
    load_secrets()
    st.title("SmogShield")
    st.write("Check the air in your city, then get a plan for your family's day. Each step explains what it changes.")
    left, right = st.columns([1, 2], gap="large")

    with left:
        with st.form("profile"):
            city = st.text_input("City", max_chars=60, placeholder="e.g. Delhi, Bhubaneswar")
            commute = st.selectbox("How do you usually travel?", list(COMMUTES), index=1,
                                   format_func=lambda k: COMMUTES[k].capitalize())
            home = st.selectbox("Where do you live?", list(HOMES), format_func=lambda k: HOMES[k].capitalize())
            household = st.multiselect("Who is at home?", list(HOUSEHOLD), format_func=HOUSEHOLD.get)
            purifier = st.checkbox("We have an air purifier")
            language = st.selectbox("Language", list(LANGS), format_func=LANGS.get)
            submitted = st.form_submit_button("Get my plan", type="primary")

    with right:
        if submitted:
            try:
                profile = validate_profile({"city": city, "commute": commute, "home": home,
                                            "household": household, "purifier": purifier, "language": language})
            except ValueError as exc:
                st.error(str(exc))
            else:
                if throttled():
                    st.warning("Too many requests. Please wait a minute.")
                else:
                    with st.spinner("Checking the air and building your plan..."):
                        try:
                            air = fetch_air_quality(profile["city"])
                        except AirQualityError as exc:
                            st.error(str(exc))
                        else:
                            plan, source = generate_plan(profile, air)
                            st.session_state["result"] = (air, plan, source)
        result = st.session_state.get("result")
        if result:
            render(*result)
        else:
            st.info("Your plan will appear here once you enter a city.")


main()
