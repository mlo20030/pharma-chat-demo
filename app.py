"""Pharma Chat — Streamlit UI for the orchestra.bio demo."""

import base64
import uuid
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv(override=True)

st.set_page_config(
    page_title="Pharma Chat",
    page_icon="💊",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
  * { font-family: 'Inter', sans-serif !important; box-sizing: border-box; }

  [data-testid="stAppViewContainer"] { background: #000000 !important; }
  [data-testid="stMainBlockContainer"] { background: #000000 !important; padding-top: 0 !important; }
  .block-container { padding-top: 0 !important; padding-bottom: 140px !important; max-width: 720px !important; }

  #MainMenu, footer, header,
  [data-testid="stDecoration"],
  [data-testid="stSidebar"],
  .stDeployButton { display: none !important; }

  .pg-header {
    display: flex;
    align-items: center;
    padding: 20px 0 18px;
    border-bottom: 1px solid #1c1c1c;
    margin-bottom: 28px;
  }
  .pg-brand-name { font-size: 15px; font-weight: 600; color: #ffffff; letter-spacing: -0.1px; }

  [data-testid="stChatMessage"] {
    background: #0f0f0f !important;
    border: 1px solid #1c1c1c !important;
    border-radius: 10px !important;
    padding: 10px 14px !important;
    margin-bottom: 14px !important;
  }
  [data-testid="stChatMessage"] p,
  [data-testid="stChatMessage"] li,
  [data-testid="stChatMessage"] span {
    color: #e4e4e7 !important;
    font-size: 14px !important;
    line-height: 1.7 !important;
  }
  [data-testid="stChatMessage"] strong { color: #ffffff !important; }
  [data-testid="stChatMessage"] h2,
  [data-testid="stChatMessage"] h3,
  [data-testid="stChatMessage"] h4 { color: #ffffff !important; }

  [data-testid="stChatMessage"] code:not(pre code) {
    background: #050505 !important;
    color: #93c5fd !important;
    border-radius: 4px !important;
    padding: 1px 6px !important;
    font-size: 13px !important;
    font-family: 'JetBrains Mono', ui-monospace, monospace !important;
  }
  [data-testid="stChatMessage"] pre {
    background: #050505 !important;
    border: 1px solid #1c1c1c !important;
    border-radius: 8px !important;
    padding: 12px !important;
    overflow-x: auto !important;
  }
  [data-testid="stChatMessage"] pre code {
    background: transparent !important;
    color: #e4e4e7 !important;
    padding: 0 !important;
    font-size: 13px !important;
  }

  [data-testid="stChatMessageAvatarUser"],
  [data-testid="stChatMessageAvatarAssistant"] {
    background: #172554 !important;
    color: #93c5fd !important;
    border-radius: 6px !important;
  }

  [data-testid="stChatInputContainer"],
  [data-testid="stChatInputContainer"]:focus-within {
    background: #f4f4f5 !important;
    border: none !important;
    border-top: 1px solid #e4e4e7 !important;
    box-shadow: none !important;
    padding: 12px 16px !important;
  }
  [data-testid="stChatInput"] textarea,
  [data-testid="stChatInput"] textarea:focus,
  [data-testid="stChatInput"] textarea:active,
  [data-testid="stChatInput"] textarea:hover,
  [data-testid="stChatInput"] textarea:focus-visible {
    background: #ffffff !important;
    border: 1px solid #e4e4e7 !important;
    border-radius: 10px !important;
    color: #09090b !important;
    font-size: 14px !important;
    padding: 10px 14px !important;
    min-height: 44px !important;
    box-shadow: none !important;
    outline: none !important;
  }
  [data-testid="stChatInput"] textarea::placeholder { color: #a1a1aa !important; }

  .stButton button {
    background: linear-gradient(180deg, #0d0d10 0%, #0a0a0c 100%) !important;
    border: 1px solid #1f1f24 !important;
    color: #d4d4d8 !important;
    border-radius: 12px !important;
    font-size: 13px !important;
    line-height: 1.45 !important;
    padding: 14px 16px !important;
    width: 100% !important;
    min-height: 76px !important;
    text-align: left !important;
    white-space: normal !important;
    transition: border-color 0.15s, transform 0.15s, background 0.15s !important;
    font-weight: 500 !important;
  }
  .stButton button:hover {
    border-color: #3b82f6 !important;
    background: linear-gradient(180deg, #111319 0%, #0d0e12 100%) !important;
    color: #ffffff !important;
    transform: translateY(-1px) !important;
  }
  .stButton button:active { transform: translateY(0) !important; }
  .pg-suggestions-label {
    font-size: 11px;
    font-weight: 600;
    color: #52525b;
    letter-spacing: 0.6px;
    text-transform: uppercase;
    text-align: center;
    margin: 8px 0 14px;
  }

  .stSpinner > div { border-top-color: #3b82f6 !important; }
</style>
""", unsafe_allow_html=True)

if st.query_params.get("home"):
    st.session_state.messages = []
    st.session_state.thread_id = str(uuid.uuid4())
    st.query_params.clear()
    st.rerun()

st.markdown("""
<a href="?home=1" target="_self" style="text-decoration:none; color:inherit;">
  <div class="pg-header" style="cursor:pointer;">
    <div style="display:flex; align-items:center; gap:9px;">
      <span style="font-size:22px;">💊</span>
      <span class="pg-brand-name">Pharma Chat — orchestra.bio</span>
    </div>
  </div>
</a>
""", unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

if not st.session_state.messages:
    st.markdown("""
    <div style="text-align:center; padding: 48px 0 28px;">
      <span style="font-size:56px;">💊</span>
      <div style="font-size:22px; font-weight:700; color:#ffffff; margin-top:18px; letter-spacing:-0.3px;">Pharma Chat</div>
      <div style="font-size:13px; color:#52525b; margin-top:6px;">Ask about clinical trials, drug interactions, and regulatory guidance</div>
    </div>
    """, unsafe_allow_html=True)

    suggestions = [
        "What PARP inhibitors are approved for ovarian cancer and what Phase III data supports them?",
        "Are there drug interactions between ribociclib and strong CYP3A4 inhibitors?",
        "What are the FDA requirements for submitting an IND application?",
        "What clinical trials are available for KRAS G12C mutations in NSCLC?",
        "What is the difference between an NDA and a BLA?",
        "What is breakthrough therapy designation and when should I apply for it?",
    ]
    st.markdown('<div class="pg-suggestions-label">Try one of these</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    for i, text in enumerate(suggestions):
        if cols[i % 2].button(text, key=f"sug_{i}"):
            st.session_state.pending = text
            st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "💊"):
        st.markdown(msg["content"])

user_input = st.chat_input("Ask about clinical trials, drug interactions, or regulatory guidance...")

if "pending" in st.session_state:
    user_input = st.session_state.pop("pending")

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})

    with st.chat_message("user", avatar="🧑"):
        st.markdown(user_input)

    with st.chat_message("assistant", avatar="💊"):
        placeholder = st.empty()
        response = ""
        try:
            from agent.agent import stream_agent
            for chunk in stream_agent(question=user_input, thread_id=st.session_state.thread_id):
                response += chunk
                placeholder.markdown(response)
        except Exception as e:
            response = f"Error: {e}"
            placeholder.markdown(response)

    st.session_state.messages.append({"role": "assistant", "content": response})
    st.rerun()
