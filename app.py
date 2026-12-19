from __future__ import annotations

import streamlit as st

from modules.image_to_pdf_ui import render_image_to_pdf
from modules.lph_ar import render_lph_ar


st.set_page_config(
    page_title="GACOAN TOOLS CLOSING | GTC",
    page_icon="🍜",
    layout="wide",
    initial_sidebar_state="expanded",
)

MAROON = "#64172F"
MAROON_DARK = "#511225"
TEAL = "#168B88"
TEAL_DARK = "#107774"

st.markdown(
    f"""
    <style>
      :root {{
        color-scheme: light;
        --gtc-maroon: {MAROON};
        --gtc-maroon-dark: {MAROON_DARK};
        --gtc-teal: {TEAL};
        --gtc-teal-dark: {TEAL_DARK};
        --gtc-paper: #FFFFFF;
        --gtc-ink: #303238;
        --gtc-muted: #74777C;
        --gtc-border: #D9DDE1;
      }}
      html, body, .stApp, [data-testid="stAppViewContainer"],
      [data-testid="stMain"], section.main {{
        background: var(--gtc-paper) !important;
        color: var(--gtc-ink) !important;
      }}
      .stAppHeader, [data-testid="stHeader"] {{
        background: #FFFFFF !important;
      }}
      [data-testid="stMainBlockContainer"] {{ background: #FFFFFF !important; }}
      .block-container {{
        max-width: 1240px;
        padding-top: 1.15rem;
        padding-bottom: 1.5rem;
      }}
      [data-testid="stSidebar"] {{
        background: var(--gtc-maroon) !important;
        border-right: 0 !important;
      }}
      [data-testid="stSidebar"] > div:first-child {{ background: var(--gtc-maroon) !important; }}
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
      [data-testid="stSidebar"] label,
      [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{
        color: #F8EEF1 !important;
      }}
      [data-testid="stSidebar"] [data-testid="stRadio"] label {{ color:#F8EEF1 !important; }}
      .gtc-brand-icon {{
        text-align:center;
        font-size:2.65rem;
        line-height:1.1;
        margin:.5rem 0 .35rem;
      }}
      .gtc-brand {{
        color:#FFFFFF;
        text-align:center;
        font-size:1.28rem;
        font-weight:900;
        letter-spacing:.045em;
      }}
      .gtc-subbrand {{
        color:#F0DCE2;
        text-align:center;
        font-size:.74rem;
        letter-spacing:.23em;
        margin-top:.2rem;
      }}
      .gtc-accent-line {{
        height:3px;
        border-radius:99px;
        background:linear-gradient(90deg,#E7B6C4 0%,#28B0A8 100%);
        margin:1.2rem 0 1.35rem 0;
      }}
      [data-testid="stSidebar"] [class*="st-key-nav_image_pdf"] button,
      [data-testid="stSidebar"] [class*="st-key-nav_lph_ar"] button {{
        width:100%;
        min-height:3.05rem;
        border-radius:9px;
        background:var(--gtc-teal) !important;
        border:1px solid var(--gtc-teal) !important;
        color:#FFFFFF !important;
        font-weight:800 !important;
        letter-spacing:.035em;
      }}
      [data-testid="stSidebar"] [class*="st-key-nav_image_pdf"] button:hover,
      [data-testid="stSidebar"] [class*="st-key-nav_lph_ar"] button:hover {{
        background:var(--gtc-teal-dark) !important;
        border-color:#FFFFFF !important;
        color:#FFFFFF !important;
      }}
      .gtc-version {{
        color:#EBD0D9;
        font-size:.72rem;
        letter-spacing:.025em;
        margin-top:1rem;
        text-align:left;
      }}
      .gtc-sidebar-footer {{
        color:#F5E5EA;
        font-size:.72rem;
        font-weight:700;
        letter-spacing:.025em;
        margin-top:13rem;
        padding:.5rem 0 .35rem;
        text-align:left;
      }}
      div.stButton > button[kind="primary"],
      div.stDownloadButton > button[kind="primary"] {{
        background:var(--gtc-teal) !important;
        border-color:var(--gtc-teal) !important;
        color:#FFFFFF !important;
        font-weight:700;
      }}
      div.stButton > button[kind="primary"]:hover,
      div.stDownloadButton > button[kind="primary"]:hover {{
        background:var(--gtc-teal-dark) !important;
        border-color:var(--gtc-teal-dark) !important;
        color:#FFFFFF !important;
      }}
      div[data-testid="stTextInput"] input,
      div[data-testid="stNumberInput"] input,
      div[data-testid="stDateInput"] input,
      div[data-testid="stSelectbox"] div[data-baseweb="select"] > div {{
        background:#FFFFFF;
        border-color:#D5D9DD;
        color:var(--gtc-ink);
      }}
      .gtc-open-pdf {{
        display:inline-flex;
        align-items:center;
        justify-content:center;
        width:100%;
        box-sizing:border-box;
        height:2.65rem;
        min-height:2.65rem;
        padding:0 .85rem;
        line-height:1.1;
        border-radius:8px;
        background:var(--gtc-teal);
        color:#FFFFFF !important;
        font-weight:700;
        text-decoration:none !important;
        border:1px solid var(--gtc-teal);
      }}
      [class*="st-key-image_pdf_download_result"] button {{
        display:flex !important;
        align-items:center !important;
        justify-content:center !important;
        width:100% !important;
        height:2.65rem !important;
        min-height:2.65rem !important;
        padding:0 .85rem !important;
        line-height:1.1 !important;
        box-sizing:border-box !important;
      }}
      .gtc-open-pdf:hover {{ background:var(--gtc-teal-dark); border-color:var(--gtc-teal-dark); }}
      .gtc-lph-title {{
        text-align:center;
        font-weight:850;
        font-size:1.02rem;
        color:#303238;
        padding:.52rem .55rem;
        margin:.4rem 0 .35rem;
        border:1px solid var(--gtc-border);
        background:#F5F6F7;
        line-height:1.25;
      }}
      [data-testid="stDataEditor"] {{
        border:1px solid var(--gtc-border);
        border-radius:7px;
        overflow:hidden;
      }}
      [data-testid="stDataEditor"] [role="columnheader"] {{
        background:#F0F2F4 !important;
        color:#34373C !important;
        font-weight:800 !important;
      }}
      .gtc-module-heading {{ font-weight:850; color:var(--gtc-maroon); }}
      @media (max-width:700px) {{
        .block-container {{ padding-left:.7rem; padding-right:.7rem; }}
        .gtc-sidebar-footer {{ margin-top:8rem; }}
      }}
    </style>
    """,
    unsafe_allow_html=True,
)

if "gtc_selected_module" not in st.session_state:
    st.session_state["gtc_selected_module"] = "IMAGE TO PDF"

with st.sidebar:
    st.markdown('<div class="gtc-brand-icon">🍜</div>', unsafe_allow_html=True)
    st.markdown('<div class="gtc-brand">GACOAN TOOLS CLOSING</div>', unsafe_allow_html=True)
    st.markdown('<div class="gtc-subbrand">OPERATIONAL TOOLS & AUTOMATION</div>', unsafe_allow_html=True)
    st.markdown('<div class="gtc-accent-line"></div>', unsafe_allow_html=True)
    st.markdown("**PILIH MODUL**")
    if st.button("IMAGE TO PDF", key="nav_image_pdf", use_container_width=True, type="primary"):
        st.session_state["gtc_selected_module"] = "IMAGE TO PDF"
    if st.button("LPH AR", key="nav_lph_ar", use_container_width=True, type="primary"):
        st.session_state["gtc_selected_module"] = "LPH AR"
    st.markdown('<div class="gtc-version">GTC · Versi 1.5 · OCR Presisi & Tabel Ringkas</div>', unsafe_allow_html=True)
    st.markdown('<div class="gtc-sidebar-footer">Developed By Fatimah</div>', unsafe_allow_html=True)

selected_module = st.session_state["gtc_selected_module"]
if selected_module == "IMAGE TO PDF":
    render_image_to_pdf()
else:
    render_lph_ar()
