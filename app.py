import os
from typing import Any

import folium
import streamlit as st
from dotenv import load_dotenv
from streamlit_folium import st_folium

from agent import run_travel_agent
from tools import geocode_location

load_dotenv()

DEFAULT_COORDS: tuple[float, float] = (24.8607, 67.0011)

st.set_page_config(
    page_title="TravelMate AI",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
:root { --tm-ink:#17243a; --tm-muted:#68778d; --tm-blue:#3267e9; --tm-mint:#dff8ef; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:linear-gradient(135deg,#f6f9ff 0%,#f7fbfa 48%,#f7f8fc 100%); color:var(--tm-ink); }
.block-container { max-width:1180px; padding-top:1.6rem; padding-bottom:3rem; }
[data-testid="stSidebar"] { background:#101c32; }
[data-testid="stSidebar"] * { color:#eef4ff !important; }
[data-testid="stSidebar"] .stTextInput input { color:#17243a !important; }
[data-testid="stSidebar"] .stButton button { border-radius:12px; font-weight:600; }
.hero { padding:1.5rem 1.7rem; border-radius:24px; color:white;
 background:linear-gradient(115deg,#142b50 0%,#2856a6 58%,#3d8d9a 100%);
 box-shadow:0 14px 40px rgba(34,73,130,.16); margin-bottom:1.3rem; }
.hero h1 { font-family:'Manrope',sans-serif; font-size:2.15rem; margin:0; color:white; }
.hero p { color:#e4edff; margin:.4rem 0 0 0; font-size:1rem; }
.pill { display:inline-block; background:rgba(255,255,255,.15); padding:5px 11px;
 border-radius:30px; font-size:.78rem; margin-bottom:.7rem; }
.feature { background:white; border:1px solid #e8edf5; border-radius:16px; padding:14px 16px; min-height:90px; }
.feature b { color:#1e3152; }
.feature small { color:#738198; }
.stChatMessage { background:rgba(255,255,255,.82); border:1px solid #e9eef6; border-radius:18px; }
div[data-testid="stChatInput"] { border-radius:18px; }
.caption-muted { color:#718097; font-size:.85rem; }
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_data(ttl=3600, show_spinner=False)
def _cached_geocode(place: str) -> Any:
    return geocode_location(place)


def _normalize_coords(raw_coords: Any) -> tuple[float, float]:
    """Safely normalize geocoder output to (lat, lon) or fall back to Karachi."""
    if isinstance(raw_coords, dict):
        lat = raw_coords.get("lat", raw_coords.get("latitude"))
        lon = raw_coords.get("lon", raw_coords.get("lng", raw_coords.get("longitude")))
        if lat is not None and lon is not None:
            try:
                return float(lat), float(lon)
            except (TypeError, ValueError):
                return DEFAULT_COORDS
        return DEFAULT_COORDS

    if isinstance(raw_coords, (list, tuple)) and len(raw_coords) >= 2:
        try:
            return float(raw_coords[0]), float(raw_coords[1])
        except (TypeError, ValueError):
            return DEFAULT_COORDS

    return DEFAULT_COORDS


if "messages" not in st.session_state:
    st.session_state.messages = []
if "map_target" not in st.session_state:
    st.session_state.map_target = "Karachi, Pakistan"

with st.sidebar:
    st.markdown("### TravelMate Settings")
    gemini_key = st.text_input(
        "Gemini API Key",
        value=os.getenv("GEMINI_API_KEY", os.getenv("GOOGLE_API_KEY", "")),
        type="password",
    )
    tavily_key = st.text_input(
        "Tavily API Key (optional)",
        value=os.getenv("TAVILY_API_KEY", ""),
        type="password",
    )
    model_name = st.text_input(
        "Model",
        value=os.getenv("GEMINI_MODEL", "gemini/gemini-2.5-flash"),
    )
    currency = st.selectbox("Currency", ["PKR", "USD", "EUR", "GBP", "AED"], index=0)
    travel_style = st.selectbox(
        "Travel Style",
        ["Balanced", "Budget", "Luxury", "Adventure", "Family"],
        index=0,
    )
    map_query = st.text_input("Map Destination", value=st.session_state.map_target)
    if st.button("Update Map", use_container_width=True):
        st.session_state.map_target = map_query.strip() or "Karachi, Pakistan"
    if st.button("Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

st.markdown(
    """
<div class="hero">
  <div class="pill">CrewAI • Streamlit • Folium</div>
  <h1>TravelMate AI</h1>
  <p>Plan routes, check weather, estimate budgets, and explore destinations interactively.</p>
</div>
""",
    unsafe_allow_html=True,
)

c1, c2, c3 = st.columns(3)
with c1:
    st.markdown(
        '<div class="feature"><b>Smart Itineraries</b><br><small>Day-by-day plans tailored to your pace.</small></div>',
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        '<div class="feature"><b>Live Context</b><br><small>Weather checks and destination search.</small></div>',
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        '<div class="feature"><b>Interactive Map</b><br><small>Pin destinations directly on Folium.</small></div>',
        unsafe_allow_html=True,
    )

st.markdown("")

chat_col, map_col = st.columns([1.35, 1], gap="large")

with chat_col:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    prompt = st.chat_input("Where do you want to go next?")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        if not gemini_key.strip():
            reply = "Please enter your **Gemini API Key** in the sidebar to run TravelMate AI."
        else:
            with st.spinner("Planning your trip..."):
                try:
                    result = run_travel_agent(
                        user_message=prompt,
                        conversation_history=st.session_state.messages[:-1],
                        gemini_api_key=gemini_key.strip(),
                        tavily_api_key=tavily_key.strip(),
                        model_name=model_name.strip(),
                        currency=currency,
                        travel_style=travel_style,
                    )
                    reply = result.get("response", "No response returned.")
                    destination = result.get("destination")
                    if isinstance(destination, str) and destination.strip():
                        st.session_state.map_target = destination.strip()
                except Exception as exc:
                    reply = f"Agent error: `{exc}`"

        st.session_state.messages.append({"role": "assistant", "content": reply})
        with st.chat_message("assistant"):
            st.markdown(reply)
        st.rerun()

with map_col:
    st.markdown("#### Destination Map")
    target = st.session_state.map_target or "Karachi, Pakistan"
    try:
        raw_coords = _cached_geocode(target)
    except Exception:
        raw_coords = None
    lat, lon = _normalize_coords(raw_coords)
    fmap = folium.Map(location=[lat, lon], zoom_start=11)
    folium.Marker([lat, lon], popup=target, tooltip=target).add_to(fmap)
    st_folium(fmap, height=420, use_container_width=True)
    st.markdown(f'<div class="caption-muted">Showing: {target}</div>', unsafe_allow_html=True)
