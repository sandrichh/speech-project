import requests
import streamlit as st

API_URL = "http://localhost:8000"

st.set_page_config(page_title="Speech Diarization", page_icon="🎙️")
st.title("🎙️ Speech Diarization")

try:
    r = requests.get(f"{API_URL}/health", timeout=3)
    st.success(f"Backend работи: {r.json()}")
except requests.exceptions.RequestException:
    st.error("Backend не е стартуван. Стартувај: uvicorn backend.app.main:app --reload")
