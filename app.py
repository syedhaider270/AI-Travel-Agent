import os
import streamlit as st
import folium
from streamlit_folium import st_folium
from dotenv import load_dotenv

from agent import run_travel_agent
from tools import geocode_location

load_dotenv()

st.set_page_config(
    page_title="TravelMate AI",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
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
.section-title { font-family:'Manrope',sans-serif; font-weight:800; color:#1d3152; }
</style>
""", unsafe_allow_html=True)

def secret_or_env(name):
    try:
        return st.secrets.get(name, os.getenv(name, ""))
    except Exception:
        return os.getenv(name, "")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_destination" not in st.session_state:
    st.session_state.last_destination = "Islamabad"

with st.sidebar:
    st.markdown("## ✈️ TravelMate AI")
    st.caption("Your intelligent travel planning agent")
    if st.button("＋  New chat", use_container_width=True, type="primary"):
        st.session_state.messages = []
        st.session_state.last_destination = "Islamabad"
        st.rerun()

    st.markdown("---")
    st.markdown("### ⚙️ API configuration")
    gemini_key = st.text_input("Google Gemini API key", value=secret_or_env("GOOGLE_API_KEY"),
                               type="password", help="Get a key from Google AI Studio.")
    tavily_key = st.text_input("Tavily API key", value=secret_or_env("TAVILY_API_KEY"),
                               type="password", help="Required for destination research.")
    model_name = st.text_input("Gemini model", value=secret_or_env("GEMINI_MODEL") or "gemini/gemini-3.5-flash-lite")
    st.caption("Open-Meteo weather and geocoding are keyless for eligible non-commercial use.")
    st.markdown("---")
    st.markdown("### 🧭 Travel preferences")
    currency = st.selectbox("Preferred currency", ["PKR", "USD", "EUR", "GBP", "AED"], index=0)
    travel_style = st.selectbox("Travel style", ["Balanced", "Budget", "Comfort", "Adventure", "Family"])
    st.markdown("---")
    st.markdown("### 🔌 Agent capabilities")
    st.markdown("🔎 Destination research  \n🌤️ Live weather & forecast  \n🗓️ Personalized itineraries")
    st.markdown("---")
    st.caption("TravelMate AI · CrewAI + Gemini")

col1, col2 = st.columns([1, 0.18])
with col1:
    st.markdown("""
    <div class="hero">
      <span class="pill">✦ AI-POWERED TRAVEL COMPANION</span>
      <h1>Where would you like to go?</h1>
      <p>Explore destinations, understand the weather, and build a trip that fits your time and budget.</p>
    </div>
    """, unsafe_allow_html=True)

if not st.session_state.messages:
    st.markdown("#### Start with an idea")
    suggestions = [
        ("🏛️ History & culture", "Plan a 3-day trip to Islamabad focused on historical places and culture."),
        ("🌿 Nature escape", "Find the best nature attractions around Islamabad for a weekend."),
        ("🌦️ Weather check", "Check the current weather and 7-day forecast for Murree, with travel advice."),
        ("🗺️ Build an itinerary", "Create a 4-day budget itinerary for Lahore for a family. Budget: 40,000 PKR."),
    ]
    cards = st.columns(4)
    for i, (label, prompt) in enumerate(suggestions):
        with cards[i]:
            st.markdown(f'<div class="feature"><b>{label}</b><br><small>Try this prompt</small></div>', unsafe_allow_html=True)
            if st.button("Use prompt", key=f"suggest_{i}", use_container_width=True):
                st.session_state.pending_prompt = prompt
                st.rerun()
else:
    st.markdown('<div class="caption-muted">Your conversation · Ask follow-up questions to refine your plan.</div>', unsafe_allow_html=True)

# Conversation transcript
for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "✈️"):
        st.markdown(msg["content"])

prompt = st.chat_input("Ask TravelMate anything about your trip…")
if st.session_state.get("pending_prompt"):
    prompt = st.session_state.pop("pending_prompt")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)

    if not gemini_key.strip():
        response = "Please add your **Google Gemini API key** in the sidebar to start the AI travel assistant."
        with st.chat_message("assistant", avatar="✈️"):
            st.markdown(response)
        st.session_state.messages.append({"role": "assistant", "content": response})
    else:
        with st.chat_message("assistant", avatar="✈️"):
            with st.spinner("TravelMate is researching and planning…"):
                try:
                    result = run_travel_agent(
                        user_message=prompt,
                        conversation_history=st.session_state.messages[:-1],
                        gemini_api_key=gemini_key.strip(),
                        tavily_api_key=tavily_key.strip(),
                        model_name=model_name.strip() or "gemini/gemini-3.5-flash-lite",
                        currency=currency,
                        travel_style=travel_style,
                    )
                    response = result["answer"]
                    st.markdown(response)
                    if result.get("tools_used"):
                        st.caption("Tools used: " + " · ".join(result["tools_used"]))
                    st.session_state.last_destination = result.get("destination") or st.session_state.last_destination
                except Exception as exc:
                    response = (
                        "I couldn't complete that request. Please check your Gemini/Tavily API "
                        f"configuration and try again.\n\nTechnical detail: `{type(exc).__name__}: {exc}`"
                    )
                    st.error(response)
        st.session_state.messages.append({"role": "assistant", "content": response})

# Map panel: city-level locator, not a claim that each attraction is geocoded.
st.markdown("---")
st.markdown('<div class="section-title">🗺️ Explore on the map</div>', unsafe_allow_html=True)
map_col, info_col = st.columns([1.55, 1])
with map_col:
    map_query = st.text_input("Find a city or destination", value=st.session_state.last_destination,
                              label_visibility="collapsed", placeholder="Enter a city or destination")
    if map_query:
        coords = geocode_location(map_query)
        if coords:
            fmap = folium.Map(location=[coords["latitude"], coords["longitude"]], zoom_start=11,
                              tiles="OpenStreetMap", control_scale=True)
            folium.Marker(
                [coords["latitude"], coords["longitude"]],
                tooltip=coords["name"],
                popup=f"<b>{coords['name']}</b><br>City-level destination marker",
                icon=folium.Icon(color="blue", icon="plane", prefix="fa"),
            ).add_to(fmap)
            st_folium(fmap, height=360, use_container_width=True, returned_objects=[])
        else:
            st.info("Location not found. Try a city name with its country.")
with info_col:
    st.markdown("""
    <div class="feature">
      <b>How the map works</b><br>
      <small>Uses Open-Meteo geocoding to locate the selected city and OpenStreetMap tiles for the basemap. No CARTO API key is required. Attraction-level pins are only added when reliable coordinates are available.</small>
    </div>
    """, unsafe_allow_html=True)
    st.markdown("""
    <div class="feature" style="margin-top:12px">
      <b>Travel responsibly</b><br>
      <small>Weather can change. Costs are estimates, and opening hours, tickets, transport, and bookings should be confirmed with providers before travel.</small>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<div style='text-align:center;color:#8793a6;font-size:.78rem;padding:24px 0 0'>TravelMate AI · Plan thoughtfully. Travel confidently.</div>", unsafe_allow_html=True)
