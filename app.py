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
