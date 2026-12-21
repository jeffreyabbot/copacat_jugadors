# app.py
from pathlib import Path
import re
import unicodedata
import numpy as np
import pandas as pd
import streamlit as st
import base64
import math
import json
import altair as alt
from src.data_loader import CACHE_DIR, rebuild_cache, update_league_benchmarks_from_copacat
alt.themes.register("argentona_theme", lambda: {"config": {"font": "Roboto, sans-serif"}})
alt.themes.enable("argentona_theme")
from src.data_loader import CACHE_DIR, rebuild_cache
from src.utils import (
    compute_pbp_advanced_stats,
    get_assist_combos,
    get_defensive_actions,
    get_individual_four_factors,
    aggregate_lineup_data,
    get_5man_lineup_summary,
    is_player_in_lineup,
)

#python -m streamlit run app.py


st.set_page_config(
    page_title="CB Argentona 26-27",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)
# -------------------------------------------------------------
# CONTROL D'ACCÉS (LOGIN SCREEN)
# -------------------------------------------------------------
def check_password():
    """Returns True if the user is authenticated, otherwise stops execution."""
    if st.session_state.get("authenticated", False):
        return True

    st.title("Dashboard CB Argentona - Accés Staff")
    correct_password = st.secrets.get("auth", {}).get("password", None)

    if not correct_password:
        st.error("La contrasenya no està configurada als Secrets de Streamlit.")
        st.stop()

    col_l1, col_l2, _ = st.columns([1.2, 1, 1])
    with col_l1:
        with st.form("login_form"):
            entered_password = st.text_input("Introdueix la contrasenya de l'Staff:", type="password")
            submit = st.form_submit_button("Entrar", use_container_width=True)
            if submit:
                if entered_password == correct_password:
                    st.session_state["authenticated"] = True
                    st.rerun()
                else:
                    st.error("Contrasenya incorrecta.")
    return False

if not check_password():
    st.stop()  # Hides all sidebar, data loading, and dashboards until authenticated
st.markdown(
    """
<link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap" rel="stylesheet">
<style>
    /* 1. TIPOGRAFIA BASE ÚNICA (Regles 1, 3, 4, 12) */
    html, body, .stApp, [data-testid="stMarkdownContainer"] p, [data-testid="stCaptionContainer"] p {
        font-family: 'Roboto', -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif !important;
        font-size: 15px !important;
        font-weight: 400 !important;
        color: #1f2937;
    }

    /* 2. TÍTOLS RECTES, PES 500, ESCALA CONTINGUDA I EQUILIBRATS (Regles 1-4, 7-10) */
    h1, h2, h3, h4, h5,
    .stHeading h1, .stHeading h2, .stHeading h3,
    [data-testid="stHeadingWithActionElements"] h1,
    [data-testid="stHeadingWithActionElements"] h2,
    [data-testid="stHeadingWithActionElements"] h3,
    [data-testid="stMarkdownContainer"] h1, [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3, [data-testid="stMarkdownContainer"] h4,
    [data-testid="stMarkdownContainer"] h5,
    [data-testid="stSidebar"] h1 {
        font-family: 'Roboto', -apple-system, BlinkMacSystemFont, sans-serif !important;
        font-style: normal !important;
        font-weight: 400 !important;
        text-wrap: balance !important;
        color: #1e293b !important;
    }
    h1, .stHeading h1, [data-testid="stHeadingWithActionElements"] h1, [data-testid="stMarkdownContainer"] h1 {
        font-size: 1.55rem !important;
        font-weight: 500 !important;
        letter-spacing: -0.02em !important;
        line-height: 1.15 !important;
        margin-bottom: 0.9rem !important;
    }
    [data-testid="stSidebar"] h1 {
        font-size: 1.15rem !important;
        font-weight: 500 !important;
        text-align: center !important;
        margin-top: 0.2rem !important;
        margin-bottom: 0.75rem !important;
    }
    [data-testid="stHeading"] h2, [data-testid="stMarkdownContainer"] h2 {
        font-size: 1.25rem !important;      /* ~19px */
        letter-spacing: -0.02em !important;
        line-height: 1.2 !important;
        margin-top: 2.2rem !important;
        margin-bottom: 0.75rem !important;
    }
    [data-testid="stHeading"] h3, [data-testid="stMarkdownContainer"] h3 {
        font-size: 1.08rem !important;      /* ~16px */
        letter-spacing: -0.015em !important;
        line-height: 1.25 !important;
        margin-top: 1.6rem !important;
    }
    [data-testid="stMarkdownContainer"] h4, [data-testid="stMarkdownContainer"] h5 {
        font-size: 0.95rem !important;      /* ~14.2px */
        letter-spacing: -0.01em !important;
        line-height: 1.3 !important;
        margin-top: 1rem !important;
    }

    /* Separadors subtils amb més aire (Regla 9) */
    [data-testid="stMarkdownContainer"] hr {
        margin: 1.8rem 0 !important;
        border-color: #f1f3f5 !important;
    }

    /* 3. BOTONS I SELECTORS: 1px MÉS PETITS (Regla 6) */
    button, button p, [data-testid="stSegmentedControl"] button p, [data-baseweb="select"] div {
        font-size: 13.5px !important;
        font-weight: 400 !important;
    }

    /* 4. TARGETES KPI NETES I SENSE BADGES (Regles 2, 3, 5, 7, 11) */
    .stMetric {
        background-color: #fafafa;
        border: 1px solid #e5e7eb;
        border-radius: 8px;
        padding: 14px 16px;
        min-height: 108px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p {
        font-size: 13px !important;
        font-weight: 400 !important;
        color: #6b7280 !important;
    }
    [data-testid="stMetricValue"], [data-testid="stMetricValue"] > div {
        font-size: 1.35rem !important;
        font-weight: 500 !important;
        letter-spacing: -0.025em !important;
        font-variant-numeric: tabular-nums;
        color: #111827 !important;
        white-space: nowrap !important;
    }
    [data-testid="stMetricDelta"], [data-testid="stMetricDelta"] > div {
        font-size: 13px !important;
        font-weight: 500 !important;
        background-color: transparent !important;
        padding: 0 !important;
        border-radius: 0 !important;
    }

    /* Deltes Vermell (Bo) i Blau (Dolent) */
    div[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Up"]) { color: #d00000 !important; }
    div[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Up"]) svg { fill: #d00000 !important; }
    div[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) { color: #0077b6 !important; }
    div[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) svg { fill: #0077b6 !important; }

    /* Inversió només al DER de la fila de 5 targetes (On/Off) */
    div[data-testid="stHorizontalBlock"]:has(.stMetric):has(> div:nth-child(5)) > div:nth-child(4) div[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) { color: #d00000 !important; }
    div[data-testid="stHorizontalBlock"]:has(.stMetric):has(> div:nth-child(5)) > div:nth-child(4) div[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) svg { fill: #d00000 !important; }
    div[data-testid="stHorizontalBlock"]:has(.stMetric):has(> div:nth-child(5)) > div:nth-child(4) div[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Up"]) { color: #0077b6 !important; }
    div[data-testid="stHorizontalBlock"]:has(.stMetric):has(> div:nth-child(5)) > div:nth-child(4) div[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Up"]) svg { fill: #0077b6 !important; }

    /* ORDINADOR */
    @media (min-width: 769px) {
        [data-testid="stMainBlockContainer"], .block-container, section[data-testid="stMain"] > div {
            max-width: 1300px !important;
            margin: 0 auto !important;
            padding: 4.2rem 1.75rem 2rem 1.75rem !important;
        }
        [data-testid="stSidebar"][aria-expanded="true"] {
            min-width: 340px !important;
            max-width: 340px !important;
        }
    }

    /* MÒBIL */
    @media (max-width: 768px) {
        html, body, .stApp, [data-testid="stMarkdownContainer"] p { overflow-x: hidden !important; font-size: 14px !important; }
        [data-testid="stMainBlockContainer"], .block-container, section[data-testid="stMain"] > div {
            max-width: 100vw !important; width: 100% !important;
            padding: 4.4rem 0.75rem 2rem 0.75rem !important; margin: 0 !important;
        }
        [data-testid="stSidebar"] { min-width: 0 !important; }
        div[data-testid="stHorizontalBlock"]:has(.stMetric) {
            display: grid !important; grid-template-columns: 1fr 1fr !important; gap: 8px !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.stMetric) > div { width: 100% !important; min-width: 0 !important; }
        .stMetric { padding: 10px !important; min-height: 86px !important; }
        div[data-testid="stMetricValue"] { font-size: 1.15rem !important; }
        div[data-testid="stMetricLabel"] p, div[data-testid="stMetricDelta"] { font-size: 12px !important; }
        [data-testid="stHeading"] h1 { font-size: 1.3rem !important; }
        [data-testid="stHeading"] h2 { font-size: 1.08rem !important; margin-top: 1.5rem !important; }
        [data-testid="stHeading"] h3 { font-size: 0.98rem !important; }
        div[data-testid="stSegmentedControl"] { overflow-x: auto !important; white-space: nowrap !important; }
    }

    [data-testid="stSidebar"] div[data-baseweb="select"] div {
        white-space: normal !important;
        line-height: 1.3 !important;
    }
</style>
""",
    unsafe_allow_html=True,
)

@st.cache_data
def get_cached_data():
    required_files = [
        CACHE_DIR / "games_index.parquet",
        CACHE_DIR / "all_boxscores.parquet",
        CACHE_DIR / "all_lineups.parquet",
        CACHE_DIR / "all_advanced.parquet",
        CACHE_DIR / "all_pbp.parquet",
    ]
    if not all(f.exists() for f in required_files):
        return rebuild_cache()

    try:
        games = pd.read_parquet(CACHE_DIR / "games_index.parquet")

        # Si hi ha carpetes de partits a data/raw/ que no coincideixen amb la cache, reconstrueix automàticament
        raw_dir = CACHE_DIR.parent / "raw"
        raw_folders = {
            f.parent.name
            for f in raw_dir.rglob("*")
            if f.is_file() and f.suffix.lower() == ".csv"
        }
        cached_ids = set(games["game_id"].astype(str)) if not games.empty and "game_id" in games.columns else set()
        if raw_folders and raw_folders != cached_ids:
            return rebuild_cache()

        box = pd.read_parquet(CACHE_DIR / "all_boxscores.parquet")
        lineups = pd.read_parquet(CACHE_DIR / "all_lineups.parquet")
        adv = pd.read_parquet(CACHE_DIR / "all_advanced.parquet")
        pbp = pd.read_parquet(CACHE_DIR / "all_pbp.parquet")
        return games, box, lineups, adv, pbp
    except Exception:
        return rebuild_cache()

# Desempaquetem exactament els 5 DataFrames:
games_df, box_df, lineups_df, adv_df, pbp_df = get_cached_data()

# NOVES VARIABLES PER ALS TOTALS OFICIALS:
box_totals_df = pd.DataFrame()
box_opp_df = pd.DataFrame()

if not box_df.empty and "Player" in box_df.columns:
    p_up = box_df["Player"].astype(str).str.upper().str.strip()
    
    # 1. Guardem a part les files de TOTALS i OPPONENT oficials abans de netejar-les!
    box_totals_df = box_df[p_up.isin(["TOTALS", "TOTAL", "TEAM TOTAL", "EQUIP"])].copy()
    box_opp_df = box_df[p_up.isin(["OPPONENT", "RIVAL"])].copy()

    # 2. Filtre de seguretat per deixar només els jugadors a box_df i que no trenqui taules
    box_df = box_df[~p_up.isin(["TOTALS", "TOTAL", "OPPONENT", "RIVAL", "TEAM TOTAL", "EQUIP"])].copy()

# --- BARRA LATERAL ---
# 1. Mostrar el logo si existeix a la carpeta assets o a l'arrel
logo_candidates = [
    Path("assets/logo.png"),
    Path("assets/logo.jpg"),
    Path("assets/logo.jpeg"),
    Path("logo.png"),
    Path("logo.jpg"),
]

for candidate in logo_candidates:
    if candidate.exists():
        with open(candidate, "rb") as f:
            logo_b64 = base64.b64encode(f.read()).decode()
        st.sidebar.markdown(
            f"""
            <div style="display: flex; justify-content: center; width: 100%; margin-bottom: 10px;">
                <img src="data:image/png;base64,{logo_b64}" style="width: 180px; border-radius: 14px;">
            </div>
            """,
            unsafe_allow_html=True,
        )
        break
st.sidebar.markdown(
    """
    <div style="text-align: center; margin-bottom: 14px;">
        <div style="font-size: 17px; font-weight: 500; color: #1e293b; letter-spacing: -0.015em;">CB Argentona</div>
        <div style="font-size: 13px; font-weight: 400; color: #64748b;">Temporada 2026–2027</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if st.sidebar.button("Sincronitzar Dades", use_container_width=True):
    st.cache_data.clear()
    rebuild_cache()
    st.sidebar.success("Dades actualitzades!")
    st.rerun()

if games_df.empty:
    st.warning("No s'han trobat partits a `data/raw/`.")
    st.stop()

# 1. Filtre de competició (Copa Catalunya per defecte si existeix)
all_comps = ["Totes les competicions"] + sorted(
    games_df["competition"].dropna().unique().tolist()
)
default_idx = 0
for i, comp in enumerate(all_comps):
    c_clean = str(comp).lower().replace("_", " ")
    if "copa" in c_clean or "catalunya" in c_clean:
        default_idx = i
        break
selected_comp = st.sidebar.selectbox("Competició", all_comps, index=default_idx)

filtered_games = games_df.copy()
if selected_comp != "Totes les competicions":
    filtered_games = filtered_games[
        filtered_games["competition"] == selected_comp
    ]

# 2. Filtre Casa / Fora (des de metadata.json)
if "pista" in filtered_games.columns:
    selected_pista = st.sidebar.segmented_control("Pista", ["Tots", "Casa", "Fora"], default="Tots")
    if selected_pista != "Tots":
        filtered_games = filtered_games[filtered_games["pista"] == selected_pista]
else:
    selected_pista = "Tots"
# 2b. Filtre Victòria / Derrota (des dels marcadors de games_df)
if "score_team" in filtered_games.columns and "score_opp" in filtered_games.columns:
    selected_resultat = st.sidebar.segmented_control(
        "Resultat", ["Tots", "Victòria", "Derrota"], default="Tots"
    )
    if not selected_resultat:
        selected_resultat = "Tots"
    if selected_resultat != "Tots":
        st_num = pd.to_numeric(filtered_games["score_team"], errors="coerce")
        so_num = pd.to_numeric(filtered_games["score_opp"], errors="coerce")
        if selected_resultat == "Victòria":
            filtered_games = filtered_games[st_num > so_num]
        elif selected_resultat == "Derrota":
            filtered_games = filtered_games[st_num < so_num]
else:
    selected_resultat = "Tots"   

# 3. Filtre per Mes
if "month" in filtered_games.columns:
    avail_months = [m for m in filtered_games["month"].dropna().unique().tolist() if m != "Altres"]
    if avail_months:
        selected_month = st.sidebar.selectbox("Mes", ["Tots els mesos"] + sorted(avail_months), index=0)
        if selected_month != "Tots els mesos":
            filtered_games = filtered_games[filtered_games["month"] == selected_month]
    else:
        selected_month = "Tots els mesos"
else:
    selected_month = "Tots els mesos"

# 4. Selector manual de partits específics per comparar
st.sidebar.markdown("<br>", unsafe_allow_html=True)
custom_compare = st.sidebar.checkbox("Triar partits concrets", value=False, help="Marca per triar manualment quins partits vols comparar")

if custom_compare and not filtered_games.empty:
    game_dict_all = dict(zip(filtered_games["game_id"], filtered_games["name"]))
    selected_ids = st.sidebar.multiselect(
        "Partits a incloure:",
        options=list(game_dict_all.keys()),
        format_func=lambda x: game_dict_all.get(x, x),
        default=list(game_dict_all.keys())
    )
    filtered_games = filtered_games[filtered_games["game_id"].isin(selected_ids)]

st.sidebar.caption(f"**{len(filtered_games)} partits seleccionats**")
if filtered_games.empty:
    st.info("No hi ha cap partit que compleixi els filtres seleccionats.")
    st.stop()
st.sidebar.markdown("---")

view_mode = st.sidebar.radio(
    "Mode de visualització",
    ["Partit Individual", "Totals Acumulats"],
    horizontal=True,
)

# -------------------------------------------------------------
# FUNCIONS AUXILIARS D'ESTIL I OUTLIERS (AMB ALINEACIÓ A LA DRETA)
# -------------------------------------------------------------
STYLE_RED = "color: #d00000; font-weight: 700; text-align: right;"  # Bo / Destacat
STYLE_BLUE = "color: #0077b6; font-weight: 700; text-align: right;"  # Desfavorable
STYLE_NEUTRAL = "color: #212529; font-weight: 400; text-align: right;"
# Diccionari de traducció de mètriques avançades
METRIC_NAMES_CAT = {
    "Game Score": "Marcador del Partit",
    "1. Effective FG% (eFG%)": "1. % Tir de Camp Efectiu (eFG%)",
    "2. Turnover Rate (TO%)": "2. Ràtio de Pèrdues (TO%)",
    "3. Offensive Rebound% (OREB%)": "3. % Rebot Ofensiu (OREB%)",
    "4. Free Throw Rate (FT Rate)": "4. Freqüència de Tirs Lliures (FT Rate)",
    "Overall Points Per Shot (PPS)": "Punts per Tir Total (PPS)",
    "Paint Touch PPS": "PPS amb Toc a Pintura",
    "Non-Paint Touch PPS": "PPS sense Toc a Pintura",
    "Fastbreak PPS": "PPS en Transició (Contraatac)",
    "Half-Court PPS": "PPS en Atac Estàtic (5c5)",
    "Total Paint Touches": "Tocs a Pintura Totals",
    "Total Fastbreaks": "Transicions Totals",
    "2nd Chance Points": "Punts de 2a Oportunitat",
    "Defensive Kills (3 Stops)": "Kills Defensius (3 Aturades Seguides)",
    "Stocks (Steals + Blocks)": "Stocks (Recuperacions + Taps)",
    "Team Fouls": "Faltes d'Equip",
    "Points Off Live TO (PTS OFF TO)": "Punts de Pèrdua Viva (PTS OFF TO)",
    "Points Off Live TO": "Punts de Pèrdua Viva (PTS OFF TO)",
    "PTS OFF TO": "Punts de Pèrdua Viva (PTS OFF TO)",
    "Live Turnovers (LTO)": "Pèrdues Vives (LTO)",
    "Live Turnovers": "Pèrdues Vives (LTO)",
    "Dead Turnovers (DTO)": "Pèrdues Mortes (DTO)",
    "Dead Turnovers": "Pèrdues Mortes (DTO)",
}


# -------------------------------------------------------------
# FUNCIONS AUXILIARS D'ESTIL I OUTLIERS
# -------------------------------------------------------------


def parse_min_to_float(min_val):
    """Converteix '24:30', '00:24:30', '24.5' o '24' a minuts decimals purs."""
    try:
        if pd.isna(min_val):
            return 0.0
        val_str = str(min_val).strip().replace("'", ":").replace('"', '')
        if ":" in val_str:
            parts = val_str.split(":")
            if len(parts) == 2:
                return float(parts[0]) + float(parts[1]) / 60.0
            elif len(parts) == 3:
                return float(parts[0]) * 60.0 + float(parts[1]) + float(parts[2]) / 60.0
        return float(val_str)
    except Exception:
        return 0.0

def parse_fraction(s):
    """Extreu encerts i intents d'un string tipus '2/3' o '2.5/5.0' de forma segura."""
    try:
        cleaned = str(s).replace("\u00a0", "").strip()
        parts = cleaned.split("/")
        if len(parts) == 2:
            return float(parts[0]), float(parts[1])
        return 0.0, 0.0
    except Exception:
        return 0.0, 0.0
def render_boxscore(df, mode="Tradicional", is_per_game=False, is_totals_view=False):
    """Renderitza el Boxscore amb ordenació numèrica real per a columnes de fraccions (A/I)."""
    if df is None or df.empty:
        st.info("No hi ha dades per mostrar.")
        return

    df_work = df.copy()

    # Detectar automàticament quines columnes tenen fraccions (ex: "24/44" o "1.5/3.0")
    frac_cols = []
    for col in df_work.columns:
        if col in ["#", "Jugador", "Passador", "Anotador", "Mètrica", "MIN"]:
            continue
        sample_vals = df_work[col].astype(str).tolist()
        if any(
            "/" in v and re.match(r"^\s*\d+(\.\d+)?\s*/\s*\d+(\.\d+)?\s*$", v.replace("\u00a0", ""))
            for v in sample_vals
        ):
            frac_cols.append(col)

    # Si hi ha columnes de fraccions, mostrem un selector net d'ordenació numèrica
    if frac_cols:
        uid = f"{re.sub(r'[^a-zA-Z0-9]', '', str(mode))}_{len(df_work.columns)}_{'pj' if 'PJ' in df_work.columns else 'sg'}"
        col_s1, col_s2, _ = st.columns([1.4, 1.2, 2.2])
        with col_s1:
            sort_col = st.selectbox(
                "Ordenar columna per",
                options=["Ordre per defecte"] + frac_cols,
                index=0,
                key=f"sort_col_{uid}",
            )
        with col_s2:
            sort_crit = st.selectbox(
                "Criteri numèric",
                options=["Volum (Intents)", "Encerts", "% Encert"],
                index=0,
                disabled=(sort_col == "Ordre per defecte"),
                key=f"sort_crit_{uid}",
            )

        if sort_col != "Ordre per defecte":
            parsed = [parse_fraction(v) for v in df_work[sort_col]]
            if sort_crit == "Volum (Intents)":
                keys = [(a, m) for m, a in parsed]
            elif sort_crit == "Encerts":
                # Més encerts primer; en empat, qui ha necessitat menys tirs (-a)
                keys = [(m, -a) for m, a in parsed]
            else:
                # Millor % primer (0/0 al final); en empat, qui ha tirat més (a)
                keys = [((m / a * 100.0) if a > 0 else -1.0, a) for m, a in parsed]

            df_work["_sk1"] = [k[0] for k in keys]
            df_work["_sk2"] = [k[1] for k in keys]
            df_work = (
                df_work.sort_values(by=["_sk1", "_sk2"], ascending=[False, False])
                .drop(columns=["_sk1", "_sk2"])
                .reset_index(drop=True)
            )

    calc_height = int((len(df_work) + 1) * 35.5) + 3

    col_cfg = {}
    for c in df_work.columns:
        if "(A/I)" in c or "2a Op" in c or "Transició" in c or "2a Oportunitat" in c or c in frac_cols:
            try:
                col_cfg[c] = st.column_config.Column(alignment="right")
            except Exception:
                pass

    st.dataframe(
        style_boxscore(df_work, mode, is_per_game, is_totals_view),
        height=calc_height,
        use_container_width=True,
        hide_index=True,
        column_config=col_cfg if col_cfg else None,
    )

def render_four_factors_table(df_ff, wins_flags):
    """Destaca subtilment només el text de Diferencial Net (vermell/blau) sense fons."""
    def _apply_ff_style(df):
        css = pd.DataFrame("", index=df.index, columns=df.columns)
        for col in df.columns:
            css[col] = "text-align: left;" if col == "Factor" else "text-align: right;"

        for idx, won in enumerate(wins_flags):
            color = "#d00000" if won else "#0077b6"
            if "Diferencial Net" in df.columns:
                css.loc[idx, "Diferencial Net"] = f"color: {color}; font-weight: 500; text-align: right;"
        return css

    st.dataframe(
        df_ff.style.apply(_apply_ff_style, axis=None),
        height=int((len(df_ff) + 1) * 35) + 3,
        use_container_width=True,
        hide_index=True,
    )

def load_league_benchmarks():
    """Carrega LgEffic i LgOR% des de data/league_benchmarks.json o el calcula de CopaCat en local."""
    bench_file = CACHE_DIR.parent / "league_benchmarks.json"
    if bench_file.exists():
        try:
            with open(bench_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("games_count", 0) > 0:
                    return data
        except Exception:
            pass
    return update_league_benchmarks_from_copacat()


def _extract_game_raw_counts(gid, b_df, opp_b_df, a_df, l_df):
    """Extreu recomptes bruts d'Argentona i del Rival per a un game_id."""
    gb = b_df[b_df["game_id"].astype(str) == str(gid)].drop_duplicates(subset=["Player"])
    opp_r = opp_b_df[opp_b_df["game_id"].astype(str) == str(gid)]
    ga = a_df[a_df["game_id"].astype(str) == str(gid)]
    gl = l_df[l_df["game_id"].astype(str) == str(gid)]

    def _s(df, col):
        return float(pd.to_numeric(df.get(col, 0), errors="coerce").fillna(0).sum()) if not df.empty else 0.0

    # Argentona
    t_2pm = _s(gb, "RIM(M)") + _s(gb, "PAINT(M)") + _s(gb, "MR(M)")
    t_2pa = _s(gb, "RIM(A)") + _s(gb, "PAINT(A)") + _s(gb, "MR(A)")
    if t_2pa == 0:
        t_2pm, t_2pa = _s(gb, "2PM"), _s(gb, "2PA")
    t_3pm = _s(gb, "C3(M)") + _s(gb, "ATB3(M)")
    t_3pa = _s(gb, "C3(A)") + _s(gb, "ATB3(A)")
    if t_3pa == 0:
        t_3pm, t_3pa = _s(gb, "3PM"), _s(gb, "3PA")

    t_ftm, t_fta = _s(gb, "FTM"), _s(gb, "FTA")
    t_oreb, t_dreb, t_tov = _s(gb, "Off Reb"), _s(gb, "Def Reb"), _s(gb, "Turnovers")

    # Rival
    o_2pm_raw, o_2pa_raw = _s(opp_r, "2PM"), _s(opp_r, "2PA")
    o_3pm_raw, o_3pa_raw = _s(opp_r, "3PM"), _s(opp_r, "3PA")
    o_2pm = o_2pm_raw if o_2pa_raw > 0 else (_s(opp_r, "RIM(M)") + _s(opp_r, "PAINT(M)") + _s(opp_r, "MR(M)"))
    o_2pa = o_2pa_raw if o_2pa_raw > 0 else (_s(opp_r, "RIM(A)") + _s(opp_r, "PAINT(A)") + _s(opp_r, "MR(A)"))
    o_3pm = o_3pm_raw if o_3pa_raw > 0 else (_s(opp_r, "C3(M)") + _s(opp_r, "ATB3(M)"))
    o_3pa = o_3pa_raw if o_3pa_raw > 0 else (_s(opp_r, "C3(A)") + _s(opp_r, "ATB3(A)"))

    o_ftm, o_fta = _s(opp_r, "FTM"), _s(opp_r, "FTA")
    o_oreb, o_dreb, o_tov = _s(opp_r, "Off Reb"), _s(opp_r, "Def Reb"), _s(opp_r, "Turnovers")

    # Punts oficials
    sc_r = ga[ga["Metric"].astype(str).str.contains("Game Score|Score|Marcador", case=False, na=False)] if not ga.empty else pd.DataFrame()
    if not sc_r.empty:
        t_pts = float(sc_r["Team_Value"].values[0])
        o_pts = float(sc_r["Opp_Value"].values[0])
    else:
        t_pts = t_2pm * 2 + t_3pm * 3 + t_ftm
        o_pts = o_2pm * 2 + o_3pm * 3 + o_ftm if o_2pa > 0 else _s(gl, "PTS_Agn")

    return {
        "t": {"2pm": t_2pm, "2pa": t_2pa, "3pm": t_3pm, "3pa": t_3pa, "ftm": t_ftm, "fta": t_fta, "oreb": t_oreb, "dreb": t_dreb, "tov": t_tov, "pts": t_pts},
        "o": {"2pm": o_2pm, "2pa": o_2pa, "3pm": o_3pm, "3pa": o_3pa, "ftm": o_ftm, "fta": o_fta, "oreb": o_oreb, "dreb": o_dreb, "tov": o_tov, "pts": o_pts},
    }


def _calc_oliver_factor_points(team_d, opp_d, lg_effic, lg_or_pct):
    """Fórmules exactes de Dean Oliver per als 4 Factors en Punts."""
    fgx_2p = max(0.0, team_d["2pa"] - team_d["2pm"])
    pts_2p = (2.0 * team_d["2pm"]) - (team_d["2pm"] * lg_effic) - ((1.0 - lg_or_pct) * fgx_2p * lg_effic)

    fgx_3p = max(0.0, team_d["3pa"] - team_d["3pm"])
    pts_3p = (3.0 * team_d["3pm"]) - (team_d["3pm"] * lg_effic) - ((1.0 - lg_or_pct) * fgx_3p * lg_effic)

    pts_tov = -lg_effic * team_d["tov"]
    pts_oreb = ((1.0 - lg_or_pct) * team_d["oreb"] - lg_or_pct * opp_d["dreb"]) * lg_effic
    pts_ft = team_d["ftm"] - (0.4 * team_d["fta"] * lg_effic) + (0.06 * max(0.0, team_d["fta"] - team_d["ftm"]) * lg_effic)

    tot = pts_2p + pts_3p + pts_tov + pts_oreb + pts_ft
    return {
        "2p": pts_2p, "3p": pts_3p, "tov": pts_tov, "oreb": pts_oreb, "ft": pts_ft, "tot": tot, "pts": team_d["pts"]
    }


def render_four_factors_points_tab(game_ids, g_meta_df, b_df, opp_b_df, a_df, l_df, is_season=False, key_prefix="single"):
    """Renderitza la pestanya completa de 4 Factors en Punts (Dean Oliver)."""
    bench = load_league_benchmarks()
    def_eff = float(bench.get("lg_effic", 0.95))
    def_orp = float(bench.get("lg_or_pct", 0.30)) * 100.0
    n_lg_games = int(bench.get("games_count", 0))

    with st.expander(
        f"Referència de Lliga aplicada: LgEffic = {def_eff:.3f} pts/poss · LgOR% = {def_orp:.1f}% ({n_lg_games} partits CopaCat)",
        expanded=False,
    ):
        col_b1, col_b2, col_b3 = st.columns([1, 1, 1.2], vertical_alignment="bottom")
        with col_b1:
            lg_effic = st.number_input("Eficiència Lliga (LgEffic)", min_value=0.50, max_value=1.60, value=def_eff, step=0.01, format="%.3f", key=f"{key_prefix}_4fp_eff")
        with col_b2:
            lg_or_input = st.number_input("% Rebot Ofensiu Lliga (LgOR%)", min_value=5.0, max_value=60.0, value=def_orp, step=0.5, format="%.1f", key=f"{key_prefix}_4fp_orb")
        with col_b3:
            if st.button("Actualitzar des de CopaCat", key=f"{key_prefix}_4fp_sync", use_container_width=True):
                new_b = update_league_benchmarks_from_copacat()
                st.session_state[f"{key_prefix}_4fp_eff"] = float(new_b.get("lg_effic", 0.90))
                st.session_state[f"{key_prefix}_4fp_orb"] = float(new_b.get("lg_or_pct", 0.30)) * 100.0
                st.rerun()
        if n_lg_games == 0 and bench.get("status"):
            st.caption(f"Avís diagnòstic: {bench.get('status')}")
        lg_or_pct = lg_or_input / 100.0

    # Si estem fora de l'expander, fem servir els valors d'estat o per defecte
    lg_effic = float(st.session_state.get(f"{key_prefix}_4fp_eff", def_eff))
    lg_or_pct = float(st.session_state.get(f"{key_prefix}_4fp_orb", def_orp)) / 100.0

    per_game_rows = []
    for gid in game_ids:
        raw = _extract_game_raw_counts(gid, b_df, opp_b_df, a_df, l_df)
        f_t = _calc_oliver_factor_points(raw["t"], raw["o"], lg_effic, lg_or_pct)
        f_o = _calc_oliver_factor_points(raw["o"], raw["t"], lg_effic, lg_or_pct)
        f_net = {k: f_t[k] - f_o[k] for k in f_t}

        gm_row = g_meta_df[g_meta_df["game_id"].astype(str) == str(gid)]
        if not gm_row.empty:
            gm = gm_row.iloc[0]
            rnd = str(gm.get("round", "")).replace("Jornada ", "J").strip()
            opp_name = str(gm.get("opponent", "Rival")).strip()
        else:
            rnd, opp_name = "", "Rival"

        diff_pts = int(round(f_net["pts"]))
        lbl_partit = f"{rnd} ({diff_pts:+d})" if rnd else f"{opp_name} ({diff_pts:+d})"
        per_game_rows.append({"gid": gid, "label": lbl_partit, "opp": opp_name, "t": f_t, "o": f_o, "net": f_net})

    if not per_game_rows:
        st.info("No hi ha dades disponibles per calcular els 4 Factors en punts.")
        return

    # Controls en mode temporada (Mitjana per partit vs Acumulat)
    is_pg_4fp = True
    if is_season:
        calc_4fp = st.segmented_control(
            "Visualització",
            options=["Mitjana per Partit", "Totals Acumulats"],
            default="Mitjana per Partit",
            key=f"{key_prefix}_4fp_mode",
        )
        is_pg_4fp = (calc_4fp != "Totals Acumulats")

    n_g = float(len(per_game_rows))
    div = n_g if (is_season and is_pg_4fp) else 1.0

    keys_f = ["pts", "2p", "3p", "tov", "oreb", "ft", "tot"]
    sum_t = {k: sum(r["t"][k] for r in per_game_rows) / div for k in keys_f}
    sum_o = {k: sum(r["o"][k] for r in per_game_rows) / div for k in keys_f}
    sum_net = {k: sum_t[k] - sum_o[k] for k in keys_f}

    if is_season:
        first_col_name = f"{len(per_game_rows)}P ({int(round(sum_net['pts'])):+d})" if not is_pg_4fp else f"Mitjana ({sum_net['pts']:+.1f})"
        opp_col_label = "Rivals"
    else:
        first_col_name = per_game_rows[0]["label"]
        opp_col_label = per_game_rows[0]["opp"]

    def _fmt_num(v, is_res=False, is_net=False):
        if is_res:
            if is_season and is_pg_4fp:
                return f"{v:+.1f}" if is_net else f"{v:.1f}"
            return f"{int(round(v)):+d}" if is_net else f"{int(round(v))}"
        return f"{v:+.1f}"

    df_disp = pd.DataFrame([
        {
            first_col_name: "", "Equip": "CB Argentona",
            "Resultat": _fmt_num(sum_t["pts"], is_res=True),
            "Tirs 2P": _fmt_num(sum_t["2p"]), "Tirs 3P": _fmt_num(sum_t["3p"]),
            "Pèrdues": _fmt_num(sum_t["tov"]), "Rebot Of": _fmt_num(sum_t["oreb"]),
            "Tirs Ll": _fmt_num(sum_t["ft"]), "Total": _fmt_num(sum_t["tot"]),
        },
        {
            first_col_name: "", "Equip": opp_col_label,
            "Resultat": _fmt_num(sum_o["pts"], is_res=True),
            "Tirs 2P": _fmt_num(sum_o["2p"]), "Tirs 3P": _fmt_num(sum_o["3p"]),
            "Pèrdues": _fmt_num(sum_o["tov"]), "Rebot Of": _fmt_num(sum_o["oreb"]),
            "Tirs Ll": _fmt_num(sum_o["ft"]), "Total": _fmt_num(sum_o["tot"]),
        },
        {
            first_col_name: "", "Equip": "Net (Argentona)",
            "Resultat": _fmt_num(sum_net["pts"], is_res=True, is_net=True),
            "Tirs 2P": _fmt_num(sum_net["2p"], is_net=True), "Tirs 3P": _fmt_num(sum_net["3p"], is_net=True),
            "Pèrdues": _fmt_num(sum_net["tov"], is_net=True), "Rebot Of": _fmt_num(sum_net["oreb"], is_net=True),
            "Tirs Ll": _fmt_num(sum_net["ft"], is_net=True), "Total": _fmt_num(sum_net["tot"], is_net=True),
        },
    ])

    raw_matrix = [sum_t, sum_o, sum_net]
    col_key_map = {"Tirs 2P": "2p", "Tirs 3P": "3p", "Pèrdues": "tov", "Rebot Of": "oreb", "Tirs Ll": "ft", "Total": "tot"}

    def _style_4fp(df):
        css = pd.DataFrame("", index=df.index, columns=df.columns)
        max_scale = max([abs(r[k]) for r in raw_matrix for k in ["2p", "3p", "tov", "oreb", "ft", "tot"]] + [10.0])
        for r_idx in range(len(df)):
            for col in df.columns:
                if col in ["Equip", first_col_name]:
                    css.loc[r_idx, col] = "text-align: left; font-weight: 500;" if r_idx == 2 else "text-align: left;"
                    continue
                if col == "Resultat":
                    if r_idx == 2:
                        val_res = raw_matrix[2]["pts"]
                        alp = 0.14
                        css.loc[r_idx, col] = f"background-color: rgba({'208, 0, 0' if val_res >= 0 else '0, 119, 182'}, {alp}); font-weight: 500; text-align: right;"
                    else:
                        css.loc[r_idx, col] = "text-align: right;"
                    continue
                k = col_key_map.get(col)
                if k:
                    val = raw_matrix[r_idx][k]
                    w_txt = "font-weight: 600;" if (col == "Total" or r_idx == 2) else "font-weight: 400;"
                    if abs(val) < 0.05:
                        css.loc[r_idx, col] = f"text-align: right; {w_txt}"
                    else:
                        alpha = 0.07 + 0.34 * min(abs(val) / max_scale, 1.0)
                        rgb = "208, 0, 0" if val > 0 else "0, 119, 182"
                        css.loc[r_idx, col] = f"background-color: rgba({rgb}, {alpha:.2f}); color: #1e293b; text-align: right; {w_txt}"
        return css

    st.dataframe(df_disp.style.apply(_style_4fp, axis=None), height=145, use_container_width=True, hide_index=True)

    # Taula d'explicació i La clau del partit
    st.markdown("<br>", unsafe_allow_html=True)
    df_expl = pd.DataFrame([
        {"Factor": "Tir (2P / 3P)", "Què ens explica": "Punts anotats restant-hi el cost de les possessions que has utilitzat per tirar i fallar"},
        {"Factor": "Pèrdues", "Què ens explica": "Quants punts deixes d'anotar a causa de les possessions perdudes"},
        {"Factor": "Rebot Ofensiu", "Què ens explica": "Quants punts guanyes generant segons intents per sobre de la mitjana de la lliga"},
        {"Factor": "Tirs Lliures", "Què ens explica": "Punts sumats des del tir lliure restant-hi les possessions gastades per anar a Tir Lliure"},
    ])
    st.dataframe(df_expl, height=178, use_container_width=True, hide_index=True)

    # Identificació automàtica del factor determinant
    net_factors = [
        ("2p", sum_net["2p"], "el nostre ENCERT EN EL TIR DE 2P", "la diferència del rival en el TIR DE 2P"),
        ("3p", sum_net["3p"], "el nostre ENCERT EN EL TIR DE 3P", "l'encert rival en el TIR DE 3P"),
        ("tov", sum_net["tov"], "el CONTROL DE PÈRDUES", "les nostres PÈRDUES DE PILOTA"),
        ("oreb", sum_net["oreb"], "el DOMINI DEL REBOT OFENSIU", "el REBOT OFENSIU concedit"),
        ("ft", sum_net["ft"], "la PRODUCCIÓ DES DEL TIR LLIURE", "la diferència en TIRS LLIURES"),
    ]
    top_f = max(net_factors, key=lambda x: abs(x[1]))
    clau_txt = top_f[2] if top_f[1] >= 0 else top_f[3]
    clau_col = "#d00000" if top_f[1] >= 0 else "#0077b6"
    tit_clau = "La clau de la mostra és:" if is_season else "La clau del partit és:"

    st.markdown(
        f"""
        <div style="margin-top: 12px; padding: 12px 16px; background-color: #fafafa; border: 1px solid #e5e7eb; border-left: 4px solid {clau_col}; border-radius: 6px; font-size: 14px;">
            <span style="color: #64748b;">{tit_clau}</span> &nbsp;
            <span style="font-weight: 600; color: {clau_col};">{clau_txt} ({top_f[1]:+.1f} pts)</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # En mode temporada, taula extra amb el balanç net partit a partit
    if is_season and len(per_game_rows) > 1:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("##### Desglossament Net Partit a Partit")
        match_rows = []
        raw_match_vals = []
        for r in per_game_rows:
            net_r = r["net"]
            match_rows.append({
                "Partit": f"{r['opp']} ({r['label']})",
                "Resultat": f"{int(round(net_r['pts'])):+d}",
                "Tirs 2P": f"{net_r['2p']:+.1f}",
                "Tirs 3P": f"{net_r['3p']:+.1f}",
                "Pèrdues": f"{net_r['tov']:+.1f}",
                "Rebot Of": f"{net_r['oreb']:+.1f}",
                "Tirs Ll": f"{net_r['ft']:+.1f}",
                "Total": f"{net_r['tot']:+.1f}",
            })
            raw_match_vals.append(net_r)

        df_m = pd.DataFrame(match_rows)
        def _style_m(df):
            css = pd.DataFrame("", index=df.index, columns=df.columns)
            for idx, r_val in enumerate(raw_match_vals):
                css.loc[idx, "Partit"] = "text-align: left;"
                css.loc[idx, "Resultat"] = f"color: {'#d00000' if r_val['pts'] >= 0 else '#0077b6'}; font-weight: 500; text-align: right;"
                for col, k in col_key_map.items():
                    v = r_val[k]
                    if abs(v) < 0.05:
                        css.loc[idx, col] = "text-align: right;"
                    else:
                        alp = 0.07 + 0.30 * min(abs(v) / 25.0, 1.0)
                        rgb = "208, 0, 0" if v > 0 else "0, 119, 182"
                        css.loc[idx, col] = f"background-color: rgba({rgb}, {alp:.2f}); text-align: right;"
            return css

        st.dataframe(df_m.style.apply(_style_m, axis=None), height=int((len(df_m) + 1) * 35.5) + 3, use_container_width=True, hide_index=True)

def render_rotation_distribution_chart(raw_box_df, games_meta_df, is_season=False, key_prefix="single"):
    """Gràfic 100% apilat per trams de rotació (Top 3, 4-5, 6-8, 9-12) estil editorial CB Argentona."""
    if raw_box_df is None or raw_box_df.empty:
        return

    df_b = raw_box_df.copy()
    is_team = (
        df_b["Player"].astype(str).str.lower().isin(["team", "totals", "total", "opponent", "rival", "equip"])
        | df_b["Name"].astype(str).str.lower().str.contains("team|total|opponent|equip|rival", na=False)
    )
    df_b = df_b[~is_team].copy()
    if df_b.empty:
        return

    # Calculem PTS, MIN i VAL exacte per fila
    pts = pd.to_numeric(df_b.get("Points", 0), errors="coerce").fillna(0.0)
    t2m = pd.to_numeric(df_b.get("2PM", 0), errors="coerce").fillna(0.0)
    t2a = pd.to_numeric(df_b.get("2PA", 0), errors="coerce").fillna(0.0)
    t3m = pd.to_numeric(df_b.get("3PM", 0), errors="coerce").fillna(0.0)
    t3a = pd.to_numeric(df_b.get("3PA", 0), errors="coerce").fillna(0.0)
    ftm = pd.to_numeric(df_b.get("FTM", 0), errors="coerce").fillna(0.0)
    fta = pd.to_numeric(df_b.get("FTA", 0), errors="coerce").fillna(0.0)
    reb_t = pd.to_numeric(df_b.get("Off Reb", 0), errors="coerce").fillna(0.0) + pd.to_numeric(df_b.get("Def Reb", 0), errors="coerce").fillna(0.0)
    ast = pd.to_numeric(df_b.get("Assists", 0), errors="coerce").fillna(0.0)
    rec = pd.to_numeric(df_b.get("Steals", 0), errors="coerce").fillna(0.0)
    tap = pd.to_numeric(df_b.get("Blocks", 0), errors="coerce").fillna(0.0)
    per = pd.to_numeric(df_b.get("Turnovers", 0), errors="coerce").fillna(0.0)
    fal = pd.to_numeric(df_b.get("Fouls", 0), errors="coerce").fillna(0.0)
    f_rec = pd.to_numeric(df_b.get("Fouls Drawn", 0), errors="coerce").fillna(0.0)

    df_b["_PTS"] = pts
    df_b["_MIN"] = df_b["MIN"].apply(parse_min_to_float) if "MIN" in df_b.columns else 0.0
    df_b["_VAL"] = (pts + reb_t + ast + rec + tap + f_rec) - ((t2a - t2m) + (t3a - t3m) + (fta - ftm) + per + fal)

    tiers_cfg = [
        ("Top 3", 0, 3, "#d00000", "#ffffff", 1),
        ("4 i 5", 3, 5, "#f28482", "#1e293b", 2),
        ("6 a 8", 5, 8, "#cbd5e1", "#1e293b", 3),
        ("9 a 12", 8, 12, "#64748b", "#ffffff", 4),
    ]

    def _build_bar_segments(df_group, metric_col, row_label, is_global=False):
        # Si és agregat (Global), agrupem primer per jugador
        agg_p = (
            df_group.groupby(["Player", "Name"], as_index=False)[["_VAL", "_PTS", "_MIN"]]
            .sum()
        )
        # Filtrem els que han jugat > 0 minuts i ordenem pel criteri triat
        agg_p = agg_p[agg_p["_MIN"] > 0].copy()
        if agg_p.empty:
            return [], []

        agg_p["_METRIC_POS"] = agg_p[metric_col].clip(lower=0.0)
        agg_p = agg_p.sort_values(by=["_METRIC_POS", metric_col, "_MIN"], ascending=[False, False, False]).head(12).reset_index(drop=True)

        tot_pos = float(agg_p["_METRIC_POS"].sum())
        if tot_pos <= 0:
            return [], []

        segs = []
        cum = 0.0
        boundaries = []
        for t_name, i0, i1, bg_col, txt_col, t_ord in tiers_cfg:
            sub = agg_p.iloc[i0:i1]
            t_val = float(sub["_METRIC_POS"].sum())
            pct = (t_val / tot_pos) * 100.0
            x0 = cum
            x1 = min(100.0, cum + pct)
            cum = x1
            if t_ord <= 3:
                boundaries.append(x1)

            p_list_str = ", ".join(
                f"#{str(r['Player']).replace('#', '').strip()} {str(r['Name']).split()[-1]} ({r[metric_col]:.0f})"
                for _, r in sub.iterrows()
            ) or "Cap jugador"

            segs.append({
                "Fila": row_label,
                "Tram": t_name,
                "Ordre": t_ord,
                "x0": round(x0, 2),
                "x1": round(x1, 2),
                "x_mid": round((x0 + x1) / 2.0, 2),
                "Pct": round(pct, 1),
                "Valor": round(t_val, 1),
                "Label_Pct": f"{pct:.0f}%" if pct >= 5.5 else "",
                "Color": bg_col,
                "Text_Color": txt_col,
                "Jugadors": p_list_str,
                "Is_Global": 1 if is_global else 0,
            })
        return segs, boundaries

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("##### Distribució de la producció per trams de rotació")

    all_segs = []
    row_order = []
    ref_boundaries = []

    if is_season:
        sel_metric = st.segmented_control(
            "Mètrica de repartiment",
            options=["Valoració (VAL)", "Punts (PTS)", "Minuts (MIN)"],
            default="Valoració (VAL)",
            key=f"{key_prefix}_rot_metric",
        )
        m_col = "_VAL" if "VAL" in sel_metric else ("_PTS" if "PTS" in sel_metric else "_MIN")

        # Ordenem partits cronològicament segons games_meta_df
        meta_ordered = games_meta_df.sort_values("date") if "date" in games_meta_df.columns else games_meta_df
        for _, gm in meta_ordered.iterrows():
            gid = str(gm["game_id"])
            g_sub = df_b[df_b["game_id"].astype(str) == gid]
            if g_sub.empty:
                continue
            rnd = str(gm.get("round", "")).replace("Jornada ", "J").strip()
            opp = str(gm.get("opponent", "Rival")).strip()
            sc_t, sc_o = gm.get("score_team"), gm.get("score_opp")
            diff_str = f" ({int(sc_t - sc_o):+d})" if pd.notna(sc_t) and pd.notna(sc_o) else ""
            row_lbl = f"{rnd} · {opp}{diff_str}" if rnd else f"{opp}{diff_str}"

            segs, _ = _build_bar_segments(g_sub, m_col, row_lbl, is_global=False)
            if segs:
                all_segs.extend(segs)
                row_order.append(row_lbl)

        # Barra global inferior
        g_segs, ref_boundaries = _build_bar_segments(df_b, m_col, "Global Selecció", is_global=True)
        if g_segs:
            all_segs.extend(g_segs)
            row_order.append("Global Selecció")
    else:
        for lbl, m_col in [("Valoració (VAL)", "_VAL"), ("Punts (PTS)", "_PTS"), ("Minuts (MIN)", "_MIN")]:
            segs, bnd = _build_bar_segments(df_b, m_col, lbl, is_global=(m_col == "_VAL"))
            if segs:
                all_segs.extend(segs)
                row_order.append(lbl)
                if m_col == "_VAL":
                    ref_boundaries = bnd

    if not all_segs:
        return

    df_plot = pd.DataFrame(all_segs)
    st.caption("Pes de cada tram sobre el total positiu dels 12 primers jugadors (ordenats dins de cada partit per la mètrica triada).")

    # Llegenda neta horitzontal estil editorial
    st.markdown(
        """
        <div style="display: flex; flex-wrap: wrap; gap: 18px; align-items: center; margin: 6px 0 10px 0; font-size: 13px; color: #475569;">
            <span style="display: inline-flex; align-items: center; gap: 6px;"><span style="width: 12px; height: 12px; border-radius: 3px; background: #d00000; display: inline-block;"></span>Top 3</span>
            <span style="display: inline-flex; align-items: center; gap: 6px;"><span style="width: 12px; height: 12px; border-radius: 3px; background: #f28482; display: inline-block;"></span>4 i 5</span>
            <span style="display: inline-flex; align-items: center; gap: 6px;"><span style="width: 12px; height: 12px; border-radius: 3px; background: #cbd5e1; display: inline-block;"></span>6 a 8</span>
            <span style="display: inline-flex; align-items: center; gap: 6px;"><span style="width: 12px; height: 12px; border-radius: 3px; background: #64748b; display: inline-block;"></span>9 a 12</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    bars = alt.Chart(df_plot).mark_bar(height=24).encode(
        x=alt.X("x0:Q", title="% sobre el total de l'equip", scale=alt.Scale(domain=[0, 100]), axis=alt.Axis(values=[0, 20, 40, 60, 80, 100], format="d")),
        x2="x1:Q",
        y=alt.Y("Fila:N", sort=row_order, title=None, axis=alt.Axis(labelLimit=200)),
        color=alt.Color("Color:N", scale=None),
        tooltip=[
            alt.Tooltip("Fila:N", title="Partit / Mètrica"),
            alt.Tooltip("Tram:N", title="Tram"),
            alt.Tooltip("Pct:Q", title="Pes (%)", format=".1f"),
            alt.Tooltip("Valor:Q", title="Valor acumulat", format=".1f"),
            alt.Tooltip("Jugadors:N", title="Jugadors"),
        ],
    )

    txt = alt.Chart(df_plot).mark_text(fontSize=11, fontWeight="bold", baseline="middle", align="center").encode(
        x="x_mid:Q",
        y=alt.Y("Fila:N", sort=row_order),
        text="Label_Pct:N",
        color=alt.Color("Text_Color:N", scale=None),
    )

    chart_layers = bars + txt
    if ref_boundaries:
        df_rules = pd.DataFrame({"x": ref_boundaries})
        rules = alt.Chart(df_rules).mark_rule(strokeDash=[4, 4], color="#1e293b", opacity=0.45, strokeWidth=1.2).encode(x="x:Q")
        chart_layers = chart_layers + rules

    chart_h = max(145, len(row_order) * 34 + 45)
    st.altair_chart(chart_layers.properties(height=chart_h).configure_view(strokeWidth=0), use_container_width=True)
               
def style_boxscore(df_disp, mode="Tradicional", is_per_game=False, is_totals_view=False):
    def apply_row_styles(df):
        css_df = pd.DataFrame("text-align: right;", index=df.index, columns=df.columns)

        for col_name in ["Jugador", "Passador", "Anotador", "Mètrica"]:
            if col_name in df.columns:
                css_df[col_name] = "text-align: left;"
        if "#" in df.columns:
            css_df["#"] = "text-align: center;"

        for i in df.index:
            row = df.loc[i]

            # Obtenir PJ del jugador per escalar si estem en totals acumulats
            pj_val = 1.0
            if "PJ" in df.columns:
                try:
                    pj_val = max(float(row["PJ"]), 1.0)
                except Exception:
                    pj_val = 1.0

            # -------------------------------------------------------------
            # 1. TRADICIONAL
            # -------------------------------------------------------------
            if mode == "Tradicional":
                min_att = 0.7 if is_per_game else (2.0 * pj_val if is_totals_view else 2.0)

                # Tirs: Llindars ajustats a Copa Catalunya (T2 vermell >= 55% o alt volum; blau < 40%)
                for shot_pct, shot_ai in [("%T2", "T2 (A/I)"), ("%T3", "T3 (A/I)"), ("%TL", "TL (A/I)")]:
                    if shot_ai in df.columns:
                        m, a = parse_fraction(row[shot_ai])
                        if a >= min_att:
                            pct = (m / a) * 100.0 if a > 0 else 0.0
                            color = None
                            if shot_pct == "%T2":
                                # Vermell si fa >= 55% O si ha ficat molts tirs (ex: >= 6 ficats amb >= 50%)
                                t2_vol_limit = (4.0 * pj_val) if is_totals_view else (4.0 if is_per_game else 6.0)
                                if pct >= 55.0 or (m >= t2_vol_limit and pct >= 50.0):
                                    color = STYLE_RED
                                elif pct < 40.0:  # Ara qualsevol per sota del 40% surt blau!
                                    color = STYLE_BLUE

                            elif shot_pct == "%T3":
                                if pct >= 40.0 or (m >= 3.0 and pct >= 35.0):
                                    color = STYLE_RED
                                elif pct <= 22.0:
                                    color = STYLE_BLUE

                            elif shot_pct == "%TL":
                                if pct >= 75.0:
                                    color = STYLE_RED
                                elif pct <= 50.0:
                                    color = STYLE_BLUE

                            if color:
                                css_df.loc[i, shot_ai] = color
                                if shot_pct in df.columns:
                                    css_df.loc[i, shot_pct] = color
                # Punts destacats
                pts_limit = (13.0 * pj_val) if is_totals_view else 13.0
                for pts_col in ["PTS", "PTS/P", "PPP"]:
                    if pts_col in df.columns:
                        try:
                            if float(row[pts_col]) >= pts_limit: css_df.loc[i, pts_col] = STYLE_RED
                        except Exception: pass

                # Llindars dinàmics de volum
                reb_limit = (6.0 * pj_val) if is_totals_view else 6.0
                ast_limit = (3.5 * pj_val) if is_totals_view else 3.5
                rec_limit = (1.2 * pj_val) if is_totals_view else (1.2 if is_per_game else 2.0)
                tap_limit = (1.0 * pj_val) if is_totals_view else (0.8 if is_per_game else 1.0)
                per_limit = (2.5 * pj_val) if is_totals_view else 2.5

                if "REB_T" in df.columns:
                    try:
                        if float(row["REB_T"]) >= reb_limit: css_df.loc[i, "REB_T"] = STYLE_RED
                    except Exception: pass

                if "AST" in df.columns:
                    try:
                        if float(row["AST"]) >= ast_limit: css_df.loc[i, "AST"] = STYLE_RED
                    except Exception: pass

                if "REC" in df.columns:
                    try:
                        if float(row["REC"]) >= rec_limit: css_df.loc[i, "REC"] = STYLE_RED
                    except Exception: pass

                if "TAP" in df.columns:
                    try:
                        if float(row["TAP"]) >= tap_limit: css_df.loc[i, "TAP"] = STYLE_RED
                    except Exception: pass

                per_col_name = "PER/P" if "PER/P" in df.columns else "PER"
                if per_col_name in df.columns:
                    try:
                        if float(row[per_col_name]) >= per_limit: css_df.loc[i, per_col_name] = STYLE_BLUE
                    except Exception: pass

                # VALORACIÓ
                target_val_col = "VAL/P" if "VAL/P" in df.columns else ("VPP" if "VPP" in df.columns else "VAL")
                if target_val_col in df.columns:
                    try:
                        v = float(row[target_val_col])
                        val_limit = (14.0 * pj_val) if (is_totals_view and target_val_col == "VAL") else 14.0
                        if v >= val_limit: css_df.loc[i, target_val_col] = STYLE_RED
                        elif v < 0: css_df.loc[i, target_val_col] = STYLE_BLUE
                    except Exception: pass

            # -------------------------------------------------------------
            # 2. 4 FACTORS INDIVIDUALS
            # -------------------------------------------------------------
            elif mode == "4Factors":
                if "USG%" in df.columns:
                    try:
                        if float(row["USG%"]) >= 28.0: css_df.loc[i, "USG%"] = STYLE_RED
                    except Exception: pass
                if "1. eFG% (Tir)" in df.columns:
                    try:
                        v = float(row["1. eFG% (Tir)"])
                        if v >= 60.0: css_df.loc[i, "1. eFG% (Tir)"] = STYLE_RED
                        elif v <= 35.0 and v > 0: css_df.loc[i, "1. eFG% (Tir)"] = STYLE_BLUE
                    except Exception: pass
                if "2. TOV% (Pèrdues)" in df.columns:
                    try:
                        v = float(row["2. TOV% (Pèrdues)"])
                        if v <= 8.0 and v >= 0: css_df.loc[i, "2. TOV% (Pèrdues)"] = STYLE_RED
                        elif v >= 25.0: css_df.loc[i, "2. TOV% (Pèrdues)"] = STYLE_BLUE
                    except Exception: pass
                if "3. OREB% (Rebot)" in df.columns:
                    try:
                        v = float(row["3. OREB% (Rebot)"])
                        if v >= 9.0:
                            css_df.loc[i, "3. OREB% (Rebot)"] = STYLE_RED
                        elif v <= 3.0:  # També blau per al 0%
                            css_df.loc[i, "3. OREB% (Rebot)"] = STYLE_BLUE
                    except Exception:
                        pass
                if "4. FT Rate (TL)" in df.columns:
                    try:
                        if float(row["4. FT Rate (TL)"]) >= 0.25: css_df.loc[i, "4. FT Rate (TL)"] = STYLE_RED
                    except Exception: pass

            # -------------------------------------------------------------
            # 3. ZONES DE TIR
            # -------------------------------------------------------------
            elif mode == "Zones":
                min_att_z = 0.6 if is_per_game else (3.0 if is_totals_view else 2.0)

                for col in ["Aro (Rim)", "Pintura (Paint)", "Mitja Distància (MR)"]:
                    if col in df.columns:
                        m, a = parse_fraction(row[col])
                        if a >= min_att_z:
                            pct = (m / a) * 100.0
                            if pct >= 65.0: css_df.loc[i, col] = STYLE_RED
                            elif pct <= 25.0: css_df.loc[i, col] = STYLE_BLUE

                for col in ["Triple Cantonada (C3)", "Triple Frontal (ATB3)"]:
                    if col in df.columns:
                        m, a = parse_fraction(row[col])
                        if a >= min_att_z:
                            pct = (m / a) * 100.0
                            if pct >= 45.0: css_df.loc[i, col] = STYLE_RED
                            elif pct <= 20.0: css_df.loc[i, col] = STYLE_BLUE

            # -------------------------------------------------------------
            # 4. ACCIONS DEFENSIVES
            # -------------------------------------------------------------
            elif mode == "Defensa":
                defl_limit = (2.5 * pj_val) if is_totals_view else 2.0
                rec_limit = (1.5 * pj_val) if is_totals_view else 1.5
                tap_limit = (1.0 * pj_val) if is_totals_view else 1.0

                if "Defleccions" in df.columns:
                    try:
                        if float(row["Defleccions"]) >= defl_limit: css_df.loc[i, "Defleccions"] = STYLE_RED
                    except Exception: pass
                if "Robatoris (REC)" in df.columns:
                    try:
                        if float(row["Robatoris (REC)"]) >= rec_limit: css_df.loc[i, "Robatoris (REC)"] = STYLE_RED
                    except Exception: pass
                if "Taps Totals (TAP)" in df.columns:
                    try:
                        if float(row["Taps Totals (TAP)"]) >= tap_limit: css_df.loc[i, "Taps Totals (TAP)"] = STYLE_RED
                    except Exception: pass

            # -------------------------------------------------------------
            # 5. IMPACTE I CONTEXT (Transició, 2a Op i Faltes)
            # -------------------------------------------------------------
            elif "context" in str(mode).lower() or "impacte" in str(mode).lower():
                min_fb = 1.0 if is_per_game else (2.0 * pj_val if is_totals_view else 2.0)
                if "Transició" in df.columns:
                    m, a = parse_fraction(row["Transició"])
                    if m >= min_fb: css_df.loc[i, "Transició"] = STYLE_RED
                    elif a >= min_fb and m == 0: css_df.loc[i, "Transició"] = STYLE_BLUE

                if "2a Oportunitat" in df.columns:
                    m, a = parse_fraction(row["2a Oportunitat"])
                    if m >= min_fb: css_df.loc[i, "2a Oportunitat"] = STYLE_RED
                    elif a >= min_fb and m == 0: css_df.loc[i, "2a Oportunitat"] = STYLE_BLUE

                per_limit_ctx = (2.5 * pj_val) if is_totals_view else 2.5
                lto_limit_ctx = (1.2 * pj_val) if is_totals_view else 1.2
                fal_limit_ctx = (3.5 * pj_val) if is_totals_view else 3.5

                for per_col in ["PER Totals", "Pèrdues", "PER/P"]:
                    if per_col in df.columns:
                        try:
                            if float(row[per_col]) >= per_limit_ctx: css_df.loc[i, per_col] = STYLE_BLUE
                        except Exception: pass

                for lto_col in ["Vives (LTO)", "LTO/P"]:
                    if lto_col in df.columns:
                        try:
                            if float(row[lto_col]) >= lto_limit_ctx: css_df.loc[i, lto_col] = STYLE_BLUE
                        except Exception: pass

                for fal_col in ["Faltes Com.", "Faltes Com./P"]:
                    if fal_col in df.columns:
                        try:
                            if float(row[fal_col]) >= fal_limit_ctx: css_df.loc[i, fal_col] = STYLE_BLUE
                        except Exception: pass

                for frec_col in ["Faltes Reb.", "Faltes Reb./P"]:
                    if frec_col in df.columns:
                        try:
                            if float(row[frec_col]) >= fal_limit_ctx: css_df.loc[i, frec_col] = STYLE_RED
                        except Exception: pass

            # -------------------------------------------------------------
            # 6. XARXA D'ASSISTÈNCIES
            # -------------------------------------------------------------
            elif "assist" in str(mode).lower():
                pts_gen_limit = 35.0 if is_totals_view else 8.0
                ast_net_limit = 15.0 if is_totals_view else 4.0

                for pts_col in ["PTS Generats", "Punts Generats"]:
                    if pts_col in df.columns:
                        try:
                            if float(row[pts_col]) >= pts_gen_limit: css_df.loc[i, pts_col] = STYLE_RED
                        except Exception: pass

                if "AST" in df.columns:
                    try:
                        if float(row["AST"]) >= ast_net_limit: css_df.loc[i, "AST"] = STYLE_RED
                    except Exception: pass

            # -------------------------------------------------------------
            # 7. REBOT I 2A OPORTUNITAT
            # -------------------------------------------------------------
            elif "rebot" in str(mode).lower():
                reb_tot_lim = (6.0 * pj_val) if is_totals_view else 6.0
                reb_off_lim = (2.0 * pj_val) if is_totals_view else 2.0

                if "REB_T" in df.columns:
                    try:
                        if float(row["REB_T"]) >= reb_tot_lim: css_df.loc[i, "REB_T"] = STYLE_RED
                    except Exception: pass

                if "REB_O" in df.columns:
                    try:
                        if float(row["REB_O"]) >= reb_off_lim: css_df.loc[i, "REB_O"] = STYLE_RED
                    except Exception: pass

                # OREB% / RO%: Vermell si >= 12% i BLAU si <= 4% (inclou el 0.0%)
                for oreb_col in ["OREB%", "RO%", "3. OREB% (Rebot)"]:
                    if oreb_col in df.columns:
                        try:
                            v = float(row[oreb_col])
                            if v >= 9.0:
                                css_df.loc[i, oreb_col] = STYLE_RED
                            elif v <= 3.0:  # Aquí el 0% es pintarà en BLAU!
                                css_df.loc[i, oreb_col] = STYLE_BLUE
                        except Exception: pass

                if "REB/Min" in df.columns:
                    try:
                        if float(row["REB/Min"]) >= 0.25: css_df.loc[i, "REB/Min"] = STYLE_RED
                    except Exception: pass

                # Segona oportunitat (A/I i %)
                for col_2a in ["2a Op. (A/I)", "2a Op"]:
                    if col_2a in df.columns:
                        m2, a2 = parse_fraction(row[col_2a])
                        min_2a = 1.0 if is_per_game else (2.0 * pj_val if is_totals_view else 2.0)
                        if m2 >= min_2a: css_df.loc[i, col_2a] = STYLE_RED
                        elif a2 >= min_2a and m2 == 0: css_df.loc[i, col_2a] = STYLE_BLUE

                if "% 2a Op." in df.columns:
                    try:
                        v2 = float(row["% 2a Op."])
                        if v2 >= 60.0: css_df.loc[i, "% 2a Op."] = STYLE_RED
                        elif v2 <= 25.0 and v2 > 0: css_df.loc[i, "% 2a Op."] = STYLE_BLUE
                    except Exception: pass

                pts_2a_lim = (3.0 * pj_val) if is_totals_view else 3.0
                if "Pts 2a Op." in df.columns:
                    try:
                        if float(row["Pts 2a Op."]) >= pts_2a_lim: css_df.loc[i, "Pts 2a Op."] = STYLE_RED
                    except Exception: pass

        return css_df

    styler = df_disp.style.apply(apply_row_styles, axis=None)

    # FORMAT DECIMAL NET: Impedeix que surtin valors com '35.500000'
    fmt_dict = {}
    for col in df_disp.columns:
        if col in ["%T2", "%T3", "%TL", "% Taps Recuperats", "% 2a Op.", "OREB%", "RO%"]:
            if df_disp[col].dtype in [float, np.float64, int, np.int64]:
                fmt_dict[col] = "{:.1f}%"
        elif "%" in col or "eFG" in col or "TOV" in col or "OREB" in col or "USG" in col:
            if df_disp[col].dtype in [float, np.float64, int, np.int64]:
                fmt_dict[col] = "{:.1f}%"
        elif "FT Rate" in col or "REB/Min" in col:
            fmt_dict[col] = "{:.2f}"
        elif col in ["MIN", "MIN/P", "PPP", "VPP", "VAL/P", "Reb/P", "PTS/P"]:
            if df_disp[col].dtype in [float, np.float64]:
                fmt_dict[col] = "{:.1f}"
        elif df_disp[col].dtype in [float, np.float64]:
            # Qualsevol altre decimal de l'app es formata netament a 1 decimal
            fmt_dict[col] = "{:.1f}"

    if fmt_dict:
        styler = styler.format(fmt_dict, na_rep="-")

    return styler

def clean_txt(t):
    """Elimina accents, espais i passa a minúscules de forma segura."""
    return "".join(
        c for c in unicodedata.normalize("NFD", str(t))
        if unicodedata.category(c) != "Mn"
    ).lower().strip()

from itertools import combinations

from itertools import combinations

from itertools import combinations

def get_nman_combos_summary(l_df, b_df_or_players, n=2, target_p_num=None, target_p_tuple=None, min_poss=5):
    """Calcula Duos (2) i Trios (3) de forma segura i compatible amb qualsevol estil de crida."""
    if l_df.empty:
        return pd.DataFrame()

    # 1. Normalitzem player_options tant si arriba un DataFrame (b_df) com una llista
    if isinstance(b_df_or_players, pd.DataFrame):
        clean_b = b_df_or_players[~b_df_or_players["Player"].astype(str).str.lower().isin(["totals", "total", "opponent", "team", "equip"])].copy()
        grouped_p = clean_b.groupby(["Player", "Name"]).size().reset_index()
        player_options = []
        for _, r in grouped_p.iterrows():
            p_num = str(r["Player"]).replace("#", "").strip()
            p_name = str(r["Name"]).strip()
            player_options.append((f"#{p_num} {p_name}", p_num, p_name))
    else:
        player_options = list(b_df_or_players)

    if not player_options:
        return pd.DataFrame()

    # 2. Identifiquem el jugador tant si ens arriba el número ('24') com el tuple
    target_tuple = target_p_tuple
    if target_tuple is None and target_p_num is not None:
        t_num_clean = str(target_p_num).replace("#", "").strip()
        for p_tup in player_options:
            if str(p_tup[1]).replace("#", "").strip() == t_num_clean:
                target_tuple = p_tup
                break

    # 3. Pre-calculem les màscares de presència dels jugadors a pista
    p_masks = {}
    for p_tup in player_options:
        p_label, p_num, p_name = p_tup
        p_masks[p_tup] = l_df.apply(lambda r: is_player_in_lineup(r, p_num, p_name), axis=1).values

    # 4. Generem les combinacions
    if target_tuple:
        other_players = [p for p in player_options if p != target_tuple]
        combos_to_eval = [(target_tuple,) + others for others in combinations(other_players, n - 1)]
    else:
        combos_to_eval = list(combinations(player_options, n))

    # 5. Calculem possessions i mètriques reals amb el motor oficial
    rows = []
    for combo in combos_to_eval:
        combo_mask = p_masks[combo[0]].copy()
        for p in combo[1:]:
            combo_mask &= p_masks[p]

        if not combo_mask.any():
            continue

        df_sub = l_df[combo_mask]
        st = aggregate_lineup_data(df_sub)
        poss = st.get("poss", 0)

        if poss < min_poss:
            continue

        combo_labels = [p[0] for p in combo]
        rows.append({
            "Combinació": " + ".join(sorted(combo_labels)),
            "POSS": int(round(poss)),
            "+/-": int(round(st.get("plus_minus", 0))),
            "Net Rating": round(st.get("net_rtg", 0), 1),
            "OER (Atac)": round(st.get("oer", 0), 1),
            "DER (Defensa)": round(st.get("der", 0), 1),
            "eFG%": round(st.get("efg", 0), 1),
            "eFG% Riv": round(st.get("opp_efg", 0), 1),
        })

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(by="Net Rating", ascending=False).reset_index(drop=True)
    return df_out

def render_offensive_impact_chart(box_or_agg, df_creadors, df_4f, is_season=False, is_per_game=False):
    """Dibuixa el gràfic de bombolles: (Punts + Assistits) vs Minuts, tamany = USG%."""
    if box_or_agg is None or box_or_agg.empty:
        return

    def _norm_txt(t):
        return "".join(
            c for c in unicodedata.normalize("NFD", str(t))
            if unicodedata.category(c) != "Mn"
        ).lower().strip()

    def _clean_dorsal(val):
        digits = re.sub(r"[^\d]", "", str(val))
        return str(int(digits)) if digits else ""

    # 1. Mapa de Punts Assistits (detecta tant "Nom (#32)" com "#32 Nom")
    ast_pts_by_num = {}
    ast_pts_by_name = {}
    if df_creadors is not None and not df_creadors.empty:
        name_col = next(
            (c for c in ["Passador", "Jugador", "Creador", "Name", "Player"] if c in df_creadors.columns),
            df_creadors.columns[0],
        )
        pts_col = next(
            (c for c in ["Punts_Generats_Totals", "PTS Generats", "Punts_Generats"] if c in df_creadors.columns),
            None,
        )
        if pts_col:
            for _, r in df_creadors.iterrows():
                val_pts = float(pd.to_numeric(r[pts_col], errors="coerce") or 0.0)
                k_num = _clean_dorsal(r["#"]) if "#" in df_creadors.columns else ""
                clean_n = ""
                if name_col:
                    raw_n = str(r[name_col]).strip()
                    m_end = re.search(r"\(\s*#?(\d+)\s*\)$", raw_n)
                    m_start = re.match(r"^#?(\d+)\s+(.+)$", raw_n)
                    if m_end:
                        if not k_num:
                            k_num = _clean_dorsal(m_end.group(1))
                        clean_n = _norm_txt(raw_n[:m_end.start()])
                    elif m_start:
                        if not k_num:
                            k_num = _clean_dorsal(m_start.group(1))
                        clean_n = _norm_txt(m_start.group(2))
                    else:
                        clean_n = _norm_txt(raw_n)

                if k_num:
                    ast_pts_by_num[k_num] = ast_pts_by_num.get(k_num, 0.0) + val_pts
                if clean_n:
                    ast_pts_by_name[clean_n] = ast_pts_by_name.get(clean_n, 0.0) + val_pts

    # 2. Mapa d'USG% (des de df_4f)
    usg_by_num = {}
    usg_by_name = {}
    if df_4f is not None and not df_4f.empty and "USG%" in df_4f.columns:
        for _, r in df_4f.iterrows():
            val_usg = float(pd.to_numeric(str(r["USG%"]).replace("%", "").strip(), errors="coerce") or 0.0)
            if "#" in df_4f.columns:
                usg_by_num[str(r["#"]).replace("#", "").strip()] = val_usg
            if "Jugador" in df_4f.columns:
                usg_by_name[_norm_txt(r["Jugador"])] = val_usg

    # 3. Construir taula unificada per al gràfic
    chart_rows = []
    for _, r in box_or_agg.iterrows():
        p_num = str(r["Player"]).replace("#", "").strip()
        p_name = str(r["Name"]).strip()

        if is_season:
            pj = max(float(r.get("PJ", 1.0)), 1.0)
            raw_pts = float(pd.to_numeric(r.get("PTS", 0.0), errors="coerce") or 0.0)
            raw_min = float(pd.to_numeric(r.get("MIN_TOT", 0.0), errors="coerce") or 0.0)
            pts = (raw_pts / pj) if is_per_game else raw_pts
            mins = (raw_min / pj) if is_per_game else raw_min
        else:
            pj = 1.0
            pts = float(pd.to_numeric(r.get("Points", 0.0), errors="coerce") or 0.0)
            mins = parse_min_to_float(r.get("MIN", 0.0))

        if mins <= 0:
            continue

        pts_ast_tot = ast_pts_by_num.get(_clean_dorsal(p_num), ast_pts_by_name.get(_norm_txt(p_name), 0.0))
        pts_ast = (pts_ast_tot / pj) if (is_season and is_per_game) else pts_ast_tot
        usg = usg_by_num.get(p_num, usg_by_name.get(_norm_txt(p_name), 0.0))

        # Etiqueta curta per al gràfic (ex: "#9 Martori")
        parts_n = p_name.split()
        short_n = f"#{p_num} {parts_n[-1]}" if len(parts_n) >= 2 else f"#{p_num} {p_name}"

        chart_rows.append({
            "Etiqueta": short_n,
            "Jugador": f"#{p_num} {p_name}",
            "Punts Produïts": round(pts + pts_ast, 1),
            "Punts Anotats": round(pts, 1),
            "Punts Assistits": round(pts_ast, 1),
            "Minuts": round(mins, 1),
            "USG%": round(usg, 1),
            "_size_val": max(usg, 2.0),
        })

    df_chart = pd.DataFrame(chart_rows)
    if df_chart.empty:
        return

    suffix = " / Partit" if (is_season and is_per_game) else (" (Temporada)" if is_season else "")
    x_title = f"Punts Produïts: Anotats + Assistits{suffix}"
    y_title = f"Minuts Jugats{suffix}"

    st.markdown(f"##### Producció Ofensiva Total vs Minuts i USG%{suffix}")
    st.caption("Mida de la bombolla = **% d'Ús (USG%)** · Línies discontínues = mitjana dels jugadors mostrats")

    max_x = max(float(df_chart["Punts Produïts"].max()) * 1.12, 10.0)
    max_y = max(float(df_chart["Minuts"].max()) * 1.18, 10.0)

    # Evitar superposició de noms quan dues bombolles estan molt juntes
    df_chart = df_chart.sort_values("Punts Produïts").reset_index(drop=True)
    placed_labels = []
    y_texts = []
    for _, row in df_chart.iterrows():
        cx, cy = row["Punts Produïts"], row["Minuts"]
        chosen_yt = cy + max_y * 0.045
        for off in [0.045, -0.055, 0.085, -0.095]:
            cand_yt = cy + max_y * off
            if cand_yt < max_y * 0.02:
                continue
            conflict = any(
                abs(cx - lx) < max_x * 0.09 and abs(cand_yt - ly) < max_y * 0.06
                for lx, ly in placed_labels
            )
            if not conflict:
                chosen_yt = cand_yt
                break
        y_texts.append(chosen_yt)
        placed_labels.append((cx, chosen_yt))
    df_chart["y_text"] = y_texts

    avg_x = float(df_chart["Punts Produïts"].mean())
    avg_y = float(df_chart["Minuts"].mean())

    base = alt.Chart(df_chart)

    # Línies de referència (mitjana X i Y)
    rule_x = alt.Chart(pd.DataFrame({"x": [avg_x]})).mark_rule(
        strokeDash=[4, 4], color="#adb5bd", strokeWidth=1.5
    ).encode(x="x:Q")

    rule_y = alt.Chart(pd.DataFrame({"y": [avg_y]})).mark_rule(
        strokeDash=[4, 4], color="#adb5bd", strokeWidth=1.5
    ).encode(y="y:Q")

    # Bombolles (eixos clavats a 0 i amb aire suficient a dalt i a la dreta)
    points = base.mark_circle(
        color="#d00000",
        opacity=0.68,
        stroke="#800000",
        strokeWidth=1.5,
    ).encode(
        x=alt.X("Punts Produïts:Q", title=x_title, scale=alt.Scale(domain=[0, max_x], nice=True)),
        y=alt.Y("Minuts:Q", title=y_title, scale=alt.Scale(domain=[0, max_y], nice=True)),
        size=alt.Size(
            "USG%:Q",
            title="USG (%)",
            scale=alt.Scale(range=[80, 1200], domain=[0, max(float(df_chart["USG%"].max()), 35.0)]),
            legend=alt.Legend(orient="right"),
        ),
        tooltip=[
            alt.Tooltip("Jugador:N", title="Jugador"),
            alt.Tooltip("Punts Produïts:Q", title="Punts Produïts (Total)", format=".1f"),
            alt.Tooltip("Punts Anotats:Q", title="• Anotats", format=".1f"),
            alt.Tooltip("Punts Assistits:Q", title="• Assistits", format=".1f"),
            alt.Tooltip("Minuts:Q", title="Minuts", format=".1f"),
            alt.Tooltip("USG%:Q", title="USG (%)", format=".1f"),
        ],
    )

    # Noms separats automàticament si s'apropen
    text = base.mark_text(
        align="center",
        baseline="middle",
        fontSize=11,
        fontWeight="bold",
        color="#212529",
    ).encode(
        x="Punts Produïts:Q",
        y="y_text:Q",
        text="Etiqueta:N",
    )

    chart = (rule_x + rule_y + points + text).properties(
        height=480,
        padding={"top": 18, "right": 12},
    )
    st.altair_chart(chart, use_container_width=True)

def render_defensive_impact_chart(box_or_agg, df_def_raw, is_season=False, is_per_game=False):
    """Dibuixa el gràfic de bombolles defensiu: (Defleccions + REC + TAP) vs Minuts, tamany = Faltes."""
    if box_or_agg is None or box_or_agg.empty:
        return

    def _norm_txt(t):
        return "".join(
            c for c in unicodedata.normalize("NFD", str(t))
            if unicodedata.category(c) != "Mn"
        ).lower().strip()

    def _clean_dorsal(val):
        digits = re.sub(r"[^\d]", "", str(val))
        return str(int(digits)) if digits else ""

    # 1. Mapa d'accions defensives des de get_defensive_actions (sense dividir)
    def_by_num = {}
    def_by_name = {}
    if df_def_raw is not None and not df_def_raw.empty:
        for _, r in df_def_raw.iterrows():
            defl = float(pd.to_numeric(r.get("Defleccions", 0.0), errors="coerce") or 0.0)
            rec = float(pd.to_numeric(r.get("Robatoris (REC)", 0.0), errors="coerce") or 0.0)
            tap = float(pd.to_numeric(r.get("Taps Totals (TAP)", 0.0), errors="coerce") or 0.0)
            entry = {"defl": defl, "rec": rec, "tap": tap}

            if "#" in df_def_raw.columns:
                k_num = _clean_dorsal(r["#"])
                if k_num:
                    def_by_num[k_num] = entry
            if "Jugador" in df_def_raw.columns:
                def_by_name[_norm_txt(r["Jugador"])] = entry

    # 2. Construir taula unificada per al gràfic
    chart_rows = []
    for _, r in box_or_agg.iterrows():
        p_num = str(r["Player"]).replace("#", "").strip()
        p_num_key = _clean_dorsal(p_num)
        p_name = str(r["Name"]).strip()

        if is_season:
            pj = max(float(r.get("PJ", 1.0)), 1.0)
            raw_min = float(pd.to_numeric(r.get("MIN_TOT", 0.0), errors="coerce") or 0.0)
            raw_fal = float(pd.to_numeric(r.get("FAL", 0.0), errors="coerce") or 0.0)
            raw_rec_fb = float(pd.to_numeric(r.get("REC", 0.0), errors="coerce") or 0.0)
            raw_tap_fb = float(pd.to_numeric(r.get("TAP", 0.0), errors="coerce") or 0.0)

            mins = (raw_min / pj) if is_per_game else raw_min
            faltes = (raw_fal / pj) if is_per_game else raw_fal
        else:
            pj = 1.0
            mins = parse_min_to_float(r.get("MIN", 0.0))
            faltes = float(pd.to_numeric(r.get("Fouls", 0.0), errors="coerce") or 0.0)
            raw_rec_fb = float(pd.to_numeric(r.get("Steals", 0.0), errors="coerce") or 0.0)
            raw_tap_fb = float(pd.to_numeric(r.get("Blocks", 0.0), errors="coerce") or 0.0)

        if mins <= 0:
            continue

        d_info = def_by_num.get(p_num_key, def_by_name.get(_norm_txt(p_name), None))
        if d_info:
            defl_tot, rec_tot, tap_tot = d_info["defl"], d_info["rec"], d_info["tap"]
        else:
            defl_tot, rec_tot, tap_tot = 0.0, raw_rec_fb, raw_tap_fb

        div = pj if (is_season and is_per_game) else 1.0
        defl = defl_tot / div
        rec = rec_tot / div
        tap = tap_tot / div
        accions_tot = defl + rec + tap

        acc_40 = (accions_tot / mins) * 40.0 if mins > 0 else 0.0
        fal_40 = (faltes / mins) * 40.0 if mins > 0 else 0.0

        parts_n = p_name.split()
        short_n = f"#{p_num} {parts_n[-1]}" if len(parts_n) >= 2 else f"#{p_num} {p_name}"

        chart_rows.append({
            "Etiqueta": short_n,
            "Jugador": f"#{p_num} {p_name}",
            "Accions Defensives": round(accions_tot, 1),
            "Defleccions": round(defl, 1),
            "Recuperacions": round(rec, 1),
            "Taps": round(tap, 1),
            "Minuts": round(mins, 1),
            "Faltes": round(faltes, 1),
            "Accions / 40m": round(acc_40, 1),
            "Faltes / 40m": round(fal_40, 1),
        })

    df_chart = pd.DataFrame(chart_rows)
    if df_chart.empty:
        return

    suffix = " / Partit" if (is_season and is_per_game) else (" (Temporada)" if is_season else "")
    x_title = f"Accions Defensives: Defleccions + REC + TAP{suffix}"
    y_title = f"Minuts Jugats{suffix}"

    st.markdown(f"##### Activitat Defensiva vs Minuts i Faltes Comeses{suffix}")
    st.caption("Mida de la bombolla = **Faltes comeses** (més petita a la dreta = defensa més neta) · Línies discontínues = mitjana de l'equip")

    max_x = max(float(df_chart["Accions Defensives"].max()) * 1.12, 5.0)
    max_y = max(float(df_chart["Minuts"].max()) * 1.18, 10.0)
    max_f = max(float(df_chart["Faltes"].max()), 5.0)

    # Evitar superposició d'etiquetes
    df_chart = df_chart.sort_values("Accions Defensives").reset_index(drop=True)
    placed_labels = []
    y_texts = []
    for _, row in df_chart.iterrows():
        cx, cy = row["Accions Defensives"], row["Minuts"]
        chosen_yt = cy + max_y * 0.045
        for off in [0.045, -0.055, 0.085, -0.095]:
            cand_yt = cy + max_y * off
            if cand_yt < max_y * 0.02:
                continue
            conflict = any(
                abs(cx - lx) < max_x * 0.09 and abs(cand_yt - ly) < max_y * 0.06
                for lx, ly in placed_labels
            )
            if not conflict:
                chosen_yt = cand_yt
                break
        y_texts.append(chosen_yt)
        placed_labels.append((cx, chosen_yt))
    df_chart["y_text"] = y_texts

    avg_x = float(df_chart["Accions Defensives"].mean())
    avg_y = float(df_chart["Minuts"].mean())

    base = alt.Chart(df_chart)

    rule_x = alt.Chart(pd.DataFrame({"x": [avg_x]})).mark_rule(
        strokeDash=[4, 4], color="#adb5bd", strokeWidth=1.5
    ).encode(x="x:Q")

    rule_y = alt.Chart(pd.DataFrame({"y": [avg_y]})).mark_rule(
        strokeDash=[4, 4], color="#adb5bd", strokeWidth=1.5
    ).encode(y="y:Q")

    points = base.mark_circle(
        color="#d00000",
        opacity=0.68,
        stroke="#800000",
        strokeWidth=1.5,
    ).encode(
        x=alt.X("Accions Defensives:Q", title=x_title, scale=alt.Scale(domain=[0, max_x], nice=True)),
        y=alt.Y("Minuts:Q", title=y_title, scale=alt.Scale(domain=[0, max_y], nice=True)),
        size=alt.Size(
            "Faltes:Q",
            title="Faltes",
            scale=alt.Scale(range=[80, 1100], domain=[0, max_f]),
            legend=alt.Legend(orient="right"),
        ),
        tooltip=[
            alt.Tooltip("Jugador:N", title="Jugador"),
            alt.Tooltip("Accions Defensives:Q", title="Accions Def. Totals", format=".1f"),
            alt.Tooltip("Defleccions:Q", title="• Defleccions", format=".1f"),
            alt.Tooltip("Recuperacions:Q", title="• Recuperacions (REC)", format=".1f"),
            alt.Tooltip("Taps:Q", title="• Taps (TAP)", format=".1f"),
            alt.Tooltip("Minuts:Q", title="Minuts", format=".1f"),
            alt.Tooltip("Faltes:Q", title="Faltes Comeses", format=".1f"),
            alt.Tooltip("Accions / 40m:Q", title="Ritme Accions / 40m", format=".1f"),
            alt.Tooltip("Faltes / 40m:Q", title="Ritme Faltes / 40m", format=".1f"),
        ],
    )

    text = base.mark_text(
        align="center",
        baseline="middle",
        fontSize=11,
        fontWeight="bold",
        color="#212529",
    ).encode(
        x="Accions Defensives:Q",
        y="y_text:Q",
        text="Etiqueta:N",
    )

    chart = (rule_x + rule_y + points + text).properties(
        height=480,
        padding={"top": 18, "right": 12},
    )
    st.altair_chart(chart, use_container_width=True)

def render_rebound_impact_chart(box_or_agg, df_reb, is_season=False, is_per_game=False):
    """Gràfic de bombolles de rebot: RO/Min (X) vs RD/Min (Y), tamany = Pts 2a Oportunitat."""
    if box_or_agg is None or box_or_agg.empty or df_reb is None or df_reb.empty:
        return

    def _norm_txt(t):
        return "".join(
            c for c in unicodedata.normalize("NFD", str(t))
            if unicodedata.category(c) != "Mn"
        ).lower().strip()

    def _clean_dorsal(val):
        digits = re.sub(r"[^\d]", "", str(val))
        return str(int(digits)) if digits else ""

    # 1. Mapa de dades de segona oportunitat i OREB% des de df_reb
    reb_by_num = {}
    reb_by_name = {}
    for _, r in df_reb.iterrows():
        info = {
            "oreb_pct": float(pd.to_numeric(str(r.get("OREB%", 0.0)).replace("%", "").strip(), errors="coerce") or 0.0),
            "pts_2a": float(pd.to_numeric(r.get("Pts 2a Op.", 0.0), errors="coerce") or 0.0),
            "op2_ai": str(r.get("2a Op. (A/I)", "0/0")).replace("\u00a0", "").strip(),
        }
        k_num = _clean_dorsal(r.get("#", ""))
        k_name = _norm_txt(r.get("Jugador", ""))
        if k_num:
            reb_by_num[k_num] = info
        if k_name:
            reb_by_name[k_name] = info

    # 2. Construir dades exactes per minut des de box_or_agg
    chart_rows = []
    for _, r in box_or_agg.iterrows():
        p_num = str(r["Player"]).replace("#", "").strip()
        p_num_key = _clean_dorsal(p_num)
        p_name = str(r["Name"]).strip()

        if is_season:
            pj = max(float(r.get("PJ", 1.0)), 1.0)
            raw_min = float(pd.to_numeric(r.get("MIN_TOT", 0.0), errors="coerce") or 0.0)
            raw_ro = float(pd.to_numeric(r.get("REB_O", 0.0), errors="coerce") or 0.0)
            raw_rd = float(pd.to_numeric(r.get("REB_D", 0.0), errors="coerce") or 0.0)
            mins_disp = (raw_min / pj) if is_per_game else raw_min
            ro_disp = (raw_ro / pj) if is_per_game else raw_ro
            rd_disp = (raw_rd / pj) if is_per_game else raw_rd
        else:
            raw_min = parse_min_to_float(r.get("MIN", 0.0))
            raw_ro = float(pd.to_numeric(r.get("Off Reb", 0.0), errors="coerce") or 0.0)
            raw_rd = float(pd.to_numeric(r.get("Def Reb", 0.0), errors="coerce") or 0.0)
            mins_disp = raw_min
            ro_disp = raw_ro
            rd_disp = raw_rd

        if raw_min <= 0:
            continue

        ro_min = raw_ro / raw_min
        rd_min = raw_rd / raw_min
        reb_min = ro_min + rd_min

        extra = reb_by_num.get(p_num_key, reb_by_name.get(_norm_txt(p_name), {}))
        pts_2a = extra.get("pts_2a", 0.0)
        oreb_pct = extra.get("oreb_pct", 0.0)
        op2_ai = extra.get("op2_ai", "0/0")

        parts_n = p_name.split()
        short_n = f"#{p_num} {parts_n[-1]}" if len(parts_n) >= 2 else f"#{p_num} {p_name}"

        # IMPORTANT: Cap punt (.) als noms de columnes d'Altair/Vega-Lite!
        chart_rows.append({
            "Etiqueta": short_n,
            "Jugador": f"#{p_num} {p_name}",
            "RO/Min": round(ro_min, 3),
            "RD/Min": round(rd_min, 3),
            "REB/Min": round(reb_min, 2),
            "Pts 2a Op": round(pts_2a, 1),
            "2a Op (A/I)": op2_ai,
            "REB_O": round(ro_disp, 1),
            "REB_D": round(rd_disp, 1),
            "OREB%": round(oreb_pct, 1),
            "Minuts": round(mins_disp, 1),
        })

    df_chart = pd.DataFrame(chart_rows)
    if df_chart.empty:
        return

    suffix = " / Partit" if (is_season and is_per_game) else (" (Temporada)" if is_season else "")

    st.markdown(f"##### Rebot per Minut (Ofensiu vs Defensiu) i Punts 2a Oportunitat{suffix}")
    st.caption("Eix X = **RO/Min** · Eix Y = **RD/Min** · Mida bombolla = **Punts 2a Oportunitat** · Línies discontínues = mitjana de l'equip")

    max_x = max(float(df_chart["RO/Min"].max()) * 1.15, 0.05)
    max_y = max(float(df_chart["RD/Min"].max()) * 1.18, 0.05)
    max_pts2a = max(float(df_chart["Pts 2a Op"].max()), 2.0)

    # Evitar superposició d'etiquetes i que trepitgin l'eix Y a l'esquerra
    df_chart = df_chart.sort_values("RO/Min").reset_index(drop=True)
    placed_labels = []
    x_texts = []
    y_texts = []
    for _, row in df_chart.iterrows():
        cx, cy = row["RO/Min"], row["RD/Min"]
        tx = max(cx, max_x * 0.05)  # Evita que els de 0.00 surtin fora per l'esquerra
        chosen_yt = cy + max_y * 0.045
        for off in [0.045, -0.055, 0.085, -0.095]:
            cand_yt = cy + max_y * off
            if cand_yt < max_y * 0.02:
                continue
            conflict = any(
                abs(tx - lx) < max_x * 0.09 and abs(cand_yt - ly) < max_y * 0.06
                for lx, ly in placed_labels
            )
            if not conflict:
                chosen_yt = cand_yt
                break
        x_texts.append(tx)
        y_texts.append(chosen_yt)
        placed_labels.append((tx, chosen_yt))
    df_chart["x_text"] = x_texts
    df_chart["y_text"] = y_texts

    avg_x = float(df_chart["RO/Min"].mean())
    avg_y = float(df_chart["RD/Min"].mean())

    base = alt.Chart(df_chart)

    rule_x = alt.Chart(pd.DataFrame({"x": [avg_x]})).mark_rule(
        strokeDash=[4, 4], color="#adb5bd", strokeWidth=1.5
    ).encode(x="x:Q")

    rule_y = alt.Chart(pd.DataFrame({"y": [avg_y]})).mark_rule(
        strokeDash=[4, 4], color="#adb5bd", strokeWidth=1.5
    ).encode(y="y:Q")

    points = base.mark_circle(
        color="#d00000",
        opacity=0.68,
        stroke="#800000",
        strokeWidth=1.5,
    ).encode(
        x=alt.X("RO/Min:Q", title="Rebots Ofensius per Minut (RO/Min)", scale=alt.Scale(domain=[0, max_x], nice=True), axis=alt.Axis(format=".2f", tickMinStep=0.01)),
        y=alt.Y("RD/Min:Q", title="Rebots Defensius per Minut (RD/Min)", scale=alt.Scale(domain=[0, max_y], nice=True), axis=alt.Axis(format=".2f", tickMinStep=0.01)),
        size=alt.Size(
            "Pts 2a Op:Q",
            title=f"Pts 2a Op.{suffix}",
            scale=alt.Scale(range=[80, 1100], domain=[0, max_pts2a]),
            legend=alt.Legend(orient="right"),
        ),
        tooltip=[
            alt.Tooltip("Jugador:N", title="Jugador"),
            alt.Tooltip("RO/Min:Q", title="RO / Minut", format=".2f"),
            alt.Tooltip("RD/Min:Q", title="RD / Minut", format=".2f"),
            alt.Tooltip("REB/Min:Q", title="Total REB / Minut", format=".2f"),
            alt.Tooltip("Pts 2a Op:Q", title="Punts 2a Oportunitat", format=".1f"),
            alt.Tooltip("2a Op (A/I):N", title="2a Op. (A/I)"),
            alt.Tooltip("REB_O:Q", title="Rebots Ofensius", format=".1f"),
            alt.Tooltip("REB_D:Q", title="Rebots Defensius", format=".1f"),
            alt.Tooltip("OREB%:Q", title="OREB (%)", format=".1f"),
            alt.Tooltip("Minuts:Q", title="Minuts", format=".1f"),
        ],
    )

    text = base.mark_text(
        align="center",
        baseline="middle",
        fontSize=11,
        fontWeight="bold",
        color="#212529",
    ).encode(
        x="x_text:Q",
        y="y_text:Q",
        text="Etiqueta:N",
    )

    chart = (rule_x + rule_y + points + text).properties(
        height=480,
        padding={"top": 18, "right": 12},
    )
    st.altair_chart(chart, use_container_width=True)

def render_four_factors_radar(df_4f, box_or_agg, key_prefix="single", is_season=False, is_per_game=False):
    """Dibuixa un Radar normalitzat (0-100) dels 4 Factors + USG% comparant fins a 2 jugadors i la mitjana de l'equip."""
    if df_4f is None or df_4f.empty:
        return

    def _norm_txt(t):
        return "".join(
            c for c in unicodedata.normalize("NFD", str(t))
            if unicodedata.category(c) != "Mn"
        ).lower().strip()

    def _clean_dorsal(val):
        digits = re.sub(r"[^\d]", "", str(val))
        return str(int(digits)) if digits else ""

    def _to_float(val):
        return float(pd.to_numeric(str(val).replace("%", "").replace(",", ".").strip(), errors="coerce") or 0.0)

    def _norm_score(val, vmin, vmax, invert=False):
        ratio = (val - vmin) / (vmax - vmin) if vmax != vmin else 0.5
        if invert:
            ratio = 1.0 - ratio
        return round(max(0.0, min(100.0, ratio * 100.0)), 1)

    # 1. Mapa de minuts des de box_or_agg
    mins_by_num, mins_by_name = {}, {}
    if box_or_agg is not None and not box_or_agg.empty:
        for _, r in box_or_agg.iterrows():
            k_num = _clean_dorsal(r["Player"])
            k_name = _norm_txt(r["Name"])
            if is_season:
                pj = max(float(r.get("PJ", 1.0)), 1.0)
                raw_m = float(pd.to_numeric(r.get("MIN_TOT", 0.0), errors="coerce") or 0.0)
                m_val = (raw_m / pj) if is_per_game else raw_m
            else:
                m_val = parse_min_to_float(r.get("MIN", 0.0))
            if k_num: mins_by_num[k_num] = m_val
            if k_name: mins_by_name[k_name] = m_val

    # 2. Extreure mètriques reals de df_4f
    players_data = {}
    for _, r in df_4f.iterrows():
        p_num = str(r.get("#", "")).replace("#", "").strip()
        p_name = str(r.get("Jugador", "")).strip()
        label = f"#{p_num} {p_name}" if p_num else p_name
        mins = mins_by_num.get(_clean_dorsal(p_num), mins_by_name.get(_norm_txt(p_name), 0.0))

        players_data[label] = {
            "mins": mins,
            "efg": _to_float(r.get("1. eFG% (Tir)", 0.0)),
            "tov": _to_float(r.get("2. TOV% (Pèrdues)", 0.0)),
            "oreb": _to_float(r.get("3. OREB% (Rebot)", 0.0)),
            "ftr": _to_float(r.get("4. FT Rate (TL)", 0.0)),
            "usg": _to_float(r.get("USG%", 0.0)),
        }

    if not players_data:
        return

    player_labels = sorted(players_data.keys(), key=lambda x: int(_clean_dorsal(x.split()[0]) or 999))

    # Mitjana de l'equip sobre els jugadors mostrats
    avg_vals = {
        k: sum(p[k] for p in players_data.values()) / len(players_data)
        for k in ["efg", "tov", "oreb", "ftr", "usg"]
    }

    st.markdown("##### Perfil Radar dels 4 Factors + Ús (Normalitzat 0–100)")
    st.caption("Escala fixa de rendiment (com més a fora, millor; **Cura Pilota** inverteix les pèrdues). Línia discontínua = mitjana de l'equip.")

    c_sel1, c_sel2 = st.columns(2)
    with c_sel1:
        p1_sel = st.selectbox("Jugador Principal:", options=player_labels, index=0, key=f"{key_prefix}_radar_p1")
    with c_sel2:
        p2_opts = ["Cap (només vs Mitjana Equip)"] + [p for p in player_labels if p != p1_sel]
        p2_sel = st.selectbox("Comparar amb (opcional):", options=p2_opts, index=0, key=f"{key_prefix}_radar_p2")

    # Configuració dels 5 eixos (amb benchmarks reals)
    axes_cfg = [
        ("Tir (eFG%)", "efg", 25.0, 70.0, False, "{:.1f}%"),
        ("Cura Pilota", "tov", 0.0, 30.0, True, "{:.1f}% TOV"),
        ("Rebot Of. (OREB%)", "oreb", 0.0, 16.0, False, "{:.1f}%"),
        ("Tirs Lliures (FTR)", "ftr", 0.0, 0.45, False, "{:.2f}"),
        ("Protagonisme (USG%)", "usg", 5.0, 32.0, False, "{:.1f}%"),
    ]
    n_axes = len(axes_cfg)
    angles = [math.pi / 2.0 - k * (2.0 * math.pi / n_axes) for k in range(n_axes)]

    def _build_poly_df(vals_dict, series_name):
        pts = []
        for k, (ax_name, key, vmin, vmax, inv, fmt) in enumerate(axes_cfg):
            raw_v = vals_dict[key]
            score = _norm_score(raw_v, vmin, vmax, invert=inv)
            pts.append({
                "Eix": ax_name,
                "Valor Real": fmt.format(raw_v),
                "Puntuació (0-100)": score,
                "Sèrie": series_name,
                "order": k,
                "x": score * math.cos(angles[k]),
                "y": score * math.sin(angles[k]),
            })
        # Tanquem el polígon repetint el primer punt
        p0 = dict(pts[0])
        p0["order"] = n_axes
        pts.append(p0)
        return pd.DataFrame(pts)

    # Graella de fons (anells 25, 50, 75, 100 i radis)
    ring_rows = []
    for r_val in [25, 50, 75, 100]:
        for k in range(n_axes + 1):
            ang = angles[k % n_axes]
            ring_rows.append({"ring": f"r{r_val}", "order": k, "x": r_val * math.cos(ang), "y": r_val * math.sin(ang)})
    df_rings = pd.DataFrame(ring_rows)

    spoke_rows = []
    label_rows = []
    for k, (ax_name, _, _, _, _, _) in enumerate(axes_cfg):
        ang = angles[k]
        spoke_rows.append({"axis": ax_name, "order": 0, "x": 0.0, "y": 0.0})
        spoke_rows.append({"axis": ax_name, "order": 1, "x": 100.0 * math.cos(ang), "y": 100.0 * math.sin(ang)})
        label_rows.append({"Eix": ax_name, "x": 124.0 * math.cos(ang), "y": 115.0 * math.sin(ang)})

    df_spokes = pd.DataFrame(spoke_rows)
    df_labels = pd.DataFrame(label_rows)

    layer_rings = alt.Chart(df_rings).mark_line(color="#dee2e6", strokeWidth=1).encode(
        x=alt.X("x:Q", scale=alt.Scale(domain=[-155, 155]), axis=None),
        y=alt.Y("y:Q", scale=alt.Scale(domain=[-135, 135]), axis=None),
        detail="ring:N",
        order="order:Q",
    )
    layer_spokes = alt.Chart(df_spokes).mark_line(color="#dee2e6", strokeWidth=1).encode(
        x="x:Q", y="y:Q", detail="axis:N", order="order:Q"
    )
    layer_labels = alt.Chart(df_labels).mark_text(
        fontSize=11, fontWeight="bold", color="#495057", align="center", baseline="middle"
    ).encode(x="x:Q", y="y:Q", text="Eix:N")

    # Mitjana de l'equip (discontínua grisa)
    df_avg = _build_poly_df(avg_vals, "Mitjana Equip")
    layer_avg = alt.Chart(df_avg).mark_line(
        color="#6c757d", strokeDash=[5, 4], strokeWidth=2
    ).encode(x="x:Q", y="y:Q", order="order:Q")

    # Jugador 1 (Vermell Argentona)
    df_p1 = _build_poly_df(players_data[p1_sel], p1_sel)
    layer_p1_poly = alt.Chart(df_p1).mark_line(
        color="#d00000", fill="#d00000", fillOpacity=0.22, strokeWidth=2.5
    ).encode(x="x:Q", y="y:Q", order="order:Q")
    layer_p1_pts = alt.Chart(df_p1.iloc[:-1]).mark_circle(color="#d00000", size=85).encode(
        x="x:Q", y="y:Q",
        tooltip=[
            alt.Tooltip("Sèrie:N", title="Jugador"),
            alt.Tooltip("Eix:N", title="Factor"),
            alt.Tooltip("Valor Real:N", title="Dada Real"),
            alt.Tooltip("Puntuació (0-100):Q", title="Nivell (0-100)", format=".0f"),
        ],
    )

    radar_chart = layer_rings + layer_spokes + layer_labels + layer_avg + layer_p1_poly + layer_p1_pts

    # Jugador 2 opcional (Blau)
    if p2_sel != "Cap (només vs Mitjana Equip)":
        df_p2 = _build_poly_df(players_data[p2_sel], p2_sel)
        layer_p2_poly = alt.Chart(df_p2).mark_line(
            color="#0077b6", fill="#0077b6", fillOpacity=0.14, strokeWidth=2.5
        ).encode(x="x:Q", y="y:Q", order="order:Q")
        layer_p2_pts = alt.Chart(df_p2.iloc[:-1]).mark_circle(color="#0077b6", size=85).encode(
            x="x:Q", y="y:Q",
            tooltip=[
                alt.Tooltip("Sèrie:N", title="Jugador"),
                alt.Tooltip("Eix:N", title="Factor"),
                alt.Tooltip("Valor Real:N", title="Dada Real"),
                alt.Tooltip("Puntuació (0-100):Q", title="Nivell (0-100)", format=".0f"),
            ],
        )
        radar_chart = radar_chart + layer_p2_poly + layer_p2_pts

    col_rad, col_tbl = st.columns([1.25, 1], vertical_alignment="center")
    with col_rad:
        st.altair_chart(
            radar_chart.properties(width=460, height=420).configure_view(strokeWidth=0),
            use_container_width=False,
        )

    with col_tbl:
        min_suf = "min/p" if (is_season and is_per_game) else "min"
        comp_rows = [
            {"Mètrica": "Minuts", p1_sel: f"{players_data[p1_sel]['mins']:.1f} {min_suf}", "Mitjana Equip": f"{sum(p['mins'] for p in players_data.values())/len(players_data):.1f} {min_suf}"},
            {"Mètrica": "1. Tir (eFG%)", p1_sel: f"{players_data[p1_sel]['efg']:.1f}%", "Mitjana Equip": f"{avg_vals['efg']:.1f}%"},
            {"Mètrica": "2. Pèrdues (TOV%)", p1_sel: f"{players_data[p1_sel]['tov']:.1f}%", "Mitjana Equip": f"{avg_vals['tov']:.1f}%"},
            {"Mètrica": "3. Rebot Of. (OREB%)", p1_sel: f"{players_data[p1_sel]['oreb']:.1f}%", "Mitjana Equip": f"{avg_vals['oreb']:.1f}%"},
            {"Mètrica": "4. Tirs Lliures (FTR)", p1_sel: f"{players_data[p1_sel]['ftr']:.2f}", "Mitjana Equip": f"{avg_vals['ftr']:.2f}"},
            {"Mètrica": "5. Ús / Rol (USG%)", p1_sel: f"{players_data[p1_sel]['usg']:.1f}%", "Mitjana Equip": f"{avg_vals['usg']:.1f}%"},
        ]
        if p2_sel != "Cap (només vs Mitjana Equip)":
            d2 = players_data[p2_sel]
            comp_rows[0][p2_sel] = f"{d2['mins']:.1f} {min_suf}"
            comp_rows[1][p2_sel] = f"{d2['efg']:.1f}%"
            comp_rows[2][p2_sel] = f"{d2['tov']:.1f}%"
            comp_rows[3][p2_sel] = f"{d2['oreb']:.1f}%"
            comp_rows[4][p2_sel] = f"{d2['ftr']:.2f}"
            comp_rows[5][p2_sel] = f"{d2['usg']:.1f}%"

        st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)

def render_shooting_zones_charts(box_or_agg, key_prefix="single", is_season=False, is_per_game=False):
    """Dos gràfics paral·lels per jugador: Volum de tirs per zona i Eficiència (PPS + %)."""
    if box_or_agg is None or box_or_agg.empty:
        return

    def _clean_dorsal(val):
        digits = re.sub(r"[^\d]", "", str(val))
        return str(int(digits)) if digits else ""

    # Noms de columnes segons si ve de g_box (single) o p_agg (season)
    if is_season:
        zones_cfg = [
            ("Aro (Rim)", "RIM_M", "RIM_A", 2),
            ("Pintura (Paint)", "PAINT_M", "PAINT_A", 2),
            ("Mitja Distància (MR)", "MR_M", "MR_A", 2),
            ("Triple Cantonada (C3)", "C3_M", "C3_A", 3),
            ("Triple Frontal (ATB3)", "ATB3_M", "ATB3_A", 3),
        ]
    else:
        zones_cfg = [
            ("Aro (Rim)", "RIM(M)", "RIM(A)", 2),
            ("Pintura (Paint)", "PAINT(M)", "PAINT(A)", 2),
            ("Mitja Distància (MR)", "MR(M)", "MR(A)", 2),
            ("Triple Cantonada (C3)", "C3(M)", "C3(A)", 3),
            ("Triple Frontal (ATB3)", "ATB3(M)", "ATB3(A)", 3),
        ]

    # 1. Recopilem dades de tots els jugadors actius per calcular també les mitjanes de l'equip
    players_zones = {}
    zone_team_m = {z[0]: 0.0 for z in zones_cfg}
    zone_team_a = {z[0]: 0.0 for z in zones_cfg}
    zone_avg_att_per_player = {z[0]: [] for z in zones_cfg}

    for _, r in box_or_agg.iterrows():
        p_num = str(r["Player"]).replace("#", "").strip()
        p_name = str(r["Name"]).strip()
        mins = float(pd.to_numeric(r.get("MIN_TOT", 0.0), errors="coerce") or 0.0) if is_season else parse_min_to_float(r.get("MIN", 0.0))
        if mins <= 0:
            continue

        pj = max(float(r.get("PJ", 1.0)), 1.0) if is_season else 1.0
        div = pj if (is_season and is_per_game) else 1.0
        label = f"#{p_num} {p_name}"

        p_dict = {}
        for z_name, col_m, col_a, pts_val in zones_cfg:
            m_raw = float(pd.to_numeric(r.get(col_m, 0.0), errors="coerce") or 0.0)
            a_raw = float(pd.to_numeric(r.get(col_a, 0.0), errors="coerce") or 0.0)
            zone_team_m[z_name] += m_raw
            zone_team_a[z_name] += a_raw
            zone_avg_att_per_player[z_name].append(a_raw / div)
            p_dict[z_name] = {"m": m_raw / div, "a": a_raw / div, "m_tot": m_raw, "a_tot": a_raw, "pts_val": pts_val}

        players_zones[label] = {"zones": p_dict, "mins": mins / div, "pj": pj}

    if not players_zones:
        return

    # Mitjana global PPS de l'equip i per zona
    tot_team_pts = sum(zone_team_m[z[0]] * z[3] for z in zones_cfg)
    tot_team_att = sum(zone_team_a[z[0]] for z in zones_cfg)
    team_avg_pps = (tot_team_pts / tot_team_att) if tot_team_att > 0 else 1.0

    player_labels = sorted(players_zones.keys(), key=lambda x: int(_clean_dorsal(x.split()[0]) or 999))

    st.markdown("##### Perfil de Tir per Zones (Volum i Eficiència PPS)")
    col_sel, _ = st.columns([1.4, 1.6])
    with col_sel:
        sel_p = st.selectbox("Selecciona el Jugador per analitzar el seu mapa de tir:", options=player_labels, key=f"{key_prefix}_zones_player")

    p_info = players_zones[sel_p]
    p_tot_att = sum(v["a"] for v in p_info["zones"].values())
    unit_lbl = "tirs/p" if (is_season and is_per_game) else "tirs"
    suffix = " / Partit" if (is_season and is_per_game) else (" (Temporada)" if is_season else "")

    rows_chart = []
    for z_name, _, _, pts_val in zones_cfg:
        zd = p_info["zones"][z_name]
        a = zd["a"]
        m = zd["m"]
        a_tot = zd["a_tot"]
        m_tot = zd["m_tot"]

        pct = (m_tot / a_tot * 100.0) if a_tot > 0 else 0.0
        pps = ((m_tot * pts_val) / a_tot) if a_tot > 0 else 0.0
        pct_vol = (a / p_tot_att * 100.0) if p_tot_att > 0 else 0.0

        team_z_att_avg = sum(zone_avg_att_per_player[z_name]) / len(zone_avg_att_per_player[z_name])
        team_z_pps = ((zone_team_m[z_name] * pts_val) / zone_team_a[z_name]) if zone_team_a[z_name] > 0 else team_avg_pps

        # Textos nets sobre les barres
        if is_season and is_per_game:
            txt_vol = f"{a:.1f} {unit_lbl} ({pct_vol:.0f}%)" if a > 0 else "0.0 tirs/p"
        else:
            txt_vol = f"{int(round(a))} {unit_lbl} ({pct_vol:.0f}%)" if a > 0 else "0 tirs"

        frac_str = f"{int(round(m_tot))}/{int(round(a_tot))}"
        txt_pps = f"{pps:.2f} PPS ({pct:.0f}% · {frac_str})" if a_tot > 0 else "0/0 (Sense tirs)"

        # Colors coherents amb l'app: Volum (intensitat vermella) i Eficiència (Vermell bo / Blau dolent)
        if a <= 0:
            col_vol = "#e9ecef"
        elif pct_vol >= 28.0:
            col_vol = "#d00000"
        elif pct_vol >= 15.0:
            col_vol = "#e63946"
        else:
            col_vol = "#f28482"

        if a_tot <= 0:
            col_eff = "#e9ecef"
        elif pps >= max(team_avg_pps + 0.08, 1.05):
            col_eff = "#d00000"
        elif pps <= max(team_avg_pps - 0.12, 0.80):
            col_eff = "#0077b6"
        else:
            col_eff = "#6c757d"

        rows_chart.append({
            "Zona": z_name,
            "Intents": round(a, 2),
            "Mitjana_Equip": round(team_z_att_avg, 2),
            "Text_Vol": txt_vol,
            "PPS": round(pps, 2),
            "Pct": round(pct, 1),
            "Pct_Vol": round(pct_vol, 1),
            "Fraccio": frac_str,
            "Text_PPS": txt_pps,
            "PPS_Equip_Zona": round(team_z_pps, 2),
            "Color_Vol": col_vol,
            "Color_Eff": col_eff,
        })

    df_z = pd.DataFrame(rows_chart)
    zone_order = [z[0] for z in zones_cfg]

    max_vol_x = max(float(df_z["Intents"].max()), float(df_z["Mitjana_Equip"].max()), 3.0) * 1.42
    max_pps_x = max(float(df_z["PPS"].max()), team_avg_pps, 1.5) * 1.40

    col_left, col_right = st.columns(2, gap="medium")

    # GRÀFIC 1: VOLUM DE TIRS
    with col_left:
        st.caption(f"**Volum de Llançaments{suffix}** · Marca taronja = mitjana d'un jugador de l'equip")
        base_v = alt.Chart(df_z)
        bars_v = base_v.mark_bar(cornerRadiusEnd=4, height=26).encode(
            x=alt.X("Intents:Q", title=f"Intents ({unit_lbl})", scale=alt.Scale(domain=[0, max_vol_x], nice=True)),
            y=alt.Y("Zona:N", sort=zone_order, title=None),
            color=alt.Color("Color_Vol:N", scale=None),
            tooltip=[
                alt.Tooltip("Zona:N", title="Zona"),
                alt.Tooltip("Fraccio:N", title="Encerts / Intents (Totals)"),
                alt.Tooltip("Intents:Q", title=f"Volum ({unit_lbl})", format=".1f"),
                alt.Tooltip("Pct_Vol:Q", title="% dels seus tirs", format=".1f"),
                alt.Tooltip("Mitjana_Equip:Q", title="Mitjana Equip/Jugador", format=".1f"),
            ],
        )
        ticks_v = base_v.mark_tick(color="#f77f00", thickness=3, size=30).encode(
            x="Mitjana_Equip:Q",
            y=alt.Y("Zona:N", sort=zone_order),
        )
        text_v = base_v.mark_text(align="left", dx=6, fontSize=11, fontWeight="bold", color="#212529").encode(
            x="Intents:Q",
            y=alt.Y("Zona:N", sort=zone_order),
            text="Text_Vol:N",
        )
        st.altair_chart((bars_v + ticks_v + text_v).properties(height=290), use_container_width=True)

    # GRÀFIC 2: EFICIÈNCIA (PPS)
    with col_right:
        st.caption(f"**Eficiència de Tir (PPS)** · Línia taronja = mitjana equip ({team_avg_pps:.2f} PPS)")
        base_e = alt.Chart(df_z)
        bars_e = base_e.mark_bar(cornerRadiusEnd=4, height=26).encode(
            x=alt.X("PPS:Q", title="Punts per Llançament (PPS)", scale=alt.Scale(domain=[0, max_pps_x], nice=True)),
            y=alt.Y("Zona:N", sort=zone_order, title=None),
            color=alt.Color("Color_Eff:N", scale=None),
            tooltip=[
                alt.Tooltip("Zona:N", title="Zona"),
                alt.Tooltip("PPS:Q", title="PPS del Jugador", format=".2f"),
                alt.Tooltip("Pct:Q", title="% Encert", format=".1f"),
                alt.Tooltip("Fraccio:N", title="Encerts / Intents (Totals)"),
                alt.Tooltip("PPS_Equip_Zona:Q", title="PPS Equip en aquesta zona", format=".2f"),
            ],
        )
        rule_pps = alt.Chart(pd.DataFrame({"x": [team_avg_pps]})).mark_rule(
            strokeDash=[5, 4], color="#f77f00", strokeWidth=2
        ).encode(x="x:Q")
        text_e = base_e.mark_text(align="left", dx=6, fontSize=11, fontWeight="bold", color="#212529").encode(
            x="PPS:Q",
            y=alt.Y("Zona:N", sort=zone_order),
            text="Text_PPS:N",
        )
        st.altair_chart((bars_e + rule_pps + text_e).properties(height=290), use_container_width=True)
  
def render_context_impact_charts(box_or_agg, df_ctx, is_season=False, is_per_game=False):
    """Dos gràfics paral·lels per a tota la plantilla:
    1) Transició + 2a Oportunitat (Encerts i Fallades)
    2) Pèrdues Vives (LTO) vs Mortes (DTO)
    """
    if box_or_agg is None or box_or_agg.empty or df_ctx is None or df_ctx.empty:
        return

    def _norm_txt(t):
        return "".join(
            c for c in unicodedata.normalize("NFD", str(t))
            if unicodedata.category(c) != "Mn"
        ).lower().strip()

    def _clean_dorsal(val):
        digits = re.sub(r"[^\d]", "", str(val))
        return str(int(digits)) if digits else ""

    # 1. Mapa de minuts per filtrar inactius i calcular ràtios / 40m
    mins_by_num, mins_by_name = {}, {}
    for _, r in box_or_agg.iterrows():
        k_num = _clean_dorsal(r["Player"])
        k_name = _norm_txt(r["Name"])
        if is_season:
            pj = max(float(r.get("PJ", 1.0)), 1.0)
            raw_m = float(pd.to_numeric(r.get("MIN_TOT", 0.0), errors="coerce") or 0.0)
            m_val = (raw_m / pj) if is_per_game else raw_m
        else:
            m_val = parse_min_to_float(r.get("MIN", 0.0))
        if k_num: mins_by_num[k_num] = m_val
        if k_name: mins_by_name[k_name] = m_val

    # 2. Extreure dades de df_ctx (ja adaptat a Totals o Per Partit)
    bonus_summary = []
    bonus_long = []
    tov_summary = []
    tov_long = []

    per_col = "PER/P" if "PER/P" in df_ctx.columns else "PER Totals"
    lto_col = "LTO/P" if "LTO/P" in df_ctx.columns else ("Vives (LTO)" if "Vives (LTO)" in df_ctx.columns else None)
    dto_col = "DTO/P" if "DTO/P" in df_ctx.columns else ("Mortes (DTO)" if "Mortes (DTO)" in df_ctx.columns else None)

    for _, r in df_ctx.iterrows():
        p_num = str(r.get("#", "")).replace("#", "").strip()
        p_name = str(r.get("Jugador", "")).strip()
        mins = mins_by_num.get(_clean_dorsal(p_num), mins_by_name.get(_norm_txt(p_name), 0.0))
        if mins <= 0:
            continue

        parts_n = p_name.split()
        etiqueta = f"#{p_num} {parts_n[-1]}" if len(parts_n) >= 2 else f"#{p_num} {p_name}"
        full_name = f"#{p_num} {p_name}"

        # --- BLOC A: TRANSICIÓ + 2A OPORTUNITAT ---
        fb_m, fb_a = parse_fraction(r.get("Transició", "0/0"))
        ch2_m, ch2_a = parse_fraction(r.get("2a Oportunitat", "0/0"))

        tot_m = fb_m + ch2_m
        tot_a = fb_a + ch2_a
        tot_miss = max(0.0, tot_a - tot_m)
        pct_tot = (tot_m / tot_a * 100.0) if tot_a > 0 else 0.0

        if is_season and is_per_game:
            lbl_vol = f"{tot_m:.1f}/{tot_a:.1f} ({pct_tot:.0f}%)" if tot_a > 0 else "0.0/0.0"
        else:
            lbl_vol = f"{int(round(tot_m))}/{int(round(tot_a))} ({pct_tot:.0f}%)" if tot_a > 0 else "0/0"

        bonus_summary.append({
            "Etiqueta": etiqueta,
            "Jugador": full_name,
            "Total_Intents": round(tot_a, 2),
            "Encerts_Tot": round(tot_m, 2),
            "Pct_Total": round(pct_tot, 1),
            "Trans_Str": str(r.get("Transició", "0/0")),
            "Op2_Str": str(r.get("2a Oportunitat", "0/0")),
            "Label_Vol": lbl_vol,
        })

        for tipus, val, ord_s in [
            ("Transició (Encerts)", fb_m, 1),
            ("2a Oportunitat (Encerts)", ch2_m, 2),
            ("Fallades (Trans + 2a Op)", tot_miss, 3),
        ]:
            bonus_long.append({
                "Etiqueta": etiqueta,
                "Jugador": full_name,
                "Tipus": tipus,
                "Valor": round(val, 2),
                "Ordre_Stack": ord_s,
                "Trans_Str": str(r.get("Transició", "0/0")),
                "Op2_Str": str(r.get("2a Oportunitat", "0/0")),
                "Pct_Total": round(pct_tot, 1),
            })

        # --- BLOC B: PÈRDUES (VIVES vs MORTES) ---
        per_tot = float(pd.to_numeric(r.get(per_col, 0.0), errors="coerce") or 0.0)
        lto_val = float(pd.to_numeric(r.get(lto_col, 0.0), errors="coerce") or 0.0) if lto_col else 0.0
        dto_val = float(pd.to_numeric(r.get(dto_col, 0.0), errors="coerce") or 0.0) if dto_col else 0.0

        has_split = (lto_col is not None or dto_col is not None) and (lto_val + dto_val > 0 or per_tot == 0)
        bar_per_tot = (lto_val + dto_val) if has_split else per_tot
        pct_lto = (lto_val / bar_per_tot * 100.0) if (has_split and bar_per_tot > 0) else 0.0
        per_40 = (per_tot / mins) * 40.0 if mins > 0 else 0.0

        if is_season and is_per_game:
            lbl_per = f"{per_tot:.1f} ({lto_val:.1f} LTO)" if has_split else f"{per_tot:.1f}"
        else:
            lbl_per = f"{int(round(per_tot))} ({int(round(lto_val))} LTO)" if has_split else f"{int(round(per_tot))}"

        tov_summary.append({
            "Etiqueta": etiqueta,
            "Jugador": full_name,
            "Total_PER": round(bar_per_tot, 2),
            "LTO": round(lto_val, 1),
            "DTO": round(dto_val, 1),
            "Pct_Vives": round(pct_lto, 1),
            "PER_40m": round(per_40, 1),
            "Label_PER": lbl_per,
        })

        if has_split:
            for tipus, val, ord_s in [("Vives (LTO)", lto_val, 1), ("Mortes (DTO)", dto_val, 2)]:
                tov_long.append({
                    "Etiqueta": etiqueta,
                    "Jugador": full_name,
                    "Tipus": tipus,
                    "Valor": round(val, 2),
                    "Ordre_Stack": ord_s,
                    "Total_PER": round(bar_per_tot, 1),
                    "LTO": round(lto_val, 1),
                    "DTO": round(dto_val, 1),
                    "Pct_Vives": round(pct_lto, 1),
                    "PER_40m": round(per_40, 1),
                })
        else:
            tov_long.append({
                "Etiqueta": etiqueta,
                "Jugador": full_name,
                "Tipus": "Pèrdues Totals",
                "Valor": round(per_tot, 2),
                "Ordre_Stack": 1,
                "Total_PER": round(per_tot, 1),
                "LTO": 0.0,
                "DTO": 0.0,
                "Pct_Vives": 0.0,
                "PER_40m": round(per_40, 1),
            })

    if not bonus_summary:
        return

    df_bsum = pd.DataFrame(bonus_summary).sort_values(["Total_Intents", "Encerts_Tot"], ascending=[False, False])
    df_blong = pd.DataFrame(bonus_long)
    df_tsum = pd.DataFrame(tov_summary).sort_values(["Total_PER", "LTO"], ascending=[False, False])
    df_tlong = pd.DataFrame(tov_long)

    bonus_order = df_bsum["Etiqueta"].tolist()
    tov_order = df_tsum["Etiqueta"].tolist()

    suffix = " / Partit" if (is_season and is_per_game) else (" (Temporada)" if is_season else "")
    unit_tirs = "tirs/p" if (is_season and is_per_game) else "tirs"
    unit_per = "per/p" if (is_season and is_per_game) else "pèrdues"

    chart_h = max(280, len(bonus_order) * 30 + 60)
    col_l, col_r = st.columns(2, gap="medium")

    # GRÀFIC 1: TRANSICIÓ + 2A OPORTUNITAT
    with col_l:
        st.markdown(f"##### Avantatges: Transició + 2a Oportunitat{suffix}")
        st.caption("Transició (Encerts) · 2a Oportunitat (Encerts) · Fallades")

        max_bx = max(float(df_bsum["Total_Intents"].max()), 3.0) * 1.38
        bars_b = alt.Chart(df_blong).mark_bar(height=20).encode(
            x=alt.X("Valor:Q", title=f"Intents totals ({unit_tirs})", scale=alt.Scale(domain=[0, max_bx], nice=True)),
            y=alt.Y("Etiqueta:N", sort=bonus_order, title=None),
            color=alt.Color(
                "Tipus:N",
                scale=alt.Scale(
                    domain=["Transició (Encerts)", "2a Oportunitat (Encerts)", "Fallades (Trans + 2a Op)"],
                    range=["#d00000", "#f77f00", "#dee2e6"],
                ),
                legend=alt.Legend(orient="bottom", title=None),
            ),
            order=alt.Order("Ordre_Stack:Q", sort="ascending"),
            tooltip=[
                alt.Tooltip("Jugador:N", title="Jugador"),
                alt.Tooltip("Trans_Str:N", title="Transició (A/I)"),
                alt.Tooltip("Op2_Str:N", title="2a Oportunitat (A/I)"),
                alt.Tooltip("Pct_Total:Q", title="% Encert Conjunt", format=".1f"),
            ],
        )
        txt_b = alt.Chart(df_bsum).mark_text(align="left", dx=5, fontSize=11, fontWeight="bold", color="#212529").encode(
            x="Total_Intents:Q",
            y=alt.Y("Etiqueta:N", sort=bonus_order),
            text="Label_Vol:N",
        )
        st.altair_chart((bars_b + txt_b).properties(height=chart_h), use_container_width=True)

    # GRÀFIC 2: PÈRDUES VIVES (LTO) vs MORTES (DTO)
    with col_r:
        st.markdown(f"##### Qualitat de Pèrdues: Vives (LTO) vs Mortes (DTO){suffix}")
        avg_per = float(df_tsum["Total_PER"].mean())
        st.caption(f"Vives/LTO (donen contraatac) · Mortes/DTO · Línia = mitjana ({avg_per:.1f})")

        max_tx = max(float(df_tsum["Total_PER"].max()), 3.0) * 1.38
        has_any_split = "Vives (LTO)" in df_tlong["Tipus"].values
        t_dom = ["Vives (LTO)", "Mortes (DTO)"] if has_any_split else ["Pèrdues Totals"]
        t_rng = ["#0077b6", "#adb5bd"] if has_any_split else ["#0077b6"]

        bars_t = alt.Chart(df_tlong).mark_bar(height=20).encode(
            x=alt.X("Valor:Q", title=f"Total {unit_per}", scale=alt.Scale(domain=[0, max_tx], nice=True)),
            y=alt.Y("Etiqueta:N", sort=tov_order, title=None),
            color=alt.Color("Tipus:N", scale=alt.Scale(domain=t_dom, range=t_rng), legend=alt.Legend(orient="bottom", title=None)),
            order=alt.Order("Ordre_Stack:Q", sort="ascending"),
            tooltip=[
                alt.Tooltip("Jugador:N", title="Jugador"),
                alt.Tooltip("Total_PER:Q", title="Pèrdues Totals", format=".1f"),
                alt.Tooltip("LTO:Q", title="• Vives (LTO)", format=".1f"),
                alt.Tooltip("DTO:Q", title="• Mortes (DTO)", format=".1f"),
                alt.Tooltip("Pct_Vives:Q", title="% Pèrdues Vives", format=".1f"),
                alt.Tooltip("PER_40m:Q", title="Ritme Pèrdues / 40m", format=".1f"),
            ],
        )
        rule_t = alt.Chart(pd.DataFrame({"x": [avg_per]})).mark_rule(
            strokeDash=[4, 4], color="#495057", strokeWidth=1.5
        ).encode(x="x:Q")
        txt_t = alt.Chart(df_tsum).mark_text(align="left", dx=5, fontSize=11, fontWeight="bold", color="#212529").encode(
            x="Total_PER:Q",
            y=alt.Y("Etiqueta:N", sort=tov_order),
            text="Label_PER:N",
        )
        st.altair_chart((bars_t + rule_t + txt_t).properties(height=chart_h), use_container_width=True)
              
def render_on_off_dashboard(l_df, b_df, key_prefix="single"):
    """Panell On/Off basat en possessions reals amb comparativa del Global de l'Equip."""
    if l_df.empty:
        st.info("No hi ha dades de quintets disponibles per aquesta selecció.")
        return

    # 1. Llista de jugadors
    clean_b = b_df[~b_df["Player"].astype(str).str.lower().isin(["totals", "total", "opponent", "team", "equip"])].copy()
    grouped_p = clean_b.groupby(["Player", "Name"]).size().reset_index()

    player_options = []
    for _, r in grouped_p.iterrows():
        p_num = str(r["Player"]).replace("#", "").strip()
        p_name = str(r["Name"]).strip()
        player_options.append((f"#{p_num} {p_name}", p_num, p_name))

    def sort_p(item):
        try:
            return int(item[1])
        except Exception:
            return 999
    player_options.sort(key=sort_p)

    if not player_options:
        st.warning("No s'han trobat jugadors per analitzar.")
        return

    col_sel, _ = st.columns([1.5, 1])
    with col_sel:
        selected_p_tuple = st.selectbox(
            "Selecciona el Jugador per a l'anàlisi On / Off:",
            options=player_options,
            format_func=lambda x: x[0],
            key=f"{key_prefix}_player_select",
        )
    
    p_label, p_num, p_name = selected_p_tuple

    # 2. CÀLCUL DELS 3 ESTATS: ON, OFF I GLOBAL EQUIP
    is_on_mask = l_df.apply(lambda r: is_player_in_lineup(r, p_num, p_name), axis=1)
    df_on = l_df[is_on_mask].copy()
    df_off = l_df[~is_on_mask].copy()

    st_tot = aggregate_lineup_data(l_df)      # Global de tot l'equip
    st_on = aggregate_lineup_data(df_on)       # Amb el jugador
    st_off = aggregate_lineup_data(df_off)     # Sense el jugador

    # Possessions
    poss_on = st_on.get("poss", 0)
    poss_off = st_off.get("poss", 0)
    disp_on_poss = int(round(poss_on))
    disp_off_poss = int(round(poss_off))
    tot_poss = disp_on_poss + disp_off_poss
    pct_poss = (poss_on / tot_poss * 100.0) if tot_poss > 0 else 0.0

    # Mètriques ON vs OFF
    net_on = st_on.get("net_rtg", 0)
    net_off = st_off.get("net_rtg", 0)
    oer_on = st_on.get("oer", 0)
    oer_off = st_off.get("oer", 0)
    der_on = st_on.get("der", 0)
    der_off = st_off.get("der", 0)
    pm_on = st_on.get("plus_minus", 0)
    pm_off = st_off.get("plus_minus", 0)

    # Mètriques GLOBALS EQUIP
    net_tot = st_tot.get("net_rtg", 0)
    oer_tot = st_tot.get("oer", 0)
    der_tot = st_tot.get("der", 0)
    pm_tot = st_tot.get("plus_minus", 0)

    # 3. BANDA DE REFERÈNCIA GLOBAL DE L'EQUIP
    st.markdown(
        f"""
        <div style="background-color: #f8f9fa; border: 1px solid #dee2e6; border-left: 5px solid #d00000; border-radius: 8px; padding: 12px 18px; margin-bottom: 16px; display: flex; flex-wrap: wrap; gap: 20px; align-items: center; justify-content: space-between;">
            <span style="font-weight: 700; color: #212529;">Mitjana Global de l'Equip:</span>
            <span>Net Rating: <b style="color: {'#d00000' if net_tot >= 0 else '#0077b6'};">{net_tot:+.1f}</b></span>
            <span>Atac (OER): <b>{oer_tot:.1f}</b> pts/100</span>
            <span>Defensa (DER): <b>{der_tot:.1f}</b> pts/100</span>
            <span>Marcador +/-: <b style="color: {'#d00000' if pm_tot >= 0 else '#0077b6'};">{int(pm_tot):+d} pts</b></span>
            <span>Possessions Totals: <b>{tot_poss}</b></span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 4. TARGETES KPI DEL JUGADOR
    k1, k2, k3, k4, k5 = st.columns(5)
    
    k1.metric(
        "Possessions Jugades",
        f"{disp_on_poss} ON / {disp_off_poss} OFF",
        delta=f"Temps joc: {pct_poss:.0f}% del total",
        delta_color="off",
    )
    k2.metric(
        "Net Rating (Pts/100)",
        f"{net_on:+.1f}",
        delta=f"{net_on - net_off:+.1f} vs off",
    )
    k3.metric(
        "Eficiència Atac (OER)",
        f"{oer_on:.1f} pts",
        delta=f"{oer_on - oer_off:+.1f} pts/100 vs off",
    )
    der_diff = der_on - der_off
    k4.metric(
        "Eficiència Defensa (DER)",
        f"{der_on:.1f} pts",
        delta=f"{der_diff:+.1f} pts/100 vs off",
    )
    k5.metric(
        "Marcador +/- Real",
        f"{int(pm_on):+d} pts",
        delta=f"{int(pm_on - pm_off):+d} pts marge net",
    )

    st.markdown("---")

    # 5. TAULES COMPARATIVES: BALANÇ NET SEPARAT D'ATAC I DEFENSA
    st.subheader(f"Impacte On vs Off de {p_label}")

    # A) Mini-taula superior: Balanç Net Total (Híbrid Atac + Defensa)
    df_net = pd.DataFrame([
        {
            "Mètrica": "Net Rating (Pts/100)",
            "Amb Jugador (ON)": f"{st_on.get('net_rtg', 0):+.1f}",
            "Global Equip": f"{st_tot.get('net_rtg', 0):+.1f}",
            "Sense Jugador (OFF)": f"{st_off.get('net_rtg', 0):+.1f}",
            "Diferencial": f"{st_on.get('net_rtg', 0) - st_off.get('net_rtg', 0):+.1f}",
        },
        {
            "Mètrica": "Marcador +/- Real",
            "Amb Jugador (ON)": f"{int(pm_on):+d} pts",
            "Global Equip": f"{int(pm_tot):+d} pts",
            "Sense Jugador (OFF)": f"{int(pm_off):+d} pts",
            "Diferencial": f"{int(pm_on - pm_off):+d} pts",
        },
    ])
    st.dataframe(df_net, use_container_width=True, hide_index=True)
    st.markdown("<br>", unsafe_allow_html=True)

    # B) Dues columnes pures: Atac (esquerra) i Defensa (dreta)
    col_offense, col_defense = st.columns(2)

    with col_offense:
        st.markdown("#### Atac d'Argentona")
        df_offense = pd.DataFrame([
            {"Mètrica": "Eficiència Atac (OER)", "Amb Jugador (ON)": f"{st_on.get('oer', 0):.1f} pts", "Global Equip": f"{st_tot.get('oer', 0):.1f} pts", "Sense Jugador (OFF)": f"{st_off.get('oer', 0):.1f} pts", "Diferencial": f"{st_on.get('oer', 0) - st_off.get('oer', 0):+.1f}"},
            {"Mètrica": "1. Tir Efectiu (eFG%)", "Amb Jugador (ON)": f"{st_on.get('efg', 0):.1f}%", "Global Equip": f"{st_tot.get('efg', 0):.1f}%", "Sense Jugador (OFF)": f"{st_off.get('efg', 0):.1f}%", "Diferencial": f"{st_on.get('efg', 0) - st_off.get('efg', 0):+.1f}%"},
            {"Mètrica": "2. % Tir de 2 (2P%)", "Amb Jugador (ON)": f"{st_on.get('pct_2p', 0):.1f}% ({int(st_on.get('2pm',0))}/{int(st_on.get('2pa',0))})", "Global Equip": f"{st_tot.get('pct_2p', 0):.1f}% ({int(st_tot.get('2pm',0))}/{int(st_tot.get('2pa',0))})", "Sense Jugador (OFF)": f"{st_off.get('pct_2p', 0):.1f}% ({int(st_off.get('2pm',0))}/{int(st_off.get('2pa',0))})", "Diferencial": f"{st_on.get('pct_2p', 0) - st_off.get('pct_2p', 0):+.1f}%"},
            {"Mètrica": "3. % Triples (3P%)", "Amb Jugador (ON)": f"{st_on.get('pct_3p', 0):.1f}% ({int(st_on.get('3pm',0))}/{int(st_on.get('3pa',0))})", "Global Equip": f"{st_tot.get('pct_3p', 0):.1f}% ({int(st_tot.get('3pm',0))}/{int(st_tot.get('3pa',0))})", "Sense Jugador (OFF)": f"{st_off.get('pct_3p', 0):.1f}% ({int(st_off.get('3pm',0))}/{int(st_off.get('3pa',0))})", "Diferencial": f"{st_on.get('pct_3p', 0) - st_off.get('pct_3p', 0):+.1f}%"},
            {"Mètrica": "4. Ràtio de Triples (3PAr)", "Amb Jugador (ON)": f"{st_on.get('3par', 0):.1f}%", "Global Equip": f"{st_tot.get('3par', 0):.1f}%", "Sense Jugador (OFF)": f"{st_off.get('3par', 0):.1f}%", "Diferencial": f"{st_on.get('3par', 0) - st_off.get('3par', 0):+.1f}%"},
            {"Mètrica": "% Rebot Ofensiu (OREB%)", "Amb Jugador (ON)": f"{st_on.get('oreb_pct', 0):.1f}%", "Global Equip": f"{st_tot.get('oreb_pct', 0):.1f}%", "Sense Jugador (OFF)": f"{st_off.get('oreb_pct', 0):.1f}%", "Diferencial": f"{st_on.get('oreb_pct', 0) - st_off.get('oreb_pct', 0):+.1f}%"},
            {"Mètrica": "Ràtio de Pèrdues (TOV%)", "Amb Jugador (ON)": f"{st_on.get('tov_pct', 0):.1f}%", "Global Equip": f"{st_tot.get('tov_pct', 0):.1f}%", "Sense Jugador (OFF)": f"{st_off.get('tov_pct', 0):.1f}%", "Diferencial": f"{st_on.get('tov_pct', 0) - st_off.get('tov_pct', 0):+.1f}%"},
            {"Mètrica": "Freqüència TL (FT Rate)", "Amb Jugador (ON)": f"{st_on.get('ft_rate', 0):.2f}", "Global Equip": f"{st_tot.get('ft_rate', 0):.2f}", "Sense Jugador (OFF)": f"{st_off.get('ft_rate', 0):.2f}", "Diferencial": f"{st_on.get('ft_rate', 0) - st_off.get('ft_rate', 0):+.2f}"},
        ])
        st.dataframe(df_offense, use_container_width=True, hide_index=True)

    with col_defense:
        st.markdown("#### Defensa (Rivals)")
        df_defense = pd.DataFrame([
            {"Mètrica": "Eficiència Defensa (DER)", "Amb Jugador (ON)": f"{st_on.get('der', 0):.1f} pts", "Global Equip": f"{st_tot.get('der', 0):.1f} pts", "Sense Jugador (OFF)": f"{st_off.get('der', 0):.1f} pts", "Diferencial": f"{st_on.get('der', 0) - st_off.get('der', 0):+.1f}"},
            {"Mètrica": "1. Tir Efectiu Rival (eFG%)", "Amb Jugador (ON)": f"{st_on.get('opp_efg', 0):.1f}%", "Global Equip": f"{st_tot.get('opp_efg', 0):.1f}%", "Sense Jugador (OFF)": f"{st_off.get('opp_efg', 0):.1f}%", "Diferencial": f"{st_on.get('opp_efg', 0) - st_off.get('opp_efg', 0):+.1f}%"},
            {"Mètrica": "2. % Tir de 2 Rival (2P%)", "Amb Jugador (ON)": f"{st_on.get('opp_pct_2p', 0):.1f}% ({int(st_on.get('opp_2pm',0))}/{int(st_on.get('opp_2pa',0))})", "Global Equip": f"{st_tot.get('opp_pct_2p', 0):.1f}% ({int(st_tot.get('opp_2pm',0))}/{int(st_tot.get('opp_2pa',0))})", "Sense Jugador (OFF)": f"{st_off.get('opp_pct_2p', 0):.1f}% ({int(st_off.get('opp_2pm',0))}/{int(st_off.get('opp_2pa',0))})", "Diferencial": f"{st_on.get('opp_pct_2p', 0) - st_off.get('opp_pct_2p', 0):+.1f}%"},
            {"Mètrica": "3. % Triples Rival (3P%)", "Amb Jugador (ON)": f"{st_on.get('opp_pct_3p', 0):.1f}% ({int(st_on.get('opp_3pm',0))}/{int(st_on.get('opp_3pa',0))})", "Global Equip": f"{st_tot.get('opp_pct_3p', 0):.1f}% ({int(st_tot.get('opp_3pm',0))}/{int(st_tot.get('opp_3pa',0))})", "Sense Jugador (OFF)": f"{st_off.get('opp_pct_3p', 0):.1f}% ({int(st_off.get('opp_3pm',0))}/{int(st_off.get('opp_3pa',0))})", "Diferencial": f"{st_on.get('opp_pct_3p', 0) - st_off.get('opp_pct_3p', 0):+.1f}%"},
            {"Mètrica": "4. Ràtio Triples Rival (3PAr)", "Amb Jugador (ON)": f"{st_on.get('opp_3par', 0):.1f}%", "Global Equip": f"{st_tot.get('opp_3par', 0):.1f}%", "Sense Jugador (OFF)": f"{st_off.get('opp_3par', 0):.1f}%", "Diferencial": f"{st_on.get('opp_3par', 0) - st_off.get('opp_3par', 0):+.1f}%"},
            {"Mètrica": "% Rebot Ofensiu Rival (OREB%)", "Amb Jugador (ON)": f"{st_on.get('opp_oreb_pct', 0):.1f}%", "Global Equip": f"{st_tot.get('opp_oreb_pct', 0):.1f}%", "Sense Jugador (OFF)": f"{st_off.get('opp_oreb_pct', 0):.1f}%", "Diferencial": f"{st_on.get('opp_oreb_pct', 0) - st_off.get('opp_oreb_pct', 0):+.1f}%"},
            {"Mètrica": "Pèrdues Forçades Rival (TOV%)", "Amb Jugador (ON)": f"{st_on.get('opp_tov_pct', 0):.1f}%", "Global Equip": f"{st_tot.get('opp_tov_pct', 0):.1f}%", "Sense Jugador (OFF)": f"{st_off.get('opp_tov_pct', 0):.1f}%", "Diferencial": f"{st_on.get('opp_tov_pct', 0) - st_off.get('opp_tov_pct', 0):+.1f}%"},
            {"Mètrica": "Freqüència TL Rival (FT Rate)", "Amb Jugador (ON)": f"{st_on.get('opp_ft_rate', 0):.2f}", "Global Equip": f"{st_tot.get('opp_ft_rate', 0):.2f}", "Sense Jugador (OFF)": f"{st_off.get('opp_ft_rate', 0):.2f}", "Diferencial": f"{st_on.get('opp_ft_rate', 0) - st_off.get('opp_ft_rate', 0):+.2f}"},
        ])
        st.dataframe(df_defense, use_container_width=True, hide_index=True)

    # 6. ANÀLISI DE QUÍMICA: COMBINACIONS DE 2, 3 I 5 JUGADORS
    st.markdown("---")
    st.subheader(f"Anàlisi de Combinacions i Química ({p_label})")

    # A) Targetes ràpides: Millor i Pitjor Parella del Jugador seleccionat
    min_poss_cards = 8 if key_prefix == "season" else 2
    df_duos_player = get_nman_combos_summary(l_df, player_options, n=2, target_p_tuple=selected_p_tuple, min_poss=min_poss_cards)

    if not df_duos_player.empty:
        best_duo = df_duos_player.iloc[0]
        worst_duo = df_duos_player.iloc[-1]

        best_partner = best_duo["Combinació"].replace(p_label, "").replace("+", "").strip()
        worst_partner = worst_duo["Combinació"].replace(p_label, "").replace("+", "").strip()

        col_best, col_worst = st.columns(2)
        with col_best:
            st.markdown(
                f"""
                <div style="background-color: rgba(208, 0, 0, 0.07); border: 1px solid rgba(208, 0, 0, 0.25); border-left: 5px solid #d00000; border-radius: 8px; padding: 14px 18px; margin-bottom: 14px;">
                    <div style="font-size: 1.05rem; font-weight: 700; color: #d00000; margin-bottom: 6px;">
                        Millor Parella: amb {best_partner}
                    </div>
                    <div style="font-size: 0.95rem; color: #212529; margin-bottom: 4px;">
                        • Net Rating: <b style="color: #d00000;">{best_duo['Net Rating']:+.1f}</b> pts/100 &nbsp;|&nbsp; +/-: <b style="color: #d00000;">{best_duo['+/-']:+d}</b> pts
                    </div>
                    <div style="font-size: 0.9rem; color: #495057;">
                        • Atac (OER): <b>{best_duo['OER (Atac)']:.1f}</b> &nbsp;|&nbsp; Defensa (DER): <b>{best_duo['DER (Defensa)']:.1f}</b> ({best_duo['POSS']} poss)
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_worst:
            st.markdown(
                f"""
                <div style="background-color: rgba(0, 119, 182, 0.07); border: 1px solid rgba(0, 119, 182, 0.25); border-left: 5px solid #0077b6; border-radius: 8px; padding: 14px 18px; margin-bottom: 14px;">
                    <div style="font-size: 1.05rem; font-weight: 700; color: #0077b6; margin-bottom: 6px;">
                        Pitjor Parella: amb {worst_partner}
                    </div>
                    <div style="font-size: 0.95rem; color: #212529; margin-bottom: 4px;">
                        • Net Rating: <b style="color: #0077b6;">{worst_duo['Net Rating']:+.1f}</b> pts/100 &nbsp;|&nbsp; +/-: <b style="color: #0077b6;">{worst_duo['+/-']:+d}</b> pts
                    </div>
                    <div style="font-size: 0.9rem; color: #495057;">
                        • Atac (OER): <b>{worst_duo['OER (Atac)']:.1f}</b> &nbsp;|&nbsp; Defensa (DER): <b>{worst_duo['DER (Defensa)']:.1f}</b> ({worst_duo['POSS']} poss)
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # B) Controls per explorar (Amb espaiat ampli i alineació a la base)
    st.markdown("<br>", unsafe_allow_html=True)
    try:
        col_c1, col_c2, col_c3 = st.columns([2.2, 1.3, 1.4], gap="large", vertical_alignment="bottom")
    except TypeError:
        col_c1, col_c2, col_c3 = st.columns([2.2, 1.3, 1.4])

    with col_c1:
        combo_type = st.segmented_control(
            "Mida de la combinació",
            options=["2 Jugadors (Duos)", "3 Jugadors (Trios)", "5 Jugadors (Quintets)"],
            default="2 Jugadors (Duos)",
            key=f"{key_prefix}_combo_type"
        )
    with col_c2:
        filter_target_only = st.checkbox(
            f"Només amb {p_label}",
            value=True,
            key=f"{key_prefix}_check_filter_combo"
        )
    with col_c3:
        min_p_slider = st.slider(
            "Possessions mínimes",
            min_value=1,
            max_value=80 if key_prefix == "season" else 20,
            value=5 if key_prefix == "season" else 2,
            step=1,
            key=f"{key_prefix}_slider_combo_poss"
        )
    st.markdown("<br>", unsafe_allow_html=True)

    # C) Càlcul segons la mida triada
    target_arg = selected_p_tuple if filter_target_only else None

    if "5" in combo_type:
        # Per a 5 jugadors utilitzem la funció nativa que ja funcionava
        target_lineups = df_on if filter_target_only else l_df
        df_combos = get_5man_lineup_summary(target_lineups, b_df, min_minutes=0.0)
        if not df_combos.empty and "POSS" in df_combos.columns:
            df_combos = df_combos[df_combos["POSS"] >= min_p_slider].reset_index(drop=True)
            if "MIN" in df_combos.columns:
                df_combos = df_combos.drop(columns=["MIN"])
    else:
        # Per a 2 i 3 jugadors utilitzem el nou motor
        n_size = 2 if "2" in combo_type else 3
        df_combos = get_nman_combos_summary(l_df, player_options, n=n_size, target_p_tuple=target_arg, min_poss=min_p_slider)

    # D) Visualització de la taula
    if not df_combos.empty:
        calc_h = int((len(df_combos) + 1) * 36) + 3
        col_cfg = {
            "Combinació": st.column_config.TextColumn("Combinació de Jugadors", width="large"),
            "Net Rating": st.column_config.NumberColumn(format="%+.1f"),
            "+/-": st.column_config.NumberColumn(format="%+d"),
            "eFG%": st.column_config.NumberColumn(format="%.1f%%"),
            "eFG% Riv": st.column_config.NumberColumn(format="%.1f%%"),
        }
        if "Lineup" in df_combos.columns:
            col_cfg["Lineup"] = st.column_config.TextColumn("Quintet de 5 Jugadors", width="large")

        st.dataframe(
            df_combos,
            height=min(calc_h, 500),
            use_container_width=True,
            hide_index=True,
            column_config=col_cfg
        )
    else:
        st.info("No hi ha combinacions que compleixin el mínim de possessions seleccionat.")

# =============================================================
# MODO 1: PARTIT INDIVIDUAL
# =============================================================
if view_mode == "Partit Individual":
    game_dict = dict(zip(filtered_games["game_id"], filtered_games["name"]))
    selected_game_id = st.sidebar.selectbox(
        "Seleccionar Partit",
        options=list(game_dict.keys()),
        format_func=lambda x: game_dict.get(x, x),
    )

    g_meta_row = filtered_games[filtered_games["game_id"].astype(str) == str(selected_game_id)]
    if not g_meta_row.empty:
        gm = g_meta_row.iloc[0]
        our_t = str(gm.get("our_team", "CB Argentona")).strip()
        opp_t = str(gm.get("opponent", "Rival")).strip()
        sc_t, sc_o = gm.get("score_team"), gm.get("score_opp")
        if pd.notna(sc_t) and pd.notna(sc_o):
            score_title = f"{our_t} {int(sc_t)} – {int(sc_o)} {opp_t}"
        else:
            score_title = f"{our_t} vs {opp_t}"

        raw_d = str(gm.get("date", "")).strip()
        d_fmt = f"{raw_d[8:10]}/{raw_d[5:7]}/{raw_d[:4]}" if re.match(r"^\d{4}-\d{2}-\d{2}$", raw_d) else raw_d
        meta_items = [
            str(x).strip()
            for x in [gm.get("competition", ""), gm.get("round", ""), d_fmt, gm.get("pista", "")]
            if str(x).strip()
        ]
        meta_str = " · ".join(meta_items)

        st.markdown(
            f"""
            <div style="margin-bottom: 14px;">
                <div style="font-size: 13px; font-weight: 400; color: #64748b; margin-bottom: 4px; text-transform: uppercase; letter-spacing: 0.03em;">
                    {meta_str}
                </div>
                <div style="font-size: 24px; font-weight: 500; color: #1e293b; letter-spacing: -0.02em; line-height: 1.15;">
                    {score_title}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.title(f"{game_dict.get(selected_game_id, 'Partit')}")

    # Barra superior de navegació persistent
    active_tab = st.segmented_control(
    "Navegació",
    options=["Mètriques i 4 Factors", "4 Factors en Punts", "Box Score", "Quintets i On/Off"],
    default="Mètriques i 4 Factors",
    key="main_active_tab",
    label_visibility="collapsed",
)

    st.markdown("<br>", unsafe_allow_html=True)


# -------------------------------------------------------------
# 1. PESTAÑA: MÈTRIQUES, 4 FACTORS I EFICIÈNCIA (PARTIT INDIVIDUAL)
# -------------------------------------------------------------

    if active_tab == "Mètriques i 4 Factors":
        g_adv = adv_df[adv_df["game_id"] == str(selected_game_id)].copy()

        if not g_adv.empty:
            g_box_m = box_df[
                box_df["game_id"] == str(selected_game_id)
            ].drop_duplicates(subset=["Player"])
            g_line_m = lineups_df[
                lineups_df["game_id"] == str(selected_game_id)
            ].drop_duplicates(subset=["Lineup"])

            adv_dict_team = dict(zip(g_adv["Metric"], g_adv["Team_Value"]))
            adv_dict_opp = dict(zip(g_adv["Metric"], g_adv["Opp_Value"]))

            # 1. SUMATORIS REALS D'ARGENTONA
            s_team_rim_m = float(
                pd.to_numeric(g_box_m["RIM(M)"], errors="coerce").fillna(0).sum()
            )
            s_team_rim_a = float(
                pd.to_numeric(g_box_m["RIM(A)"], errors="coerce").fillna(0).sum()
            )
            s_team_paint_m = float(
                pd.to_numeric(g_box_m["PAINT(M)"], errors="coerce")
                .fillna(0)
                .sum()
            )
            s_team_paint_a = float(
                pd.to_numeric(g_box_m["PAINT(A)"], errors="coerce")
                .fillna(0)
                .sum()
            )
            s_team_mr_m = float(
                pd.to_numeric(g_box_m["MR(M)"], errors="coerce").fillna(0).sum()
            )
            s_team_mr_a = float(
                pd.to_numeric(g_box_m["MR(A)"], errors="coerce").fillna(0).sum()
            )
            s_team_c3_m = float(
                pd.to_numeric(g_box_m["C3(M)"], errors="coerce").fillna(0).sum()
            )
            s_team_c3_a = float(
                pd.to_numeric(g_box_m["C3(A)"], errors="coerce").fillna(0).sum()
            )
            s_team_atb3_m = float(
                pd.to_numeric(g_box_m["ATB3(M)"], errors="coerce").fillna(0).sum()
            )
            s_team_atb3_a = float(
                pd.to_numeric(g_box_m["ATB3(A)"], errors="coerce").fillna(0).sum()
            )

            s_team_2pm = s_team_rim_m + s_team_paint_m + s_team_mr_m
            s_team_2pa = s_team_rim_a + s_team_paint_a + s_team_mr_a
            s_team_3pm = s_team_c3_m + s_team_atb3_m
            s_team_3pa = s_team_c3_a + s_team_atb3_a
            s_team_fgm = s_team_2pm + s_team_3pm
            s_team_fga = s_team_2pa + s_team_3pa

            s_team_ftm = float(
                pd.to_numeric(g_box_m["FTM"], errors="coerce").fillna(0).sum()
            )
            s_team_fta = float(
                pd.to_numeric(g_box_m["FTA"], errors="coerce").fillna(0).sum()
            )
            s_team_oreb = float(
                pd.to_numeric(g_box_m["Off Reb"], errors="coerce").fillna(0).sum()
            )
            s_team_dreb = float(
                pd.to_numeric(g_box_m["Def Reb"], errors="coerce").fillna(0).sum()
            )
            s_team_tov = float(
                pd.to_numeric(g_box_m["Turnovers"], errors="coerce")
                .fillna(0)
                .sum()
            )

            s_team_paint_pts = (s_team_rim_m + s_team_paint_m) * 2.0
            s_team_paint_fga = s_team_rim_a + s_team_paint_a

            s_team_nopaint_pts = (
                s_team_mr_m * 2.0 + s_team_c3_m * 3.0 + s_team_atb3_m * 3.0
            )
            s_team_nopaint_fga = s_team_mr_a + s_team_c3_a + s_team_atb3_a
            s_team_fg_pts = s_team_paint_pts + s_team_nopaint_pts

            # Marcador oficial
            score_row = g_adv[
                g_adv["Metric"]
                .astype(str)
                .str.contains("Game Score|Score|Marcador", case=False, na=False)
            ]
            if not score_row.empty:
                s_team_pts = float(score_row["Team_Value"].values[0])
                s_opp_pts = float(score_row["Opp_Value"].values[0])
            else:
                s_team_pts = s_team_fg_pts + s_team_ftm
                s_opp_pts = float(
                    pd.to_numeric(g_line_m["PTS_Agn"], errors="coerce")
                    .fillna(0)
                    .sum()
                )

            # 2. SUMATORIS REALS DEL RIVAL (Llegits directament del BoxScore Oficial!)
            opp_row = box_opp_df[box_opp_df["game_id"] == str(selected_game_id)]

            s_opp_rim_m = float(pd.to_numeric(opp_row.get("RIM(M)", 0), errors="coerce").fillna(0).sum())
            s_opp_rim_a = float(pd.to_numeric(opp_row.get("RIM(A)", 0), errors="coerce").fillna(0).sum())
            s_opp_paint_m = float(pd.to_numeric(opp_row.get("PAINT(M)", 0), errors="coerce").fillna(0).sum())
            s_opp_paint_a = float(pd.to_numeric(opp_row.get("PAINT(A)", 0), errors="coerce").fillna(0).sum())
            s_opp_mr_m = float(pd.to_numeric(opp_row.get("MR(M)", 0), errors="coerce").fillna(0).sum())
            s_opp_mr_a = float(pd.to_numeric(opp_row.get("MR(A)", 0), errors="coerce").fillna(0).sum())
            s_opp_c3_m = float(pd.to_numeric(opp_row.get("C3(M)", 0), errors="coerce").fillna(0).sum())
            s_opp_c3_a = float(pd.to_numeric(opp_row.get("C3(A)", 0), errors="coerce").fillna(0).sum())
            s_opp_atb3_m = float(pd.to_numeric(opp_row.get("ATB3(M)", 0), errors="coerce").fillna(0).sum())
            s_opp_atb3_a = float(pd.to_numeric(opp_row.get("ATB3(A)", 0), errors="coerce").fillna(0).sum())

            raw_o_2pm = float(pd.to_numeric(opp_row.get("2PM", 0), errors="coerce").fillna(0).sum())
            raw_o_2pa = float(pd.to_numeric(opp_row.get("2PA", 0), errors="coerce").fillna(0).sum())
            raw_o_3pm = float(pd.to_numeric(opp_row.get("3PM", 0), errors="coerce").fillna(0).sum())
            raw_o_3pa = float(pd.to_numeric(opp_row.get("3PA", 0), errors="coerce").fillna(0).sum())

            s_opp_2pm = raw_o_2pm if raw_o_2pa > 0 else (s_opp_rim_m + s_opp_paint_m + s_opp_mr_m)
            s_opp_2pa = raw_o_2pa if raw_o_2pa > 0 else (s_opp_rim_a + s_opp_paint_a + s_opp_mr_a)
            s_opp_3pm = raw_o_3pm if raw_o_3pa > 0 else (s_opp_c3_m + s_opp_atb3_m)
            s_opp_3pa = raw_o_3pa if raw_o_3pa > 0 else (s_opp_c3_a + s_opp_atb3_a)
            s_opp_fgm = s_opp_2pm + s_opp_3pm
            s_opp_fga = s_opp_2pa + s_opp_3pa

            s_opp_ftm = float(pd.to_numeric(opp_row.get("FTM", 0), errors="coerce").fillna(0).sum())
            s_opp_fta = float(pd.to_numeric(opp_row.get("FTA", 0), errors="coerce").fillna(0).sum())
            s_opp_oreb = float(pd.to_numeric(opp_row.get("Off Reb", 0), errors="coerce").fillna(0).sum())
            s_opp_dreb = float(pd.to_numeric(opp_row.get("Def Reb", 0), errors="coerce").fillna(0).sum())
            s_opp_tov = float(pd.to_numeric(opp_row.get("Turnovers", 0), errors="coerce").fillna(0).sum())

            s_opp_paint_pts = (s_opp_rim_m + s_opp_paint_m) * 2.0
            s_opp_paint_fga = s_opp_rim_a + s_opp_paint_a
            s_opp_nopaint_pts = (s_opp_mr_m * 2.0 + s_opp_c3_m * 3.0 + s_opp_atb3_m * 3.0)
            s_opp_nopaint_fga = s_opp_mr_a + s_opp_c3_a + s_opp_atb3_a
            s_opp_fg_pts = s_opp_2pm * 2.0 + s_opp_3pm * 3.0

            # 3. CÀLCULS MATEMÀTICS DELS 4 FACTORS (Dean Oliver)
            efg_team = adv_dict_team.get(
                "1. Effective FG% (eFG%)",
                ((s_team_fgm + 0.5 * s_team_3pm) / s_team_fga * 100)
                if s_team_fga > 0
                else 0.0,
            )
            efg_opp = adv_dict_opp.get(
                "1. Effective FG% (eFG%)",
                ((s_opp_fgm + 0.5 * s_opp_3pm) / s_opp_fga * 100)
                if s_opp_fga > 0
                else 0.0,
            )

            tov_team = adv_dict_team.get(
                "2. Turnover Rate (TO%)",
                (s_team_tov / (s_team_fga + 0.44 * s_team_fta + s_team_tov) * 100)
                if (s_team_fga + 0.44 * s_team_fta + s_team_tov) > 0
                else 0.0,
            )
            tov_opp = adv_dict_opp.get(
                "2. Turnover Rate (TO%)",
                (s_opp_tov / (s_opp_fga + 0.44 * s_opp_fta + s_opp_tov) * 100)
                if (s_opp_fga + 0.44 * s_opp_fta + s_opp_tov) > 0
                else 0.0,
            )

            oreb_team = adv_dict_team.get(
                "3. Offensive Rebound% (OREB%)",
                (s_team_oreb / (s_team_oreb + s_opp_dreb) * 100)
                if (s_team_oreb + s_opp_dreb) > 0
                else 0.0,
            )
            oreb_opp = adv_dict_opp.get(
                "3. Offensive Rebound% (OREB%)",
                (s_opp_oreb / (s_opp_oreb + s_team_dreb) * 100)
                if (s_opp_oreb + s_team_dreb) > 0
                else 0.0,
            )

            ft_rate_team = (
                (s_team_ftm / s_team_fga) if s_team_fga > 0 else 0.0
            )
            ft_rate_opp = (s_opp_ftm / s_opp_fga) if s_opp_fga > 0 else 0.0

            # 4. TARGETES KPI SUPERIORS (ELS 4 FACTORS)
            kpi1, kpi2, kpi3, kpi4 = st.columns(4)
            kpi1.metric(
                "1. Tir Efectiu (eFG%)",
                f"{efg_team:.1f}%",
                delta=f"{efg_team - efg_opp:+.1f}% vs Rival",
            )
            kpi2.metric(
                "2. Control Pèrdues (TOV%)",
                f"{tov_team:.1f}%",
                delta=f"{tov_opp - tov_team:+.1f}% vs Rival",
            )
            kpi3.metric(
                "3. Rebot Ofensiu (OREB%)",
                f"{oreb_team:.1f}%",
                delta=f"{oreb_team - oreb_opp:+.1f}% vs Rival",
            )
            kpi4.metric(
                "4. Freqüència TL (FT Rate)",
                f"{ft_rate_team:.2f}",
                delta=f"{ft_rate_team - ft_rate_opp:+.2f} vs Rival",
            )

            st.markdown("---")
            # 4.1 VOLUMS DE LLANÇAMENT DEL PARTIT
            st.subheader("Volums de Llançament del Partit")
            col_v1, col_v2 = st.columns(2)

            with col_v1:
                s_pct_2p = (s_team_2pm / s_team_2pa * 100) if s_team_2pa > 0 else 0.0
                s_pct_3p = (s_team_3pm / s_team_3pa * 100) if s_team_3pa > 0 else 0.0
                s_pct_ft = (s_team_ftm / s_team_fta * 100) if s_team_fta > 0 else 0.0
                s_pct_fg = (s_team_fgm / s_team_fga * 100) if s_team_fga > 0 else 0.0
                s_pct_3par = (s_team_3pa / s_team_fga * 100) if s_team_fga > 0 else 0.0
                s_team_tsa = s_team_fga + 0.44 * s_team_fta
                s_team_pts_vol = s_team_2pm * 2 + s_team_3pm * 3 + s_team_ftm
                s_team_ts_pct = (s_team_pts_vol / (2.0 * s_team_tsa) * 100) if s_team_tsa > 0 else 0.0

                df_vol_team_single = pd.DataFrame(
                    [
                        {
                            "Concepte": "Tirs de Camp Totals (TC)",
                            "Encertats / Intentats": f"{int(s_team_fgm)} / {int(s_team_fga)}",
                            "Percentatge": f"{s_pct_fg:.1f}%",
                            "Punts Aportats": f"{int(s_team_2pm*2 + s_team_3pm*3)} pts",
                        },
                        {
                            "Concepte": "Tirs de 2 Punts (T2)",
                            "Encertats / Intentats": f"{int(s_team_2pm)} / {int(s_team_2pa)}",
                            "Percentatge": f"{s_pct_2p:.1f}%",
                            "Punts Aportats": f"{int(s_team_2pm*2)} pts",
                        },
                        {
                            "Concepte": "Triples (T3)",
                            "Encertats / Intentats": f"{int(s_team_3pm)} / {int(s_team_3pa)}",
                            "Percentatge": f"{s_pct_3p:.1f}%",
                            "Punts Aportats": f"{int(s_team_3pm*3)} pts",
                        },
                        {
                            "Concepte": "Tirs Lliures (TL)",
                            "Encertats / Intentats": f"{int(s_team_ftm)} / {int(s_team_fta)}",
                            "Percentatge": f"{s_pct_ft:.1f}%",
                            "Punts Aportats": f"{int(s_team_ftm)} pts",
                        },
                        {
                            "Concepte": "Ràtio de Triples (3PAr)",
                            "Encertats / Intentats": f"{int(s_team_3pa)} / {int(s_team_fga)}",
                            "Percentatge": f"{s_pct_3par:.1f}%",
                            "Punts Aportats": f"{s_pct_3par:.1f}% dels TC",
                        },
                        {
                            "Concepte": "True Shooting (TSA)",
                            "Encertats / Intentats": f"{s_team_tsa:.1f} TSA",
                            "Percentatge": f"{s_team_ts_pct:.1f}%",
                            "Punts Aportats": f"{int(s_team_pts_vol)} pts",
                        },
                    ]
                )
                st.markdown("##### Volums Argentona")
                st.dataframe(
                    df_vol_team_single, use_container_width=True, hide_index=True
                )

            with col_v2:
                s_opp_pct_2p = (s_opp_2pm / s_opp_2pa * 100) if s_opp_2pa > 0 else 0.0
                s_opp_pct_3p = (s_opp_3pm / s_opp_3pa * 100) if s_opp_3pa > 0 else 0.0
                s_opp_pct_ft = (s_opp_ftm / s_opp_fta * 100) if s_opp_fta > 0 else 0.0
                s_opp_pct_fg = (s_opp_fgm / s_opp_fga * 100) if s_opp_fga > 0 else 0.0
                s_opp_pct_3par = (s_opp_3pa / s_opp_fga * 100) if s_opp_fga > 0 else 0.0
                s_opp_tsa = s_opp_fga + 0.44 * s_opp_fta
                s_opp_pts_vol = s_opp_2pm * 2 + s_opp_3pm * 3 + s_opp_ftm
                s_opp_ts_pct = (s_opp_pts_vol / (2.0 * s_opp_tsa) * 100) if s_opp_tsa > 0 else 0.0

                df_vol_opp_single = pd.DataFrame(
                    [
                        {
                            "Concepte": "Tirs de Camp Totals (TC)",
                            "Encertats / Intentats": f"{int(s_opp_fgm)} / {int(s_opp_fga)}",
                            "Percentatge": f"{s_opp_pct_fg:.1f}%",
                            "Punts Aportats": f"{int(s_opp_2pm*2 + s_opp_3pm*3)} pts",
                        },
                        {
                            "Concepte": "Tirs de 2 Punts (T2)",
                            "Encertats / Intentats": f"{int(s_opp_2pm)} / {int(s_opp_2pa)}",
                            "Percentatge": f"{s_opp_pct_2p:.1f}%",
                            "Punts Aportats": f"{int(s_opp_2pm*2)} pts",
                        },
                        {
                            "Concepte": "Triples (T3)",
                            "Encertats / Intentats": f"{int(s_opp_3pm)} / {int(s_opp_3pa)}",
                            "Percentatge": f"{s_opp_pct_3p:.1f}%",
                            "Punts Aportats": f"{int(s_opp_3pm*3)} pts",
                        },
                        {
                            "Concepte": "Tirs Lliures (TL)",
                            "Encertats / Intentats": f"{int(s_opp_ftm)} / {int(s_opp_fta)}",
                            "Percentatge": f"{s_opp_pct_ft:.1f}%",
                            "Punts Aportats": f"{int(s_opp_ftm)} pts",
                        },
                        {
                            "Concepte": "Ràtio de Triples (3PAr)",
                            "Encertats / Intentats": f"{int(s_opp_3pa)} / {int(s_opp_fga)}",
                            "Percentatge": f"{s_opp_pct_3par:.1f}%",
                            "Punts Aportats": f"{s_opp_pct_3par:.1f}% dels TC",
                        },
                        {
                            "Concepte": "True Shooting (TSA)",
                            "Encertats / Intentats": f"{s_opp_tsa:.1f} TSA",
                            "Percentatge": f"{s_opp_ts_pct:.1f}%",
                            "Punts Aportats": f"{int(s_opp_pts_vol)} pts",
                        },
                    ]
                )
                st.markdown("##### Volums Rival")
                st.dataframe(
                    df_vol_opp_single, use_container_width=True, hide_index=True
                )

            st.markdown("---")
            # 5. TAULA UNIFICADA DELS 4 FACTORS
            win_efg = efg_team > efg_opp
            win_tov = tov_team < tov_opp
            win_oreb = oreb_team > oreb_opp
            win_ft = ft_rate_team > ft_rate_opp
            factors_guanyats = sum([win_efg, win_tov, win_oreb, win_ft])

            st.subheader(
                f"Els 4 Factors (Dean Oliver) — Balanç: {factors_guanyats}/4 Guanyats"
            )

            df_four_factors_unified = pd.DataFrame(
                [
                    {
                        "Factor": "1. Tir Efectiu (eFG%)",
                        "El nostre Atac": f"{efg_team:.1f}%",
                        "La nostra Defensa (Rival)": f"{efg_opp:.1f}%",
                        "Diferencial Net": f"{efg_team - efg_opp:+.1f}%",
                    },
                    {
                        "Factor": "2. Control de Pèrdues (TOV%)",
                        "El nostre Atac": f"{tov_team:.1f}%",
                        "La nostra Defensa (Rival)": f"{tov_opp:.1f}%",
                        "Diferencial Net": f"{tov_opp - tov_team:+.1f}%",
                    },
                    {
                        "Factor": "3. Rebot Ofensiu (OREB%)",
                        "El nostre Atac": f"{oreb_team:.1f}%",
                        "La nostra Defensa (Rival)": f"{oreb_opp:.1f}%",
                        "Diferencial Net": f"{oreb_team - oreb_opp:+.1f}%",
                    },
                    {
                        "Factor": "4. Freqüència TL (FT Rate)",
                        "El nostre Atac": f"{ft_rate_team:.2f}",
                        "La nostra Defensa (Rival)": f"{ft_rate_opp:.2f}",
                        "Diferencial Net": f"{ft_rate_team - ft_rate_opp:+.2f}",
                    },
                ]
            )
            render_four_factors_table(
                df_four_factors_unified, [win_efg, win_tov, win_oreb, win_ft]
            )

            st.markdown("---")

            # 6. TARGETES: RITME, OER I DER (Dades reals de quintets del partit)
            if not g_line_m.empty:
                st_game_real = aggregate_lineup_data(g_line_m)
                match_poss = st_game_real.get("poss", 0)
                match_pace = match_poss
                match_oer = st_game_real.get("oer", 0)
                match_der = st_game_real.get("der", 0)
                match_net = st_game_real.get("net_rtg", match_oer - match_der)
            else:
                # Estimació de seguretat només si no hi ha dades de quintets
                raw_t_poss = float(s_team_fga + 0.44 * s_team_fta - s_team_oreb + s_team_tov)
                raw_o_poss = float(s_opp_fga + 0.44 * s_opp_fta - s_opp_oreb + s_opp_tov)
                match_poss = 0.5 * (raw_t_poss + raw_o_poss) if (raw_t_poss >= 15 and raw_o_poss >= 15) else 80.0
                match_pace = match_poss
                match_oer = ((s_team_pts / match_poss) * 100.0) if match_poss > 0 else 0.0
                match_der = ((s_opp_pts / match_poss) * 100.0) if match_poss > 0 else 0.0
                match_net = match_oer - match_der

            st.subheader("Eficiència Global de Possessió")
            c_pace, c_oer, c_der = st.columns(3)
            c_pace.metric(
                "Ritme de Joc (Pace a 40 min)",
                f"{match_pace:.1f} poss",
                delta=f"{match_poss:.1f} possessions reals",
            )
            c_oer.metric(
                "OER (Eficiència Ofensiva)",
                f"{match_oer:.1f} pts/100",
                delta=f"{match_net:+.1f} Net Rating",
            )
            c_der.metric(
                "DER (Eficiència Defensiva)",
                f"{match_der:.1f} pts/100",
                delta=f"{match_oer - match_der:+.1f} marge",
            )

            st.markdown("---")

            # 7. TAULA DE DESGLOSSAMENT D'EFICIÈNCIA (14 FILES FIXES I HOMOGÈNIES)
            st.subheader("Desglossament d'Eficiència de Tir i Joc")
            col_table, _ = st.columns([3, 1])

            with col_table:
                # 1. Càlculs de PPS en joc
                pps_team_real = (
                    (s_team_fg_pts / s_team_fga) if s_team_fga > 0 else 0.0
                )
                pps_opp_real = (
                    (s_opp_fg_pts / s_opp_fga) if s_opp_fga > 0 else 0.0
                )

                paint_pps_t = (
                    (s_team_paint_pts / s_team_paint_fga)
                    if s_team_paint_fga > 0
                    else 0.0
                )
                paint_pps_o = (
                    (s_opp_paint_pts / s_opp_paint_fga)
                    if s_opp_paint_fga > 0
                    else 0.0
                )

                nopaint_pps_t = (
                    (s_team_nopaint_pts / s_team_nopaint_fga)
                    if s_team_nopaint_fga > 0
                    else 0.0
                )
                nopaint_pps_o = (
                    (s_opp_nopaint_pts / s_opp_nopaint_fga)
                    if s_opp_nopaint_fga > 0
                    else 0.0
                )

                def get_m_val(adv_d, terms, default_val=0.0, exclude=None):
                    for k, v in adv_d.items():
                        k_low = str(k).lower()
                        if exclude and exclude in k_low:
                            continue
                        if any(t.lower() in k_low for t in terms):
                            val_str = str(v).replace(",", ".").strip()
                            m_num = re.search(r"[-+]?\d*\.?\d+", val_str)
                            if m_num:
                                try:
                                    val = float(m_num.group())
                                    if not np.isnan(val):
                                        return val
                                except Exception:
                                    pass
                    return default_val

                # 2. Extracció creuada de les mètriques complementàries
                fb_pps_t = get_m_val(
                    adv_dict_team, ["fastbreak", "fast break", "fast-break", "transició", "transicio", "transition", "contraatac"], 0.0, exclude="total"
                )
                fb_pps_o = get_m_val(
                    adv_dict_opp, ["fastbreak", "fast break", "fast-break", "transició", "transicio", "transition", "contraatac"], 0.0, exclude="total"
                )

                half_pps_t = get_m_val(
                    adv_dict_team, ["half-court", "half court", "halfcourt", "estàtic", "estatic", "5c5", "5v5"], 0.0, exclude="total"
                )
                half_pps_o = get_m_val(
                    adv_dict_opp, ["half-court", "half court", "halfcourt", "estàtic", "estatic", "5c5", "5v5"], 0.0, exclude="total"
                )

                paint_touches_t = get_m_val(
                    adv_dict_team,
                    ["total paint touches", "tocs a pintura"],
                    s_team_paint_fga,
                )
                paint_touches_o = get_m_val(
                    adv_dict_opp,
                    ["total paint touches", "tocs a pintura"],
                    s_opp_paint_fga,
                )

                pts_off_to_t = get_m_val(
                    adv_dict_team,
                    ["points off live to", "pts off to", "points off"],
                    0.0,
                )
                pts_off_to_o = get_m_val(
                    adv_dict_opp,
                    ["points off live to", "pts off to", "points off"],
                    0.0,
                )

                lto_t = get_m_val(
                    adv_dict_team,
                    ["live turnovers", "lto"],
                    float(
                        pd.to_numeric(g_box_m.get("LTO", 0), errors="coerce")
                        .fillna(0)
                        .sum()
                    ),
                )
                lto_o = get_m_val(
                    adv_dict_opp, ["live turnovers", "lto"], 0.0
                )

                dto_t = get_m_val(
                    adv_dict_team,
                    ["dead turnovers", "dto"],
                    float(
                        pd.to_numeric(g_box_m.get("DTO", 0), errors="coerce")
                        .fillna(0)
                        .sum()
                    ),
                )
                dto_o = get_m_val(
                    adv_dict_opp, ["dead turnovers", "dto"], 0.0
                )

                fb_tot_t = get_m_val(
                    adv_dict_team,
                    ["total fastbreaks", "transicions totals"],
                    float(
                        pd.to_numeric(g_box_m.get("FB(M)", 0), errors="coerce")
                        .fillna(0)
                        .sum()
                        + pd.to_numeric(
                            g_box_m.get("FB(Miss)", 0), errors="coerce"
                        )
                        .fillna(0)
                        .sum()
                    ),
                )
                fb_tot_o = get_m_val(
                    adv_dict_opp,
                    ["total fastbreaks", "transicions totals"],
                    0.0,
                )

                ch2_pts_t = get_m_val(
                    adv_dict_team,
                    ["2nd chance points", "2a oportunitat"],
                    float(
                        pd.to_numeric(
                            g_box_m.get("2ndCh(M)", 0), errors="coerce"
                        )
                        .fillna(0)
                        .sum()
                        * 2
                    ),
                )
                ch2_pts_o = get_m_val(
                    adv_dict_opp, ["2nd chance points", "2a oportunitat"], 0.0
                )

                kills_t = get_m_val(
                    adv_dict_team, ["defensive kills", "kills"], 0.0
                )
                kills_o = get_m_val(
                    adv_dict_opp, ["defensive kills", "kills"], 0.0
                )

                stocks_t = get_m_val(
                    adv_dict_team,
                    ["stocks", "steals + blocks"],
                    float(
                        pd.to_numeric(
                            g_box_m.get("Steals", 0), errors="coerce"
                        )
                        .fillna(0)
                        .sum()
                        + pd.to_numeric(
                            g_box_m.get("Blocks", 0), errors="coerce"
                        )
                        .fillna(0)
                        .sum()
                    ),
                )
                stocks_o = get_m_val(
                    adv_dict_opp, ["stocks", "steals + blocks"], 0.0
                )
                pbp_stats_m = compute_pbp_advanced_stats(pbp_df, selected_game_id)
                # 3. LES 14 FILES EXACTES I EN ORDRE FIX
                fb_pps_t_val = pbp_stats_m.get('fb_pps_t', 0.0) or fb_pps_t
                fb_pps_o_val = pbp_stats_m.get('fb_pps_o', 0.0) or fb_pps_o
                hc_pps_t_val = pbp_stats_m.get('hc_pps_t', 0.0) or half_pps_t
                hc_pps_o_val = pbp_stats_m.get('hc_pps_o', 0.0) or half_pps_o
                pto_t_val = pbp_stats_m.get('pts_off_to_t', 0.0) or pts_off_to_t
                pto_o_val = pbp_stats_m.get('pts_off_to_o', 0.0) or pts_off_to_o
                lto_t_val = pbp_stats_m.get('lto_t', 0.0) or lto_t
                lto_o_val = pbp_stats_m.get('lto_o', 0.0) or lto_o
                dto_t_val = pbp_stats_m.get('dto_t', 0.0) or dto_t
                dto_o_val = pbp_stats_m.get('dto_o', 0.0) or dto_o
                table_rows_single = [
                    (
                        "Marcador del Partit",
                        f"{int(s_team_pts)}",
                        f"{int(s_opp_pts)}",
                        s_team_pts,
                        s_opp_pts,
                        abs(s_team_pts - s_opp_pts) >= 2,
                        False,
                    ),
                    (
                        "Punts de Tir de Camp per Intent (PPS en joc)",
                        f"{pps_team_real:.2f}",
                        f"{pps_opp_real:.2f}",
                        pps_team_real,
                        pps_opp_real,
                        abs(pps_team_real - pps_opp_real) >= 0.15,
                        False,
                    ),
                    (
                        "PPS amb Toc a Pintura",
                        f"{paint_pps_t:.2f}",
                        f"{paint_pps_o:.2f}",
                        paint_pps_t,
                        paint_pps_o,
                        abs(paint_pps_t - paint_pps_o) >= 0.15,
                        False,
                    ),
                    (
                        "PPS sense Toc a Pintura",
                        f"{nopaint_pps_t:.2f}",
                        f"{nopaint_pps_o:.2f}",
                        nopaint_pps_t,
                        nopaint_pps_o,
                        abs(nopaint_pps_t - nopaint_pps_o) >= 0.15,
                        False,
                    ),
                    (
                        "PPS en Transició (Contraatac)",
                        f"{fb_pps_t_val:.2f}",
                        f"{fb_pps_o_val:.2f}",
                        fb_pps_t_val,
                        fb_pps_o_val,
                        abs(fb_pps_t_val - fb_pps_o_val) >= 0.15,
                        False,
                    ),
                    (
                        "PPS en Atac Estàtic (5c5)",
                        f"{hc_pps_t_val:.2f}",
                        f"{hc_pps_o_val:.2f}",
                        hc_pps_t_val,
                        hc_pps_o_val,
                        abs(hc_pps_t_val - hc_pps_o_val) >= 0.15,
                        False,
                    ),
                    (
                        "Punts de Pèrdua Viva (PTS OFF TO)",
                        f"{int(round(pto_t_val))}",
                        f"{int(round(pto_o_val))}",
                        pto_t_val,
                        pto_o_val,
                        abs(pto_t_val - pto_o_val) >= 3,
                        False,
                    ),
                    (
                        "Pèrdues Vives (LTO)",
                        f"{int(round(lto_t_val))}",
                        f"{int(round(lto_o_val))}",
                        lto_t_val,
                        lto_o_val,
                        abs(lto_t_val - lto_o_val) >= 2,
                        True,
                    ),
                    (
                        "Pèrdues Mortes (DTO)",
                        f"{int(round(dto_t_val))}",
                        f"{int(round(dto_o_val))}",
                        dto_t_val,
                        dto_o_val,
                        abs(dto_t_val - dto_o_val) >= 2,
                        True,
                    ),
                    (
                        "Transicions Totals",
                        f"{int(fb_tot_t)}",
                        f"{int(fb_tot_o)}",
                        fb_tot_t,
                        fb_tot_o,
                        abs(fb_tot_t - fb_tot_o) >= 3,
                        False,
                    ),
                    (
                        "Punts de 2a Oportunitat",
                        f"{int(ch2_pts_t)}",
                        f"{int(ch2_pts_o)}",
                        ch2_pts_t,
                        ch2_pts_o,
                        abs(ch2_pts_t - ch2_pts_o) >= 3,
                        False,
                    ),
                    (
                        "Kills Defensius (3 possessions consecutives sense anotar)",
                        f"{int(kills_t)}",
                        f"{int(kills_o)}",
                        kills_t,
                        kills_o,
                        abs(kills_t - kills_o) >= 2,
                        False,
                    ),
                    (
                        "Stocks (Recuperacions + Taps)",
                        f"{int(stocks_t)}",
                        f"{int(stocks_o)}",
                        stocks_t,
                        stocks_o,
                        abs(stocks_t - stocks_o) >= 3,
                        False,
                    ),
                ]

                rows_s_disp = []
                styles_s_disp = []
                for (
                    m_nom,
                    tv_str,
                    ov_str,
                    tv_num,
                    ov_num,
                    is_outlier,
                    lower_is_better,
                ) in table_rows_single:
                    if not is_outlier or tv_num == ov_num:
                        uem_css, riv_css = STYLE_NEUTRAL, STYLE_NEUTRAL
                    elif lower_is_better:
                        if tv_num < ov_num:
                            uem_css, riv_css = STYLE_RED, STYLE_BLUE
                        else:
                            uem_css, riv_css = STYLE_BLUE, STYLE_RED
                    else:
                        if tv_num > ov_num:
                            uem_css, riv_css = STYLE_RED, STYLE_BLUE
                        else:
                            uem_css, riv_css = STYLE_BLUE, STYLE_RED

                    rows_s_disp.append(
                        {"Mètrica": m_nom, "Argentona": tv_str, "Rival": ov_str}
                    )
                    styles_s_disp.append((uem_css, riv_css))

                df_display_single = pd.DataFrame(rows_s_disp)

                def apply_text_styles_s(df):
                    css_df = pd.DataFrame("", index=df.index, columns=df.columns)
                    for i, (uem_css, riv_css) in enumerate(styles_s_disp):
                        css_df.loc[i, "Argentona"] = uem_css
                        css_df.loc[i, "Rival"] = riv_css
                    return css_df

                table_height = (len(df_display_single) + 1) * 36 + 3
                st.dataframe(
                    df_display_single.style.apply(
                        apply_text_styles_s, axis=None
                    ),
                    height=table_height,
                    use_container_width=True,
                    hide_index=True,
                )
    elif active_tab == "4 Factors en Punts":
        render_four_factors_points_tab(
        [str(selected_game_id)], filtered_games, box_df, box_opp_df, adv_df, lineups_df, is_season=False, key_prefix="single"
    )
    # -------------------------------------------------------------
    # 2. SECCIÓ BOX SCORE (PARTIT INDIVIDUAL)
    # -------------------------------------------------------------
    elif active_tab == "Box Score":
        g_box = box_df[box_df["game_id"] == str(selected_game_id)].copy()

        if not g_box.empty:
            # 1. FILTREM LA FILA D'EQUIP PERQUÈ NO SURTI A CAP TAULA
            is_team_row = (
                g_box["Player"]
                .astype(str)
                .str.lower()
                .str.strip()
                .isin(
                    ["team", "totals", "total", "opponent", "rival", "equip"]
                )
                | g_box["Name"]
                .astype(str)
                .str.lower()
                .str.contains("team|total|opponent|equip|rival", na=False)
            )
            g_box = g_box[~is_team_row].copy()

            # 2. SELECTOR DE PASTILLES
            box_mode = st.segmented_control(
                "Tipus d'Estadística",
                options=[
                    "Tradicional",
                    "Tir per Zones",
                    "4 Factors Individuals",
                    "Accions Defensives",
                    "Impacte i Context",
                    "Xarxa d'Assistències",
                    "Rebot i 2a Oportunitat",
                ],
                default="Tradicional",
                key="box_mode_selector_single",
            )

            st.markdown("<br>", unsafe_allow_html=True)

            if box_mode == "Tradicional":
                df_trad = pd.DataFrame()
                df_trad["#"] = g_box["Player"]
                df_trad["Jugador"] = g_box["Name"]
                df_trad["MIN"] = g_box["MIN"].astype(str).str.strip()

                pts = pd.to_numeric(g_box["Points"], errors="coerce").fillna(0).astype(int)
                df_trad["PTS"] = pts

                t2m = pd.to_numeric(g_box["2PM"], errors="coerce").fillna(0).astype(int)
                t2a = pd.to_numeric(g_box["2PA"], errors="coerce").fillna(0).astype(int)
                df_trad["T2 (A/I)"] = t2m.astype(str) + "/" + t2a.astype(str)
                df_trad["%T2"] = ((t2m / t2a.replace(0, np.nan)) * 100.0).fillna(0.0)

                t3m = pd.to_numeric(g_box["3PM"], errors="coerce").fillna(0).astype(int)
                t3a = pd.to_numeric(g_box["3PA"], errors="coerce").fillna(0).astype(int)
                df_trad["T3 (A/I)"] = t3m.astype(str) + "/" + t3a.astype(str)
                df_trad["%T3"] = ((t3m / t3a.replace(0, np.nan)) * 100.0).fillna(0.0)

                ftm = pd.to_numeric(g_box["FTM"], errors="coerce").fillna(0).astype(int)
                fta = pd.to_numeric(g_box["FTA"], errors="coerce").fillna(0).astype(int)
                df_trad["TL (A/I)"] = ftm.astype(str) + "/" + fta.astype(str)
                df_trad["%TL"] = ((ftm / fta.replace(0, np.nan)) * 100.0).fillna(0.0)

                reb_o = pd.to_numeric(g_box["Off Reb"], errors="coerce").fillna(0).astype(int)
                reb_d = pd.to_numeric(g_box["Def Reb"], errors="coerce").fillna(0).astype(int)
                reb_t = reb_o + reb_d
                df_trad["REB_O"] = reb_o
                df_trad["REB_D"] = reb_d
                df_trad["REB_T"] = reb_t

                ast = pd.to_numeric(g_box["Assists"], errors="coerce").fillna(0).astype(int)
                rec = pd.to_numeric(g_box["Steals"], errors="coerce").fillna(0).astype(int)
                tap = pd.to_numeric(g_box["Blocks"], errors="coerce").fillna(0).astype(int)
                per = pd.to_numeric(g_box["Turnovers"], errors="coerce").fillna(0).astype(int)
                fal = pd.to_numeric(g_box["Fouls"], errors="coerce").fillna(0).astype(int)
                f_rec = pd.to_numeric(g_box["Fouls Drawn"], errors="coerce").fillna(0).astype(int)

                df_trad["AST"] = ast
                df_trad["REC"] = rec
                df_trad["TAP"] = tap
                df_trad["PER"] = per
                df_trad["FAL"] = fal
                df_trad["F_REC"] = f_rec

                # CÀLCUL OFICIAL DE VALORACIÓ (VAL / PIR)
                positius = pts + reb_t + ast + rec + tap + f_rec
                negatius = (t2a - t2m) + (t3a - t3m) + (fta - ftm) + per + fal
                val_total = (positius - negatius).astype(int)
                df_trad["VAL"] = val_total

                df_trad["_dorsal_sort"] = (
                    df_trad["#"].astype(str).str.replace("#", "").str.strip()
                )
                df_trad["_dorsal_sort"] = pd.to_numeric(
                    df_trad["_dorsal_sort"], errors="coerce"
                ).fillna(999)
                df_sorted = (
                    df_trad.sort_values(by="_dorsal_sort", ascending=True)
                    .drop(columns=["_dorsal_sort"])
                    .reset_index(drop=True)
                )

                render_boxscore(df_sorted, "Tradicional")
                render_rotation_distribution_chart(g_box, filtered_games, is_season=False, key_prefix="single")

            elif box_mode == "Tir per Zones":
                df_shots = pd.DataFrame()
                df_shots["#"] = g_box["Player"]
                df_shots["Jugador"] = g_box["Name"]
                df_shots["PTS"] = g_box["Points"].astype(int)
                df_shots["Aro (Rim)"] = (
                    g_box["RIM(M)"].astype(int).astype(str)
                    + "/"
                    + g_box["RIM(A)"].astype(int).astype(str)
                )
                df_shots["Pintura (Paint)"] = (
                    g_box["PAINT(M)"].astype(int).astype(str)
                    + "/"
                    + g_box["PAINT(A)"].astype(int).astype(str)
                )
                df_shots["Mitja Distància (MR)"] = (
                    g_box["MR(M)"].astype(int).astype(str)
                    + "/"
                    + g_box["MR(A)"].astype(int).astype(str)
                )
                df_shots["Triple Cantonada (C3)"] = (
                    g_box["C3(M)"].astype(int).astype(str)
                    + "/"
                    + g_box["C3(A)"].astype(int).astype(str)
                )
                df_shots["Triple Frontal (ATB3)"] = (
                    g_box["ATB3(M)"].astype(int).astype(str)
                    + "/"
                    + g_box["ATB3(A)"].astype(int).astype(str)
                )

                df_sorted = df_shots.sort_values(
                    by="PTS", ascending=False
                ).reset_index(drop=True)
                render_shooting_zones_charts(g_box, key_prefix="single", is_season=False, is_per_game=False)
                st.markdown("---")
                render_boxscore(df_sorted, "Zones")
            elif box_mode == "4 Factors Individuals":
              df_4f_ind = get_individual_four_factors(box_df, lineups_df, pbp_df, selected_game_id)
              render_four_factors_radar(df_4f_ind, g_box, key_prefix="single", is_season=False, is_per_game=False)
              st.markdown("---")
              render_boxscore(df_4f_ind, "4Factors")
                
            elif box_mode == "Accions Defensives":
                df_def = get_defensive_actions(g_box, pbp_df, selected_game_id)
                render_defensive_impact_chart(g_box, df_def, is_season=False, is_per_game=False)
                st.markdown("---")
                render_boxscore(df_def, "Defensa", is_per_game=False, is_totals_view=False)

            elif box_mode == "Impacte i Context":
                df_ctx = pd.DataFrame()
                df_ctx["#"] = g_box["Player"]
                df_ctx["Jugador"] = g_box["Name"]
                df_ctx["MIN"] = g_box["MIN"].astype(str).str.strip()

                fb_m = (
                    pd.to_numeric(g_box["FB(M)"], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )
                fb_tot = (
                    pd.to_numeric(
                        g_box["FB(M)"] + g_box["FB(Miss)"], errors="coerce"
                    )
                    .fillna(0)
                    .astype(int)
                )
                df_ctx["Transició"] = (
                    fb_m.astype(str) + "/" + fb_tot.astype(str)
                )

                ch2_m = (
                    pd.to_numeric(g_box["2ndCh(M)"], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )
                ch2_tot = (
                    pd.to_numeric(
                        g_box["2ndCh(M)"] + g_box["2ndCh(Miss)"],
                        errors="coerce",
                    )
                    .fillna(0)
                    .astype(int)
                )
                df_ctx["2a Oportunitat"] = (
                    ch2_m.astype(str) + "/" + ch2_tot.astype(str)
                )

                df_ctx["PER Totals"] = (
                    pd.to_numeric(g_box["Turnovers"], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )

                if "LTO" in g_box.columns:
                    df_ctx["Vives (LTO)"] = (
                        pd.to_numeric(g_box["LTO"], errors="coerce")
                        .fillna(0)
                        .astype(int)
                    )
                if "DTO" in g_box.columns:
                    df_ctx["Mortes (DTO)"] = (
                        pd.to_numeric(g_box["DTO"], errors="coerce")
                        .fillna(0)
                        .astype(int)
                    )

                df_ctx["Faltes Com."] = (
                    pd.to_numeric(g_box["Fouls"], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )
                df_ctx["Faltes Reb."] = (
                    pd.to_numeric(g_box["Fouls Drawn"], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )

                # Ordenació per dorsal numèric
                df_ctx["_dorsal_sort"] = (
                    df_ctx["#"].astype(str).str.replace("#", "").str.strip()
                )
                df_ctx["_dorsal_sort"] = pd.to_numeric(
                    df_ctx["_dorsal_sort"], errors="coerce"
                ).fillna(999)

                df_sorted = (
                    df_ctx.sort_values(by="_dorsal_sort", ascending=True)
                    .drop(columns=["_dorsal_sort"])
                    .reset_index(drop=True)
                )
                render_context_impact_charts(g_box, df_sorted, is_season=False, is_per_game=False)
                st.markdown("---")
                render_boxscore(df_sorted, "Context")

            elif box_mode == "Xarxa d'Assistències":
                df_rank, df_creadors, _ = get_assist_combos(pbp_df, box_df, selected_game_id)
                df_4f_chart = get_individual_four_factors(box_df, lineups_df, pbp_df, selected_game_id)

                if not df_rank.empty:
                    tot_ast = int(df_creadors["Assistències_Totals"].sum())
                    tot_pts_gen = int(df_creadors["Punts_Generats_Totals"].sum())
                    tot_t3 = int(df_creadors["T3_Generats"].sum())

                    m_a1, m_a2, m_a3 = st.columns(3)
                    m_a1.metric("Assistències Totals", f"{tot_ast}")
                    m_a2.metric("Punts Generats per Assistència", f"{tot_pts_gen} pts", delta=f"{(tot_pts_gen/tot_ast):.2f} pts/ast" if tot_ast > 0 else None)
                    m_a3.metric("Triples Assistits", f"{tot_t3}", delta=f"{tot_t3*3} pts via T3")
                    st.markdown("---")

                # NOU GRÀFIC DE BOMBOLLES
                render_offensive_impact_chart(g_box, df_creadors, df_4f_chart, is_season=False, is_per_game=False)

                if not df_rank.empty:
                    st.markdown("---")
                    st.markdown("##### Punts Totals Generats per Creador")
                    df_c_disp = df_creadors.rename(columns={"Assistències_Totals": "AST", "Punts_Generats_Totals": "PTS Generats", "T2_Generats": "T2 Assistits", "T3_Generats": "T3 Assistits"})
                    render_boxscore(df_c_disp, "Assistències")

                    st.markdown("<br>", unsafe_allow_html=True)
                    st.markdown("##### Connexions i Duos (Passador ➔ Anotador)")
                    df_r_disp = df_rank.rename(columns={"Assistències": "AST", "Punts_Generats": "PTS Generats", "T2": "T2 Assistits", "T3": "T3 Assistits"})
                    render_boxscore(df_r_disp, "Assistències")
                else:
                    st.info("No hi ha assistències registrades en aquest partit.")
            
            elif box_mode == "Rebot i 2a Oportunitat":
                df_reb = pd.DataFrame()
                df_reb["#"] = g_box["Player"]
                df_reb["Jugador"] = g_box["Name"]

                # 1. Rebots bàsics
                reb_o = pd.to_numeric(g_box["Off Reb"], errors="coerce").fillna(0).astype(int)
                reb_d = pd.to_numeric(g_box["Def Reb"], errors="coerce").fillna(0).astype(int)
                reb_t = reb_o + reb_d
                df_reb["REB_O"] = reb_o
                df_reb["REB_D"] = reb_d
                df_reb["REB_T"] = reb_t

                # 2. Minuts per calcular REB/Min (la variable que faltava)
                p_mp = g_box["MIN"].apply(parse_min_to_float)

                # 3. OREB% oficial de 4 Factors
                df_4f_ref_single = get_individual_four_factors(box_df, lineups_df, pbp_df, selected_game_id)
                oreb_map_single = dict(zip(df_4f_ref_single["#"].astype(str), df_4f_ref_single["3. OREB% (Rebot)"]))
                df_reb["OREB%"] = pd.to_numeric(df_reb["#"].astype(str).map(oreb_map_single), errors="coerce").fillna(0.0).round(1)

                # 4. Càlcul de REB/Min
                df_reb["REB/Min"] = np.round(np.where(p_mp > 0, reb_t / p_mp, 0.0), 2)

                # 5. Segona Oportunitat
                ch2_m = pd.to_numeric(g_box.get("2ndCh(M)", 0), errors="coerce").fillna(0).astype(int)
                ch2_miss = pd.to_numeric(g_box.get("2ndCh(Miss)", 0), errors="coerce").fillna(0).astype(int)
                ch2_tot = ch2_m + ch2_miss

                df_reb["2a Op. (A/I)"] = [f"{m}/{tot}" for m, tot in zip(ch2_m, ch2_tot)]
                df_reb["Pts 2a Op."] = ch2_m * 2
                df_reb["Fallades 2a Op."] = ch2_miss
                df_reb["% 2a Op."] = ((ch2_m / ch2_tot.replace(0, np.nan)) * 100.0).fillna(0.0)

                df_sorted = df_reb.sort_values(by=["REB_T", "REB_O"], ascending=False).reset_index(drop=True)
                render_rebound_impact_chart(g_box, df_reb, is_season=False, is_per_game=False)
                st.markdown("---")
                render_boxscore(df_sorted, "Rebot", is_per_game=False, is_totals_view=False)
        else:
            st.info("No hi ha dades de Boxscore disponibles.")

# -------------------------------------------------------------
    # 3. SECCIÓ QUINTETS I ON/OFF (PARTIT INDIVIDUAL)
    # -------------------------------------------------------------
    elif active_tab == "Quintets i On/Off":
        g_line = lineups_df[lineups_df["game_id"].astype(str) == str(selected_game_id)].copy()
        g_box = box_df[box_df["game_id"].astype(str) == str(selected_game_id)].copy()
        

        render_on_off_dashboard(g_line, g_box, key_prefix="single")
        
# --- MODO 2: TOTALS ACUMULATS DE LA TEMPORADA ---
else:
    valid_ids = filtered_games["game_id"].astype(str).tolist()
    num_partits = len(valid_ids)

    # Etiqueta dinàmica de filtres actius
    active_filters = [selected_comp]
    if selected_resultat != "Tots":
        active_filters.append(f"Resultat: {selected_resultat}")
    if selected_pista != "Tots":
        active_filters.append(f"Pista: {selected_pista}")
    if selected_month != "Tots els mesos":
        active_filters.append(f"Mes: {selected_month}")
    if custom_compare:
        active_filters.append("Partits Personalitzats")

    st.title(f"Totals Acumulats ({num_partits} partits)")
    st.caption(f"**Filtres actius:** {' • '.join(active_filters)}")

    # Dades acumulades de tots els partits seleccionats
    comp_box = box_df[box_df["game_id"].astype(str).isin(valid_ids)].copy()
    comp_lineups = (
        lineups_df[lineups_df["game_id"].astype(str).isin(valid_ids)].copy()
    )
    comp_adv = adv_df[adv_df["game_id"].astype(str).isin(valid_ids)].copy()
    comp_pbp = (
        pbp_df[pbp_df["game_id"].astype(str).isin(valid_ids)].copy()
        if pbp_df is not None and not pbp_df.empty
        else pd.DataFrame()
    )

    active_tab_season = st.segmented_control(
    "Navegació Acumulats",
    options=["Mètriques i 4 Factors", "4 Factors en Punts", "Box Score", "Quintets i On/Off"],
    default="Mètriques i 4 Factors",
    key="season_active_tab",
    label_visibility="collapsed",
)

    st.markdown("<br>", unsafe_allow_html=True)

    # -------------------------------------------------------------
    # 1. PESTAÑA: MÈTRIQUES, 4 FACTORS I EFICIÈNCIA (ACUMULATS)
    # -------------------------------------------------------------
    if active_tab_season == "Mètriques i 4 Factors":
        if not comp_lineups.empty or not comp_box.empty:

            def safe_col_sum(df, col):
                if col in df.columns:
                    return float(
                        pd.to_numeric(df[col], errors="coerce").fillna(0).sum()
                    )
                return 0.0

            # 1. SUMATORIS REALS D'ARGENTONA
            team_rim_m = int(safe_col_sum(comp_box, "RIM(M)"))
            team_rim_a = int(safe_col_sum(comp_box, "RIM(A)"))
            team_paint_m = int(safe_col_sum(comp_box, "PAINT(M)"))
            team_paint_a = int(safe_col_sum(comp_box, "PAINT(A)"))
            team_mr_m = int(safe_col_sum(comp_box, "MR(M)"))
            team_mr_a = int(safe_col_sum(comp_box, "MR(A)"))
            team_c3_m = int(safe_col_sum(comp_box, "C3(M)"))
            team_c3_a = int(safe_col_sum(comp_box, "C3(A)"))
            team_atb3_m = int(safe_col_sum(comp_box, "ATB3(M)"))
            team_atb3_a = int(safe_col_sum(comp_box, "ATB3(A)"))

            team_2pm = team_rim_m + team_paint_m + team_mr_m
            team_2pa = team_rim_a + team_paint_a + team_mr_a
            team_3pm = team_c3_m + team_atb3_m
            team_3pa = team_c3_a + team_atb3_a
            team_fgm = team_2pm + team_3pm
            team_fga = team_2pa + team_3pa

            team_ftm = int(safe_col_sum(comp_box, "FTM"))
            team_fta = int(safe_col_sum(comp_box, "FTA"))
            team_oreb = int(safe_col_sum(comp_box, "Off Reb"))
            team_dreb = int(safe_col_sum(comp_box, "Def Reb"))
            team_tov = int(safe_col_sum(comp_box, "Turnovers"))
            team_ast = int(safe_col_sum(comp_box, "Assists"))

            team_paint_pts = (team_rim_m + team_paint_m) * 2
            team_paint_fga = team_rim_a + team_paint_a
            team_nopaint_pts = team_mr_m * 2 + team_c3_m * 3 + team_atb3_m * 3
            team_nopaint_fga = team_mr_a + team_c3_a + team_atb3_a
            team_fg_pts = team_paint_pts + team_nopaint_pts
            team_pts = team_fg_pts + team_ftm

            # 2. SUMATORIS REALS DELS RIVALS (Des de l'acumulat oficial del Boxscore)
            season_opp_df = box_opp_df[box_opp_df["game_id"].astype(str).isin(valid_ids)]

            opp_rim_m = int(safe_col_sum(season_opp_df, "RIM(M)"))
            opp_rim_a = int(safe_col_sum(season_opp_df, "RIM(A)"))
            opp_paint_m = int(safe_col_sum(season_opp_df, "PAINT(M)"))
            opp_paint_a = int(safe_col_sum(season_opp_df, "PAINT(A)"))
            opp_mr_m = int(safe_col_sum(season_opp_df, "MR(M)"))
            opp_mr_a = int(safe_col_sum(season_opp_df, "MR(A)"))
            opp_c3_m = int(safe_col_sum(season_opp_df, "C3(M)"))
            opp_c3_a = int(safe_col_sum(season_opp_df, "C3(A)"))
            opp_atb3_m = int(safe_col_sum(season_opp_df, "ATB3(M)"))
            opp_atb3_a = int(safe_col_sum(season_opp_df, "ATB3(A)"))

            raw_o_2pm = int(safe_col_sum(season_opp_df, "2PM"))
            raw_o_2pa = int(safe_col_sum(season_opp_df, "2PA"))
            raw_o_3pm = int(safe_col_sum(season_opp_df, "3PM"))
            raw_o_3pa = int(safe_col_sum(season_opp_df, "3PA"))

            opp_2pm = raw_o_2pm if raw_o_2pa > 0 else (opp_rim_m + opp_paint_m + opp_mr_m)
            opp_2pa = raw_o_2pa if raw_o_2pa > 0 else (opp_rim_a + opp_paint_a + opp_mr_a)
            opp_3pm = raw_o_3pm if raw_o_3pa > 0 else (opp_c3_m + opp_atb3_m)
            opp_3pa = raw_o_3pa if raw_o_3pa > 0 else (opp_c3_a + opp_atb3_a)
            
            opp_fgm = opp_2pm + opp_3pm
            opp_fga = opp_2pa + opp_3pa

            opp_ftm = int(safe_col_sum(season_opp_df, "FTM"))
            opp_fta = int(safe_col_sum(season_opp_df, "FTA"))
            opp_oreb = int(safe_col_sum(season_opp_df, "Off Reb"))
            opp_dreb = int(safe_col_sum(season_opp_df, "Def Reb"))
            opp_tov = int(safe_col_sum(season_opp_df, "Turnovers"))

            opp_paint_pts = (opp_rim_m + opp_paint_m) * 2
            opp_paint_fga = opp_rim_a + opp_paint_a
            opp_nopaint_pts = opp_mr_m * 2 + opp_c3_m * 3 + opp_atb3_m * 3
            opp_nopaint_fga = opp_mr_a + opp_c3_a + opp_atb3_a
            opp_fg_pts = opp_2pm * 2 + opp_3pm * 3
            opp_pts = opp_fg_pts + opp_ftm

            # 3. 4 FACTORS PONDERATS
            efg_team = (
                ((team_fgm + 0.5 * team_3pm) / team_fga * 100)
                if team_fga > 0
                else 0.0
            )
            efg_opp = (
                ((opp_fgm + 0.5 * opp_3pm) / opp_fga * 100)
                if opp_fga > 0
                else 0.0
            )

            team_plays = float(team_fga + 0.44 * team_fta + team_tov)
            opp_plays = float(opp_fga + 0.44 * opp_fta + opp_tov)
            tov_team = (
                (team_tov / team_plays * 100) if team_plays > 0 else 0.0
            )
            tov_opp = (opp_tov / opp_plays * 100) if opp_plays > 0 else 0.0

            oreb_team = (
                (team_oreb / (team_oreb + opp_dreb) * 100)
                if (team_oreb + opp_dreb) > 0
                else 0.0
            )
            oreb_opp = (
                (opp_oreb / (opp_oreb + team_dreb) * 100)
                if (opp_oreb + team_dreb) > 0
                else 0.0
            )

            ft_rate_team = (team_ftm / team_fga) if team_fga > 0 else 0.0
            ft_rate_opp = (opp_ftm / opp_fga) if opp_fga > 0 else 0.0

            # 4. TARGETES KPI SUPERIORS (4 FACTORS)
            kpi1, kpi2, kpi3, kpi4 = st.columns(4)
            kpi1.metric(
                "1. Tir Efectiu (eFG%)",
                f"{efg_team:.1f}%",
                delta=f"{efg_team - efg_opp:+.1f}% vs Rivals",
            )
            kpi2.metric(
                "2. Control Pèrdues (TOV%)",
                f"{tov_team:.1f}%",
                delta=f"{tov_opp - tov_team:+.1f}% vs Rivals",
            )
            kpi3.metric(
                "3. Rebot Ofensiu (OREB%)",
                f"{oreb_team:.1f}%",
                delta=f"{oreb_team - oreb_opp:+.1f}% vs Rivals",
            )
            kpi4.metric(
                "4. Freqüència TL (FT Rate)",
                f"{ft_rate_team:.2f}",
                delta=f"{ft_rate_team - ft_rate_opp:+.2f} vs Rivals",
            )

            st.markdown("---")

            # 5. VOLUMS DE LLANÇAMENT
            st.subheader("Volums de Llançament de la Temporada")
            col_v1, col_v2 = st.columns(2)

            with col_v1:
                pct_2p = (team_2pm / team_2pa * 100) if team_2pa > 0 else 0.0
                pct_3p = (team_3pm / team_3pa * 100) if team_3pa > 0 else 0.0
                pct_ft = (team_ftm / team_fta * 100) if team_fta > 0 else 0.0
                pct_fg = (team_fgm / team_fga * 100) if team_fga > 0 else 0.0
                pct_3par = (team_3pa / team_fga * 100) if team_fga > 0 else 0.0
                team_tsa = team_fga + 0.44 * team_fta
                team_pts_vol = team_2pm * 2 + team_3pm * 3 + team_ftm
                team_ts_pct = (team_pts_vol / (2.0 * team_tsa) * 100) if team_tsa > 0 else 0.0

                df_vol_team = pd.DataFrame(
                    [
                        {
                            "Concepte": "Tirs de Camp Totals (TC)",
                            "Encertats / Intentats": f"{team_fgm} / {team_fga}",
                            "Percentatge": f"{pct_fg:.1f}%",
                            "Mitjana / Partit": f"{team_fga/num_partits:.1f} tirs",
                        },
                        {
                            "Concepte": "Tirs de 2 Punts (T2)",
                            "Encertats / Intentats": f"{team_2pm} / {team_2pa}",
                            "Percentatge": f"{pct_2p:.1f}%",
                            "Mitjana / Partit": f"{team_2pa/num_partits:.1f} tirs",
                        },
                        {
                            "Concepte": "Triples (T3)",
                            "Encertats / Intentats": f"{team_3pm} / {team_3pa}",
                            "Percentatge": f"{pct_3p:.1f}%",
                            "Mitjana / Partit": f"{team_3pa/num_partits:.1f} tirs",
                        },
                        {
                            "Concepte": "Tirs Lliures (TL)",
                            "Encertats / Intentats": f"{team_ftm} / {team_fta}",
                            "Percentatge": f"{pct_ft:.1f}%",
                            "Mitjana / Partit": f"{team_fta/num_partits:.1f} TL",
                        },
                        {
                            "Concepte": "Ràtio de Triples (3PAr)",
                            "Encertats / Intentats": f"{team_3pa} / {team_fga}",
                            "Percentatge": f"{pct_3par:.1f}%",
                            "Mitjana / Partit": f"{pct_3par:.1f}% dels TC",
                        },
                        {
                            "Concepte": "True Shooting (TSA)",
                            "Encertats / Intentats": f"{team_tsa:.1f} TSA",
                            "Percentatge": f"{team_ts_pct:.1f}%",
                            "Mitjana / Partit": f"{team_tsa/num_partits:.1f} TSA",
                        },
                    ]
                )
                st.markdown("##### Volums Argentona")
                st.dataframe(
                    df_vol_team, use_container_width=True, hide_index=True
                )

            with col_v2:
                opp_pct_2p = (opp_2pm / opp_2pa * 100) if opp_2pa > 0 else 0.0
                opp_pct_3p = (opp_3pm / opp_3pa * 100) if opp_3pa > 0 else 0.0
                opp_pct_ft = (opp_ftm / opp_fta * 100) if opp_fta > 0 else 0.0
                opp_pct_fg = (opp_fgm / opp_fga * 100) if opp_fga > 0 else 0.0
                opp_pct_3par = (opp_3pa / opp_fga * 100) if opp_fga > 0 else 0.0
                opp_tsa = opp_fga + 0.44 * opp_fta
                opp_pts_vol = opp_2pm * 2 + opp_3pm * 3 + opp_ftm
                opp_ts_pct = (opp_pts_vol / (2.0 * opp_tsa) * 100) if opp_tsa > 0 else 0.0

                df_vol_opp = pd.DataFrame(
                    [
                        {
                            "Concepte": "Tirs de Camp Totals (TC)",
                            "Encertats / Intentats": f"{opp_fgm} / {opp_fga}",
                            "Percentatge": f"{opp_pct_fg:.1f}%",
                            "Mitjana / Partit": f"{opp_fga/num_partits:.1f} tirs",
                        },
                        {
                            "Concepte": "Tirs de 2 Punts (T2)",
                            "Encertats / Intentats": f"{opp_2pm} / {opp_2pa}",
                            "Percentatge": f"{opp_pct_2p:.1f}%",
                            "Mitjana / Partit": f"{opp_2pa/num_partits:.1f} tirs",
                        },
                        {
                            "Concepte": "Triples (T3)",
                            "Encertats / Intentats": f"{opp_3pm} / {opp_3pa}",
                            "Percentatge": f"{opp_pct_3p:.1f}%",
                            "Mitjana / Partit": f"{opp_3pa/num_partits:.1f} tirs",
                        },
                        {
                            "Concepte": "Tirs Lliures (TL)",
                            "Encertats / Intentats": f"{opp_ftm} / {opp_fta}",
                            "Percentatge": f"{opp_pct_ft:.1f}%",
                            "Mitjana / Partit": f"{opp_fta/num_partits:.1f} TL",
                        },
                        {
                            "Concepte": "Ràtio de Triples (3PAr)",
                            "Encertats / Intentats": f"{opp_3pa} / {opp_fga}",
                            "Percentatge": f"{opp_pct_3par:.1f}%",
                            "Mitjana / Partit": f"{opp_pct_3par:.1f}% dels TC",
                        },
                        {
                            "Concepte": "True Shooting (TSA)",
                            "Encertats / Intentats": f"{opp_tsa:.1f} TSA",
                            "Percentatge": f"{opp_ts_pct:.1f}%",
                            "Mitjana / Partit": f"{opp_tsa/num_partits:.1f} TSA",
                        },
                    ]
                )
                st.markdown("##### Volums Rivals")
                st.dataframe(
                    df_vol_opp, use_container_width=True, hide_index=True
                )

            st.markdown("---")

            # 6. TAULA ÚNICA DELS 4 FACTORS
            win_efg_s = efg_team > efg_opp
            win_tov_s = tov_team < tov_opp
            win_oreb_s = oreb_team > oreb_opp
            win_ft_s = ft_rate_team > ft_rate_opp
            factors_guanyats_s = sum(
                [win_efg_s, win_tov_s, win_oreb_s, win_ft_s]
            )

            st.subheader(
                f"Els 4 Factors Reals de la Temporada — Balanç: {factors_guanyats_s}/4 Guanyats"
            )

            df_ff_unified_season = pd.DataFrame(
                [
                    {
                        "Factor": "1. Tir Efectiu (eFG%)",
                        "Atac Argentona": f"{efg_team:.1f}%",
                        "Defensa (Rivals)": f"{efg_opp:.1f}%",
                        "Diferencial Net": f"{efg_team - efg_opp:+.1f}%",
                    },
                    {
                        "Factor": "2. Control de Pèrdues (TOV%)",
                        "Atac Argentona": f"{tov_team:.1f}%",
                        "Defensa (Rivals)": f"{tov_opp:.1f}%",
                        "Diferencial Net": f"{tov_opp - tov_team:+.1f}%",
                    },
                    {
                        "Factor": "3. Rebot Ofensiu (OREB%)",
                        "Atac Argentona": f"{oreb_team:.1f}%",
                        "Defensa (Rivals)": f"{oreb_opp:.1f}%",
                        "Diferencial Net": f"{oreb_team - oreb_opp:+.1f}%",
                    },
                    {
                        "Factor": "4. Freqüència TL (FT Rate)",
                        "Atac Argentona": f"{ft_rate_team:.2f}",
                        "Defensa (Rivals)": f"{ft_rate_opp:.2f}",
                        "Diferencial Net": f"{ft_rate_team - ft_rate_opp:+.2f}",
                    },
                ]
            )

            render_four_factors_table(
                df_ff_unified_season, [win_efg_s, win_tov_s, win_oreb_s, win_ft_s]
            )

            st.markdown("---")

            # 7. TARGETES D'EFICIÈNCIA GLOBAL (Dades reals de quintets unificades)
            if not comp_lineups.empty:
                st_season_real = aggregate_lineup_data(comp_lineups)
                norm_poss_tot = st_season_real.get("poss", 0)
                norm_poss_game = norm_poss_tot / num_partits if num_partits > 0 else 0.0
                pace_season = norm_poss_game
                season_oer = st_season_real.get("oer", 0)
                season_der = st_season_real.get("der", 0)
                season_net = st_season_real.get("net_rtg", season_oer - season_der)
            else:
                norm_poss_tot = 1.0
                norm_poss_game = 0.0
                pace_season = 0.0
                season_oer = 0.0
                season_der = 0.0
                season_net = 0.0

            ppg_team = team_pts / num_partits if num_partits > 0 else 0.0
            ppg_opp = opp_pts / num_partits if num_partits > 0 else 0.0

            st.subheader("Eficiència Global de la Temporada")
            c_pace_s, c_oer_s, c_der_s = st.columns(3)
            c_pace_s.metric(
                "Ritme de Joc (Pace a 40 min)",
                f"{pace_season:.1f} poss",
                delta=f"{norm_poss_game:.1f} poss/partit",
            )
            c_oer_s.metric(
                "OER (Eficiència Ofensiva)",
                f"{season_oer:.1f} pts/100",
                delta=f"{season_net:+.1f} Net Rating",
            )
            c_der_s.metric(
                "DER (Eficiència Defensiva)",
                f"{season_der:.1f} pts/100",
                delta=f"{season_oer - season_der:+.1f} marge",
            )

            st.markdown("---")

            # 8. TAULA DE DESGLOSSAMENT D'EFICIÈNCIA ACUMULADA (14 FILES FIXES)
            st.subheader("Desglossament d'Eficiència de Tir i Joc")
            col_table, _ = st.columns([3, 1])

            with col_table:
                pps_team_real = (
                    (team_fg_pts / team_fga) if team_fga > 0 else 0.0
                )
                pps_opp_real = (opp_fg_pts / opp_fga) if opp_fga > 0 else 0.0

                paint_pps_t = (
                    (team_paint_pts / team_paint_fga)
                    if team_paint_fga > 0
                    else 0.0
                )
                paint_pps_o = (
                    (opp_paint_pts / opp_paint_fga) if opp_paint_fga > 0 else 0.0
                )

                nopaint_pps_t = (
                    (team_nopaint_pts / team_nopaint_fga)
                    if team_nopaint_fga > 0
                    else 0.0
                )
                nopaint_pps_o = (
                    (opp_nopaint_pts / opp_nopaint_fga)
                    if opp_nopaint_fga > 0
                    else 0.0
                )

                # Cercar sumatoris d'Advanced Metrics
                def get_adv_sum(metric_patterns):
                    t_val = 0.0
                    o_val = 0.0
                    for _, r in comp_adv.iterrows():
                        m_l = str(r["Metric"]).lower()
                        if any(p.lower() in m_l for p in metric_patterns):
                            try:
                                t_val += float(r["Team_Value"])
                                o_val += float(r["Opp_Value"])
                            except Exception:
                                pass
                    return t_val, o_val

                # Extreure valors acumulats
                fb_pps_t_sum, fb_pps_o_sum = get_adv_sum(
                    ["fastbreak pps", "transició pps"]
                )
                half_pps_t_sum, half_pps_o_sum = get_adv_sum(
                    ["half-court pps", "estàtic", "estatic"]
                )
                pt_t_sum, pt_o_sum = get_adv_sum(
                    ["total paint touches", "tocs a pintura"]
                )
                pto_t_sum, pto_o_sum = get_adv_sum(
                    ["points off live to", "pts off to", "points off"]
                )
                lto_t_sum, lto_o_sum = get_adv_sum(["live turnovers", "lto"])
                dto_t_sum, dto_o_sum = get_adv_sum(["dead turnovers", "dto"])
                fb_t_sum, fb_o_sum = get_adv_sum(
                    ["total fastbreaks", "transicions totals"]
                )
                ch2_t_sum, ch2_o_sum = get_adv_sum(
                    ["2nd chance points", "2a oportunitat"]
                )
                kills_t_sum, kills_o_sum = get_adv_sum(
                    ["defensive kills", "kills"]
                )
                stocks_t_sum, stocks_o_sum = get_adv_sum(
                    ["stocks", "steals + blocks"]
                )

                # Calcular mitjanes per partit (amb fallback per partit a Advanced Metrics)
                pbp_stats_s = compute_pbp_advanced_stats(comp_pbp, game_id=None)
                n_p = float(num_partits) if num_partits > 0 else 1.0

                fb_pps_t_list, fb_pps_o_list = [], []
                hc_pps_t_list, hc_pps_o_list = [], []
                pto_t_tot, pto_o_tot = 0.0, 0.0
                lto_t_tot, lto_o_tot = 0.0, 0.0
                dto_t_tot, dto_o_tot = 0.0, 0.0

                def _g_adv(d, pats, exclude=None):
                    for k, v in d.items():
                        kl = str(k).lower()
                        if exclude and exclude in kl:
                            continue
                        if any(p in kl for p in pats):
                            val_str = str(v).replace(",", ".").strip()
                            m_num = re.search(r"[-+]?\d*\.?\d+", val_str)
                            if m_num:
                                try:
                                    val = float(m_num.group())
                                    if not np.isnan(val):
                                        return val
                                except Exception:
                                    pass
                    return 0.0

                for gid in valid_ids:
                    pbp_g = compute_pbp_advanced_stats(comp_pbp, gid)
                    ga_g = comp_adv[comp_adv["game_id"].astype(str) == str(gid)]
                    adv_t_g = dict(zip(ga_g["Metric"], ga_g["Team_Value"]))
                    adv_o_g = dict(zip(ga_g["Metric"], ga_g["Opp_Value"]))

                    pto_t_tot += pbp_g.get("pts_off_to_t", 0.0) or _g_adv(adv_t_g, ["points off live to", "pts off to", "points off"])
                    pto_o_tot += pbp_g.get("pts_off_to_o", 0.0) or _g_adv(adv_o_g, ["points off live to", "pts off to", "points off"])
                    lto_t_tot += pbp_g.get("lto_t", 0.0) or _g_adv(adv_t_g, ["live turnovers", "lto"], exclude="off")
                    lto_o_tot += pbp_g.get("lto_o", 0.0) or _g_adv(adv_o_g, ["live turnovers", "lto"], exclude="off")
                    dto_t_tot += pbp_g.get("dto_t", 0.0) or _g_adv(adv_t_g, ["dead turnovers", "dto"], exclude="off")
                    dto_o_tot += pbp_g.get("dto_o", 0.0) or _g_adv(adv_o_g, ["dead turnovers", "dto"], exclude="off")

                    v_fb_t = _g_adv(adv_t_g, ["fastbreak", "fast break", "fast-break", "transició", "transicio", "transition", "contraatac"], exclude="total")
                    v_fb_o = _g_adv(adv_o_g, ["fastbreak", "fast break", "fast-break", "transició", "transicio", "transition", "contraatac"], exclude="total")
                    v_hc_t = _g_adv(adv_t_g, ["half-court", "half court", "halfcourt", "estàtic", "estatic", "5c5", "5v5"], exclude="total")
                    v_hc_o = _g_adv(adv_o_g, ["half-court", "half court", "halfcourt", "estàtic", "estatic", "5c5", "5v5"], exclude="total")
                    if v_fb_t > 0: fb_pps_t_list.append(v_fb_t)
                    if v_fb_o > 0: fb_pps_o_list.append(v_fb_o)
                    if v_hc_t > 0: hc_pps_t_list.append(v_hc_t)
                    if v_hc_o > 0: hc_pps_o_list.append(v_hc_o)

                fb_pps_t_s = pbp_stats_s.get("fb_pps_t", 0.0) or (sum(fb_pps_t_list) / len(fb_pps_t_list) if fb_pps_t_list else 0.0)
                fb_pps_o_s = pbp_stats_s.get("fb_pps_o", 0.0) or (sum(fb_pps_o_list) / len(fb_pps_o_list) if fb_pps_o_list else 0.0)
                hc_pps_t_s = pbp_stats_s.get("hc_pps_t", 0.0) or (sum(hc_pps_t_list) / len(hc_pps_t_list) if hc_pps_t_list else 0.0)
                hc_pps_o_s = pbp_stats_s.get("hc_pps_o", 0.0) or (sum(hc_pps_o_list) / len(hc_pps_o_list) if hc_pps_o_list else 0.0)

                table_rows_season = [
                    (
                        "Marcador del Partit",
                        f"{ppg_team:.1f} ({int(team_pts)} pts)",
                        f"{ppg_opp:.1f} ({int(opp_pts)} pts)",
                        ppg_team,
                        ppg_opp,
                        abs(ppg_team - ppg_opp) >= 2.0,
                        False,
                    ),
                    (
                        "Punts de Tir de Camp per Intent (PPS en joc)",
                        f"{pps_team_real:.2f}",
                        f"{pps_opp_real:.2f}",
                        pps_team_real,
                        pps_opp_real,
                        abs(pps_team_real - pps_opp_real) >= 0.15,
                        False,
                    ),
                    (
                        "PPS amb Toc a Pintura",
                        f"{paint_pps_t:.2f}",
                        f"{paint_pps_o:.2f}",
                        paint_pps_t,
                        paint_pps_o,
                        abs(paint_pps_t - paint_pps_o) >= 0.15,
                        False,
                    ),
                    (
                        "PPS sense Toc a Pintura",
                        f"{nopaint_pps_t:.2f}",
                        f"{nopaint_pps_o:.2f}",
                        nopaint_pps_t,
                        nopaint_pps_o,
                        abs(nopaint_pps_t - nopaint_pps_o) >= 0.15,
                        False,
                    ),
                    (
                        "PPS en Transició (Contraatac)",
                        f"{fb_pps_t_s:.2f}",
                        f"{fb_pps_o_s:.2f}",
                        fb_pps_t_s,
                        fb_pps_o_s,
                        abs(fb_pps_t_s - fb_pps_o_s) >= 0.15,
                        False,
                    ),
                    (
                        "PPS en Atac Estàtic (5c5)",
                        f"{hc_pps_t_s:.2f}",
                        f"{hc_pps_o_s:.2f}",
                        hc_pps_t_s,
                        hc_pps_o_s,
                        abs(hc_pps_t_s - hc_pps_o_s) >= 0.15,
                        False,
                    ),
                    (
                        "Punts de Pèrdua Viva (PTS OFF TO)",
                        f"{(pto_t_tot / n_p):.1f} ({int(round(pto_t_tot))})",
                        f"{(pto_o_tot / n_p):.1f} ({int(round(pto_o_tot))})",
                        pto_t_tot / n_p,
                        pto_o_tot / n_p,
                        abs(pto_t_tot - pto_o_tot) / n_p >= 2.0,
                        False,
                    ),
                    (
                        "Pèrdues Vives (LTO)",
                        f"{(lto_t_tot / n_p):.1f} ({int(round(lto_t_tot))})",
                        f"{(lto_o_tot / n_p):.1f} ({int(round(lto_o_tot))})",
                        lto_t_tot / n_p,
                        lto_o_tot / n_p,
                        abs(lto_t_tot - lto_o_tot) / n_p >= 1.5,
                        True,
                    ),
                    (
                        "Pèrdues Mortes (DTO)",
                        f"{(dto_t_tot / n_p):.1f} ({int(round(dto_t_tot))})",
                        f"{(dto_o_tot / n_p):.1f} ({int(round(dto_o_tot))})",
                        dto_t_tot / n_p,
                        dto_o_tot / n_p,
                        abs(dto_t_tot - dto_o_tot) / n_p >= 1.5,
                        True,
                    ),
                    (
                        "Transicions Totals",
                        f"{(fb_t_sum/n_p):.1f} ({int(fb_t_sum)})",
                        f"{(fb_o_sum/n_p):.1f} ({int(fb_o_sum)})",
                        fb_t_sum / n_p,
                        fb_o_sum / n_p,
                        abs(fb_t_sum - fb_o_sum) / n_p >= 2.0,
                        False,
                    ),
                    (
                        "Punts de 2a Oportunitat",
                        f"{(ch2_t_sum/n_p):.1f} ({int(ch2_t_sum)})",
                        f"{(ch2_o_sum/n_p):.1f} ({int(ch2_o_sum)})",
                        ch2_t_sum / n_p,
                        ch2_o_sum / n_p,
                        abs(ch2_t_sum - ch2_o_sum) / n_p >= 2.0,
                        False,
                    ),
                    (
                        "Kills Defensius (3 Aturades Seguidas)",
                        f"{(kills_t_sum/n_p):.1f} ({int(kills_t_sum)})",
                        f"{(kills_o_sum/n_p):.1f} ({int(kills_o_sum)})",
                        kills_t_sum / n_p,
                        kills_o_sum / n_p,
                        abs(kills_t_sum - kills_o_sum) / n_p >= 1.5,
                        False,
                    ),
                    (
                        "Stocks (Recuperacions + Taps)",
                        f"{(stocks_t_sum/n_p):.1f} ({int(stocks_t_sum)})",
                        f"{(stocks_o_sum/n_p):.1f} ({int(stocks_o_sum)})",
                        stocks_t_sum / n_p,
                        stocks_o_sum / n_p,
                        abs(stocks_t_sum - stocks_o_sum) / n_p >= 2.0,
                        False,
                    ),
                ]

                rows_s_disp = []
                styles_s_disp = []

                for (
                    m_nom,
                    tv_str,
                    ov_str,
                    tv_num,
                    ov_num,
                    is_outlier,
                    lower_is_better,
                ) in table_rows_season:
                    if not is_outlier or tv_num == ov_num:
                        uem_css, riv_css = STYLE_NEUTRAL, STYLE_NEUTRAL
                    elif lower_is_better:
                        if tv_num < ov_num:
                            uem_css, riv_css = STYLE_RED, STYLE_BLUE
                        else:
                            uem_css, riv_css = STYLE_BLUE, STYLE_RED
                    else:
                        if tv_num > ov_num:
                            uem_css, riv_css = STYLE_RED, STYLE_BLUE
                        else:
                            uem_css, riv_css = STYLE_BLUE, STYLE_RED

                    rows_s_disp.append(
                        {"Mètrica": m_nom, "Argentona": tv_str, "Rivals": ov_str}
                    )
                    styles_s_disp.append((uem_css, riv_css))

                df_display_season = pd.DataFrame(rows_s_disp)

                def apply_text_styles_season(df):
                    css_df = pd.DataFrame("", index=df.index, columns=df.columns)
                    for i, (uem_css, riv_css) in enumerate(styles_s_disp):
                        css_df.loc[i, "Argentona"] = uem_css
                        css_df.loc[i, "Rivals"] = riv_css
                    return css_df

                table_height = (len(df_display_season) + 1) * 36 + 3
                st.dataframe(
                    df_display_season.style.apply(
                        apply_text_styles_season, axis=None
                    ),
                    height=table_height,
                    use_container_width=True,
                    hide_index=True,
                )
    elif active_tab_season == "4 Factors en Punts":
        render_four_factors_points_tab(
        valid_ids, filtered_games, box_df, box_opp_df, adv_df, lineups_df, is_season=True, key_prefix="season"
    )
    # -------------------------------------------------------------
    # 2. SECCIÓ BOX SCORE (TOTALS ACUMULATS)
    # -------------------------------------------------------------
    elif active_tab_season == "Box Score":
        comp_box = box_df[box_df["game_id"].astype(str).isin(valid_ids)].copy()
        comp_lineups = lineups_df[lineups_df["game_id"].astype(str).isin(valid_ids)].copy()

        if not comp_box.empty and "Name" in comp_box.columns:
            is_team_row_s = (
                comp_box["Player"].astype(str).str.lower().isin(["team", "totals", "total", "opponent", "rival", "equip"])
                | comp_box["Name"].astype(str).str.lower().str.contains("team|total|opponent|equip|rival", na=False)
            )
            comp_box = comp_box[~is_team_row_s].copy()

            # 1. Convertim els minuts partit a partit
            comp_box["_min_num"] = comp_box["MIN"].apply(parse_min_to_float)

            # Càlcul del màxim real de minuts jugats per un jugador
            p_mins_tot = comp_box.groupby(["Player", "Name"])["_min_num"].sum()
            max_m = int(p_mins_tot.max()) if not p_mins_tot.empty else 40

            # 2. Controls: NOU TOGGLE + SLIDER CORREGIT
            col_calc_mode, col_b_filt = st.columns([1.2, 1.8])
            with col_calc_mode:
                calc_mode = st.segmented_control(
                    "Format de Dades",
                    options=["Totals Acumulats", "Mitjanes per Partit"],
                    default="Totals Acumulats",
                    key="season_calc_mode_toggle",
                )
                is_pg = (calc_mode == "Mitjanes per Partit")

            with col_b_filt:
                min_m_filt = st.slider(
                    f"Minuts totals mínims a la temporada (0 a {max_m})",
                    min_value=0,
                    max_value=max(max_m, 10),
                    value=0,
                    step=5,
                    key="season_box_min_slider",
                )

            box_mode_s = st.segmented_control(
                "Tipus d'Estadística Acumulada",
                options=["Tradicional", "Tir per Zones", "4 Factors Individuals", "Accions Defensives", "Impacte i Context", "Xarxa d'Assistències", "Rebot i 2a Oportunitat"],
                default="Tradicional",
                key="box_mode_selector_season",
            )
            st.markdown("<br>", unsafe_allow_html=True)

            # Funció auxiliar segura per evitar qualsevol KeyError si falta una columna
            def safe_agg(col_name, agg_func="sum"):
                if col_name in comp_box.columns:
                    return (col_name, agg_func)
                return ("Points", "count")  # Columna dummy que sabem que existeix sempre

            # 3. Agrupació segura
            p_agg = (
                comp_box.groupby(["Player", "Name"])
                .agg(
                    PJ=("game_id", "nunique") if "game_id" in comp_box.columns else ("Player", "count"),
                    MIN_TOT=("_min_num", "sum"),
                    PTS=safe_agg("Points"),
                    T2M=safe_agg("2PM"),
                    T2A=safe_agg("2PA"),
                    T3M=safe_agg("3PM"),
                    T3A=safe_agg("3PA"),
                    FTM=safe_agg("FTM"),
                    FTA=safe_agg("FTA"),
                    RIM_M=safe_agg("RIM(M)"),
                    RIM_A=safe_agg("RIM(A)"),
                    PAINT_M=safe_agg("PAINT(M)"),
                    PAINT_A=safe_agg("PAINT(A)"),
                    MR_M=safe_agg("MR(M)"),       # Aquí hi havia l'error amb "MR(MR)"
                    MR_A=safe_agg("MR(A)"),
                    C3_M=safe_agg("C3(M)"),
                    C3_A=safe_agg("C3(A)"),
                    ATB3_M=safe_agg("ATB3(M)"),
                    ATB3_A=safe_agg("ATB3(A)"),
                    FBM=safe_agg("FB(M)"),
                    FBMiss=safe_agg("FB(Miss)"),
                    Ch2M=safe_agg("2ndCh(M)"),
                    Ch2Miss=safe_agg("2ndCh(Miss)"),
                    REB_O=safe_agg("Off Reb"),
                    REB_D=safe_agg("Def Reb"),
                    AST=safe_agg("Assists"),
                    REC=safe_agg("Steals"),
                    TAP=safe_agg("Blocks"),
                    PER=safe_agg("Turnovers"),
                    FAL=safe_agg("Fouls"),
                    F_REC=safe_agg("Fouls Drawn"),
                )
                .reset_index()
            )

            # 4. FILTRE DIRECTE SOBRE LA TAULA FINAL (Això soluciona el problema de l'Armando)
            p_agg = p_agg[p_agg["MIN_TOT"] >= min_m_filt].reset_index(drop=True)

            # Taula filtrada per a passar a funcions auxiliars externes
            valid_p_set = set(zip(p_agg["Player"].astype(str), p_agg["Name"].astype(str)))
            comp_box_filtered = comp_box[comp_box.apply(lambda r: (str(r["Player"]), str(r["Name"])) in valid_p_set, axis=1)].copy()

            if box_mode_s == "Tradicional":
                df_trad_s = pd.DataFrame()
                df_trad_s["#"] = p_agg["Player"]
                df_trad_s["Jugador"] = p_agg["Name"]
                df_trad_s["PJ"] = p_agg["PJ"].astype(int)

                pj = p_agg["PJ"].replace(0, np.nan)
                
                if is_pg:
                    df_trad_s["MIN/P"] = (p_agg["MIN_TOT"] / pj).round(1)
                else:
                    df_trad_s["MIN"] = p_agg["MIN_TOT"].round(1)

                pts = pd.to_numeric(p_agg["PTS"], errors="coerce").fillna(0)
                if is_pg:
                    df_trad_s["PTS/P"] = (pts / pj).round(1)
                else:
                    df_trad_s["PTS"] = pts.astype(int)
                    df_trad_s["PPP"] = (pts / pj).fillna(0.0).round(1)

                t2m = pd.to_numeric(p_agg["T2M"], errors="coerce").fillna(0)
                t2a = pd.to_numeric(p_agg["T2A"], errors="coerce").fillna(0)
                if is_pg:
                    df_trad_s["T2 (A/I)"] = (t2m / pj).round(1).astype(str) + "/" + (t2a / pj).round(1).astype(str)
                else:
                    df_trad_s["T2 (A/I)"] = t2m.astype(int).astype(str) + "/" + t2a.astype(int).astype(str)
                df_trad_s["%T2"] = ((t2m / t2a.replace(0, np.nan)) * 100.0).fillna(0.0)

                t3m = pd.to_numeric(p_agg["T3M"], errors="coerce").fillna(0)
                t3a = pd.to_numeric(p_agg["T3A"], errors="coerce").fillna(0)
                if is_pg:
                    df_trad_s["T3 (A/I)"] = (t3m / pj).round(1).astype(str) + "/" + (t3a / pj).round(1).astype(str)
                else:
                    df_trad_s["T3 (A/I)"] = t3m.astype(int).astype(str) + "/" + t3a.astype(int).astype(str)
                df_trad_s["%T3"] = ((t3m / t3a.replace(0, np.nan)) * 100.0).fillna(0.0)

                ftm = pd.to_numeric(p_agg["FTM"], errors="coerce").fillna(0)
                fta = pd.to_numeric(p_agg["FTA"], errors="coerce").fillna(0)
                if is_pg:
                    df_trad_s["TL (A/I)"] = (ftm / pj).round(1).astype(str) + "/" + (fta / pj).round(1).astype(str)
                else:
                    df_trad_s["TL (A/I)"] = ftm.astype(int).astype(str) + "/" + fta.astype(int).astype(str)
                df_trad_s["%TL"] = ((ftm / fta.replace(0, np.nan)) * 100.0).fillna(0.0)

                reb_o = pd.to_numeric(p_agg["REB_O"], errors="coerce").fillna(0)
                reb_d = pd.to_numeric(p_agg["REB_D"], errors="coerce").fillna(0)
                reb_t = reb_o + reb_d
                ast = pd.to_numeric(p_agg["AST"], errors="coerce").fillna(0)
                rec = pd.to_numeric(p_agg["REC"], errors="coerce").fillna(0)
                tap = pd.to_numeric(p_agg["TAP"], errors="coerce").fillna(0)
                per = pd.to_numeric(p_agg["PER"], errors="coerce").fillna(0)
                fal = pd.to_numeric(p_agg["FAL"], errors="coerce").fillna(0)
                f_rec = pd.to_numeric(p_agg["F_REC"], errors="coerce").fillna(0)

                if is_pg:
                    df_trad_s["REB_O"] = (reb_o / pj).round(1)
                    df_trad_s["REB_D"] = (reb_d / pj).round(1)
                    df_trad_s["REB_T"] = (reb_t / pj).round(1)
                    df_trad_s["AST"] = (ast / pj).round(1)
                    df_trad_s["REC"] = (rec / pj).round(1)
                    df_trad_s["TAP"] = (tap / pj).round(1)
                    df_trad_s["PER"] = (per / pj).round(1)
                    df_trad_s["FAL"] = (fal / pj).round(1)
                    df_trad_s["F_REC"] = (f_rec / pj).round(1)
                else:
                    df_trad_s["REB_O"] = reb_o.astype(int)
                    df_trad_s["REB_D"] = reb_d.astype(int)
                    df_trad_s["REB_T"] = reb_t.astype(int)
                    df_trad_s["AST"] = ast.astype(int)
                    df_trad_s["REC"] = rec.astype(int)
                    df_trad_s["TAP"] = tap.astype(int)
                    df_trad_s["PER"] = per.astype(int)
                    df_trad_s["FAL"] = fal.astype(int)
                    df_trad_s["F_REC"] = f_rec.astype(int)

                positius = pts + reb_t + ast + rec + tap + f_rec
                negatius = (t2a - t2m) + (t3a - t3m) + (fta - ftm) + per + fal
                val_tot = positius - negatius
                if is_pg:
                    df_trad_s["VAL/P"] = (val_tot / pj).fillna(0.0).round(1)
                else:
                    df_trad_s["VAL"] = val_tot.astype(int)
                    df_trad_s["VPP"] = (val_tot / pj).fillna(0.0).round(1)

                df_trad_s["_dorsal_sort"] = pd.to_numeric(df_trad_s["#"].astype(str).str.replace("#", "").str.strip(), errors="coerce").fillna(999)
                df_sorted = df_trad_s.sort_values(by="_dorsal_sort", ascending=True).drop(columns=["_dorsal_sort"]).reset_index(drop=True)
                render_boxscore(df_sorted, "Tradicional", is_per_game=is_pg, is_totals_view=(not is_pg))
                render_rotation_distribution_chart(
                 comp_box,
                 filtered_games[filtered_games["game_id"].astype(str).isin(valid_ids)],
                 is_season=True,
                 key_prefix="season",
             )
                
                
            elif box_mode_s == "Tir per Zones":
                df_shots_s = pd.DataFrame()
                df_shots_s["#"] = p_agg["Player"]
                df_shots_s["Jugador"] = p_agg["Name"]
                df_shots_s["PJ"] = p_agg["PJ"].astype(int)
                pj = p_agg["PJ"].replace(0, np.nan)

                if is_pg:
                    df_shots_s["PTS/P"] = (pd.to_numeric(p_agg["PTS"], errors="coerce").fillna(0) / pj).round(1)
                    df_shots_s["Aro (Rim)"] = (p_agg["RIM_M"] / pj).round(1).astype(str) + "/" + (p_agg["RIM_A"] / pj).round(1).astype(str)
                    df_shots_s["Pintura (Paint)"] = (p_agg["PAINT_M"] / pj).round(1).astype(str) + "/" + (p_agg["PAINT_A"] / pj).round(1).astype(str)
                    df_shots_s["Mitja Distància (MR)"] = (p_agg["MR_M"] / pj).round(1).astype(str) + "/" + (p_agg["MR_A"] / pj).round(1).astype(str)
                    df_shots_s["Triple Cantonada (C3)"] = (p_agg["C3_M"] / pj).round(1).astype(str) + "/" + (p_agg["C3_A"] / pj).round(1).astype(str)
                    df_shots_s["Triple Frontal (ATB3)"] = (p_agg["ATB3_M"] / pj).round(1).astype(str) + "/" + (p_agg["ATB3_A"] / pj).round(1).astype(str)
                else:
                    df_shots_s["PTS"] = p_agg["PTS"].astype(int)
                    df_shots_s["Aro (Rim)"] = p_agg["RIM_M"].astype(int).astype(str) + "/" + p_agg["RIM_A"].astype(int).astype(str)
                    df_shots_s["Pintura (Paint)"] = p_agg["PAINT_M"].astype(int).astype(str) + "/" + p_agg["PAINT_A"].astype(int).astype(str)
                    df_shots_s["Mitja Distància (MR)"] = p_agg["MR_M"].astype(int).astype(str) + "/" + p_agg["MR_A"].astype(int).astype(str)
                    df_shots_s["Triple Cantonada (C3)"] = p_agg["C3_M"].astype(int).astype(str) + "/" + p_agg["C3_A"].astype(int).astype(str)
                    df_shots_s["Triple Frontal (ATB3)"] = p_agg["ATB3_M"].astype(int).astype(str) + "/" + p_agg["ATB3_A"].astype(int).astype(str)

                df_shots_s["_dorsal_sort"] = pd.to_numeric(df_shots_s["#"].astype(str).str.replace("#", "").str.strip(), errors="coerce").fillna(999)
                df_sorted = df_shots_s.sort_values(by="_dorsal_sort", ascending=True).drop(columns=["_dorsal_sort"]).reset_index(drop=True)
                render_shooting_zones_charts(p_agg, key_prefix="season", is_season=True, is_per_game=is_pg)
                st.markdown("---")
                render_boxscore(df_sorted, "Zones", is_per_game=is_pg, is_totals_view=(not is_pg))

            elif box_mode_s == "4 Factors Individuals":
              df_4f_s = get_individual_four_factors(comp_box_filtered, comp_lineups, comp_pbp, game_id=None)
              render_four_factors_radar(df_4f_s, p_agg, key_prefix="season", is_season=True, is_per_game=is_pg)
              st.markdown("---")
              render_boxscore(df_4f_s, "4Factors")

            elif box_mode_s == "Accions Defensives":
                df_def_raw = get_defensive_actions(comp_box_filtered, comp_pbp, game_id=None)

                # Gràfic de bombolles defensiu (respecta Totals / Mitjanes i filtre de minuts)
                render_defensive_impact_chart(p_agg, df_def_raw, is_season=True, is_per_game=is_pg)
                st.markdown("---")

                df_def_s = df_def_raw.copy()
                if not df_def_s.empty and is_pg:
                    pj_map_num = {str(r["Player"]).replace("#", "").strip(): r["PJ"] for _, r in p_agg.iterrows()}
                    pj_map_name = {str(r["Name"]).strip(): r["PJ"] for _, r in p_agg.iterrows()}
                    for col in df_def_s.columns:
                        if col not in ["#", "Jugador", "MIN"] and pd.api.types.is_numeric_dtype(df_def_s[col]):
                            df_def_s[col] = [
                                round(
                                    val / max(pj_map_num.get(str(r.get("#", "")).replace("#", "").strip(), pj_map_name.get(str(r.get("Jugador", "")).strip(), 1)), 1),
                                    1,
                                )
                                for val, (_, r) in zip(df_def_s[col], df_def_s.iterrows())
                            ]
                render_boxscore(df_def_s, "Defensa", is_per_game=is_pg, is_totals_view=(not is_pg))

            elif box_mode_s == "Impacte i Context":
                df_ctx_s = pd.DataFrame()
                df_ctx_s["#"] = p_agg["Player"]
                df_ctx_s["Jugador"] = p_agg["Name"]
                df_ctx_s["PJ"] = p_agg["PJ"].astype(int)

                pj = p_agg["PJ"].replace(0, np.nan)
                fbm = pd.to_numeric(p_agg["FBM"], errors="coerce").fillna(0)
                fbtot = pd.to_numeric(p_agg["FBM"] + p_agg["FBMiss"], errors="coerce").fillna(0)
                ch2m = pd.to_numeric(p_agg["Ch2M"], errors="coerce").fillna(0)
                ch2tot = pd.to_numeric(p_agg["Ch2M"] + p_agg["Ch2Miss"], errors="coerce").fillna(0)

                if is_pg:
                    df_ctx_s["Transició"] = (fbm / pj).round(1).astype(str) + "/" + (fbtot / pj).round(1).astype(str)
                    df_ctx_s["2a Oportunitat"] = (ch2m / pj).round(1).astype(str) + "/" + (ch2tot / pj).round(1).astype(str)
                    df_ctx_s["PER/P"] = (pd.to_numeric(p_agg["PER"], errors="coerce").fillna(0) / pj).round(1)
                else:
                    df_ctx_s["Transició"] = fbm.astype(int).astype(str) + "/" + fbtot.astype(int).astype(str)
                    df_ctx_s["2a Oportunitat"] = ch2m.astype(int).astype(str) + "/" + ch2tot.astype(int).astype(str)
                    df_ctx_s["PER Totals"] = p_agg["PER"].astype(int)

                if "LTO" in comp_box.columns:
                    lto_map = comp_box.groupby(["Player", "Name"])["LTO"].sum().to_dict()
                    vals_lto = [lto_map.get((r["Player"], r["Name"]), 0) for _, r in p_agg.iterrows()]
                    if is_pg:
                        df_ctx_s["LTO/P"] = (pd.Series(vals_lto) / p_agg["PJ"].values).round(1)
                    else:
                        df_ctx_s["Vives (LTO)"] = [int(v) for v in vals_lto]

                if "DTO" in comp_box.columns:
                    dto_map = comp_box.groupby(["Player", "Name"])["DTO"].sum().to_dict()
                    vals_dto = [dto_map.get((r["Player"], r["Name"]), 0) for _, r in p_agg.iterrows()]
                    if is_pg:
                        df_ctx_s["DTO/P"] = (pd.Series(vals_dto) / p_agg["PJ"].values).round(1)
                    else:
                        df_ctx_s["Mortes (DTO)"] = [int(v) for v in vals_dto]

                if is_pg:
                    df_ctx_s["Faltes Com./P"] = (pd.to_numeric(p_agg["FAL"], errors="coerce").fillna(0) / pj).round(1)
                    df_ctx_s["Faltes Reb./P"] = (pd.to_numeric(p_agg["F_REC"], errors="coerce").fillna(0) / pj).round(1)
                else:
                    df_ctx_s["Faltes Com."] = p_agg["FAL"].astype(int)
                    df_ctx_s["Faltes Reb."] = p_agg["F_REC"].astype(int)

                df_ctx_s["_dorsal_sort"] = pd.to_numeric(df_ctx_s["#"].astype(str).str.replace("#", "").str.strip(), errors="coerce").fillna(999)
                df_sorted = df_ctx_s.sort_values(by="_dorsal_sort", ascending=True).drop(columns=["_dorsal_sort"]).reset_index(drop=True)
                render_context_impact_charts(p_agg, df_sorted, is_season=True, is_per_game=is_pg)
                st.markdown("---")
                render_boxscore(df_sorted, "Context", is_per_game=is_pg, is_totals_view=(not is_pg))

            elif box_mode_s == "Xarxa d'Assistències":
                df_rank_s, df_creadors_s, _ = get_assist_combos(comp_pbp, comp_box_filtered, game_id=None)
                df_4f_chart_s = get_individual_four_factors(comp_box_filtered, comp_lineups, comp_pbp, game_id=None)

                if not df_rank_s.empty:
                    tot_ast_s = int(df_creadors_s["Assistències_Totals"].sum())
                    tot_pts_gen_s = int(df_creadors_s["Punts_Generats_Totals"].sum())
                    tot_t3_s = int(df_creadors_s["T3_Generats"].sum())

                    m_a1, m_a2, m_a3 = st.columns(3)
                    m_a1.metric("Assistències Totals (Temporada)", f"{tot_ast_s}")
                    m_a2.metric("Punts Generats per Assistència", f"{tot_pts_gen_s} pts", delta=f"{(tot_pts_gen_s/tot_ast_s):.2f} pts/ast" if tot_ast_s > 0 else None)
                    m_a3.metric("Triples Assistits (Temporada)", f"{tot_t3_s}", delta=f"{tot_t3_s*3} pts via T3")
                    st.markdown("---")

                # NOU GRÀFIC DE BOMBOLLES (respecta el toggle Totals vs Mitjanes per Partit i el filtre de minuts!)
                render_offensive_impact_chart(p_agg, df_creadors_s, df_4f_chart_s, is_season=True, is_per_game=is_pg)

                if not df_rank_s.empty:
                    st.markdown("---")
                    st.markdown("##### Punts Totals Generats per Creador (Temporada)")
                    df_c_disp_s = df_creadors_s.rename(columns={"Assistències_Totals": "AST", "Punts_Generats_Totals": "PTS Generats", "T2_Generats": "T2 Assistits", "T3_Generats": "T3 Assistits"})
                    render_boxscore(df_c_disp_s, "Assistències", is_totals_view=True)

                    st.markdown("<br>", unsafe_allow_html=True)
                    st.markdown("##### Connexions i Duos (Passador ➔ Anotador - Temporada)")
                    df_r_disp_s = df_rank_s.rename(columns={"Assistències": "AST", "Punts_Generats": "PTS Generats", "T2": "T2 Assistits", "T3": "T3 Assistits"})
                    render_boxscore(df_r_disp_s, "Assistències", is_totals_view=True)
                else:
                    st.info("No hi ha assistències registrades en els partits seleccionats.")
            elif box_mode_s == "Rebot i 2a Oportunitat":
                df_reb_s = pd.DataFrame()
                df_reb_s["#"] = p_agg["Player"]
                df_reb_s["Jugador"] = p_agg["Name"]
                df_reb_s["PJ"] = p_agg["PJ"].astype(int)

                pj = p_agg["PJ"].replace(0, np.nan)
                reb_o_s = pd.to_numeric(p_agg["REB_O"], errors="coerce").fillna(0)
                reb_d_s = pd.to_numeric(p_agg["REB_D"], errors="coerce").fillna(0)
                reb_t_s = reb_o_s + reb_d_s

                if is_pg:
                    df_reb_s["REB_O"] = (reb_o_s / pj).round(1)
                    df_reb_s["REB_D"] = (reb_d_s / pj).round(1)
                    df_reb_s["REB_T"] = (reb_t_s / pj).round(1)
                else:
                    df_reb_s["REB_O"] = reb_o_s.astype(int)
                    df_reb_s["REB_D"] = reb_d_s.astype(int)
                    df_reb_s["REB_T"] = reb_t_s.astype(int)
                    df_reb_s["Reb/P"] = (reb_t_s / pj).fillna(0.0).round(1)

                # Obtenim l'OREB% oficial directament de 4 Factors per garantir coherència total (9.2%)
                df_4f_ref = get_individual_four_factors(comp_box_filtered, comp_lineups, comp_pbp, game_id=None)
                oreb_map = dict(zip(df_4f_ref["#"].astype(str), df_4f_ref["3. OREB% (Rebot)"]))
                df_reb_s["OREB%"] = pd.to_numeric(df_reb_s["#"].astype(str).map(oreb_map), errors="coerce").fillna(0.0).round(1)

                p_mp_s = p_agg["MIN_TOT"].values
                df_reb_s["REB/Min"] = np.round(np.where(p_mp_s > 0, reb_t_s / p_mp_s, 0.0), 2)

                ch2_m_s = pd.to_numeric(p_agg.get("Ch2M", 0), errors="coerce").fillna(0)
                ch2_miss_s = pd.to_numeric(p_agg.get("Ch2Miss", 0), errors="coerce").fillna(0)
                ch2_tot_s = ch2_m_s + ch2_miss_s

                if is_pg:
                    df_reb_s["2a Op. (A/I)"] = (ch2_m_s / pj).round(1).astype(str) + "/" + (ch2_tot_s / pj).round(1).astype(str)
                    df_reb_s["Pts 2a Op."] = (ch2_m_s * 2 / pj).round(1)
                    df_reb_s["Fallades 2a Op."] = (ch2_miss_s / pj).round(1)
                else:
                    df_reb_s["2a Op. (A/I)"] = [f"{int(m)}/{int(tot)}" for m, tot in zip(ch2_m_s, ch2_tot_s)]
                    df_reb_s["Pts 2a Op."] = (ch2_m_s * 2).astype(int)
                    df_reb_s["Fallades 2a Op."] = ch2_miss_s.astype(int)

                df_reb_s["% 2a Op."] = ((ch2_m_s / ch2_tot_s.replace(0, np.nan)) * 100.0).fillna(0.0)

                df_sorted = df_reb_s.sort_values(by=["REB_T", "REB_O"], ascending=False).reset_index(drop=True)
                render_rebound_impact_chart(p_agg, df_reb_s, is_season=True, is_per_game=is_pg)
                st.markdown("---")
                render_boxscore(df_sorted, "Rebot", is_per_game=is_pg, is_totals_view=(not is_pg))
        else:
            st.info("No hi ha dades acumulades de Boxscore disponibles.")
    # -------------------------------------------------------------
    # 3. SECCIÓ QUINTETS I ON/OFF (TOTALS ACUMULATS)
    # -------------------------------------------------------------
    elif active_tab_season == "Quintets i On/Off":
        render_on_off_dashboard(comp_lineups, comp_box, key_prefix="season")