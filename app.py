import os
import re
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from recommender import HybridMovieRecommender


st.set_page_config(
    page_title="Pijush Creation | Movie discovery",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="locked",
)

_NEON_CURSOR = st.components.v2.component(
    "fullscreen_neon_cursor",
    html='''
      <canvas id="neon-canvas" aria-hidden="true"></canvas>
      <div id="cursor-greeting" role="status" aria-live="polite"></div>
    ''',
    css="""
      :host {
        position:fixed !important; inset:0 !important; z-index:9999 !important;
        display:block !important; width:100vw !important; height:100vh !important;
        pointer-events:none !important;
      }
      #neon-canvas {
        position:fixed; inset:0; width:100vw; height:100vh;
        pointer-events:none;
      }
      #cursor-greeting {
        position:fixed; display:none; z-index:1; pointer-events:none;
        padding:.45rem .75rem; border:1px solid rgba(189, 164, 255, .55);
        border-radius:999px; background:rgba(13, 9, 31, .92); color:#fff;
        font:600 14px/1.2 sans-serif; white-space:nowrap;
        text-shadow:0 0 10px #a855f7; box-shadow:0 0 18px rgba(168, 85, 247, .35);
        opacity:0; transition:opacity .2s ease;
      }
    """,
    js="""
      const neonInstances = new WeakMap();

      export default function (component) {
        const { parentElement, data } = component;
        const canvas = parentElement.querySelector("#neon-canvas");
        const greeting = parentElement.querySelector("#cursor-greeting");
        if (!canvas || !greeting) return;

        const existingInstance = neonInstances.get(canvas);
        if (existingInstance) {
          existingInstance.update(data);
          return existingInstance.cleanup;
        }

        const ctx = canvas.getContext("2d");
        if (!ctx) return;

        let particles = [];
        let hue = 260;
        let width = 0;
        let height = 0;
        let frameId = 0;
        let hideTimeout = 0;
        let currentGreeting = data?.greeting ?? "Good night";
        const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);

        const update = (nextData) => {
          currentGreeting = nextData?.greeting ?? "Good night";
        };

        const resize = () => {
          width = window.innerWidth;
          height = window.innerHeight;
          canvas.width = Math.max(1, Math.round(width * pixelRatio));
          canvas.height = Math.max(1, Math.round(height * pixelRatio));
          ctx.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
        };

        const showGreeting = (event) => {
          greeting.textContent = currentGreeting;
          greeting.style.display = "block";
          greeting.style.opacity = "1";
          const left = Math.min(event.clientX + 18, window.innerWidth - greeting.offsetWidth - 10);
          const top = Math.min(event.clientY + 18, window.innerHeight - greeting.offsetHeight - 10);
          greeting.style.left = `${Math.max(10, left)}px`;
          greeting.style.top = `${Math.max(10, top)}px`;
          window.clearTimeout(hideTimeout);
          hideTimeout = window.setTimeout(() => {
            greeting.style.opacity = "0";
          }, 1800);
        };

        const onPointerMove = (event) => {
          hue = (hue + 4) % 360;
          for (let i = 0; i < 5; i += 1) {
            particles.push({
              x: event.clientX,
              y: event.clientY,
              vx: (Math.random() - 0.5) * 4,
              vy: (Math.random() - 0.5) * 4,
              life: 1,
              size: Math.random() * 5 + 2,
              hue: (hue + Math.random() * 70) % 360,
            });
          }
          if (particles.length > 900) particles.splice(0, particles.length - 900);
        };

        const animate = () => {
          ctx.clearRect(0, 0, width, height);
          particles.forEach((particle) => {
            ctx.beginPath();
            ctx.fillStyle = `hsla(${particle.hue}, 100%, 65%, ${particle.life})`;
            ctx.shadowBlur = 22;
            ctx.shadowColor = `hsl(${particle.hue}, 100%, 60%)`;
            ctx.arc(particle.x, particle.y, particle.size, 0, Math.PI * 2);
            ctx.fill();
            particle.x += particle.vx;
            particle.y += particle.vy;
            particle.life -= 0.018;
            particle.size *= 0.985;
          });
          particles = particles.filter((particle) => particle.life > 0);
          ctx.shadowBlur = 0;
          frameId = window.requestAnimationFrame(animate);
        };

        resize();
        window.addEventListener("resize", resize);
        window.addEventListener("pointermove", onPointerMove, { passive: true });
        window.addEventListener("click", showGreeting, true);
        animate();

        const cleanup = () => {
          window.cancelAnimationFrame(frameId);
          window.clearTimeout(hideTimeout);
          window.removeEventListener("resize", resize);
          window.removeEventListener("pointermove", onPointerMove);
          window.removeEventListener("click", showGreeting, true);
          greeting.style.display = "none";
          neonInstances.delete(canvas);
        };
        neonInstances.set(canvas, { update, cleanup });
        return cleanup;
      }
    """,
)

st.html(
    """
    <style>
      .stApp {
        background:
          radial-gradient(ellipse at 27% 18%, rgba(213, 133, 255, .72), transparent 35%),
          radial-gradient(ellipse at 85% 21%, rgba(0, 255, 154, .48), transparent 30%),
          radial-gradient(ellipse at 70% 67%, rgba(20, 104, 255, .55), transparent 35%),
          radial-gradient(ellipse at 18% 82%, rgba(255, 52, 178, .52), transparent 32%),
          linear-gradient(145deg, #100d58 0%, #21127b 42%, #11104e 100%);
        background-attachment: fixed;
      }
      .stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3,
      .stApp [data-testid="stMetricValue"] { color: #fff !important; }
      .stApp [data-testid="stHeader"] { background: transparent; }
      .stApp [data-testid="stMainBlockContainer"] { max-width: var(--page-width, 1440px); padding-top: 1.2rem; }
      .stApp [data-testid="stSidebar"] {
        background:
          radial-gradient(circle at 12% 8%, rgba(255,255,255,.95) 0 1px, transparent 1.8px),
          radial-gradient(circle at 79% 14%, rgba(255,230,255,.9) 0 1px, transparent 1.8px),
          radial-gradient(circle at 34% 25%, rgba(220,230,255,.85) 0 1px, transparent 1.8px),
          radial-gradient(circle at 91% 38%, rgba(255,255,255,.8) 0 1px, transparent 1.8px),
          radial-gradient(circle at 22% 63%, rgba(220,245,255,.8) 0 1px, transparent 1.8px),
          radial-gradient(ellipse 115% 27% at 52% 48%, rgba(60, 226, 248, .54), transparent 75%),
          radial-gradient(ellipse 105% 35% at 58% 42%, rgba(213, 58, 244, .52), transparent 76%),
          radial-gradient(ellipse 95% 32% at 42% 56%, rgba(0, 218, 212, .40), transparent 76%),
          repeating-linear-gradient(96deg, transparent 0 10%, rgba(105, 92, 255, .09) 11%, transparent 13% 18%, rgba(0, 247, 232, .08) 19%, transparent 21% 28%),
          linear-gradient(180deg, #32104d 0%, #24115f 48%, #07152f 100%);
        border:1px solid #000000; border-radius:16px;
        box-shadow:none;
      }
      .stApp [data-testid="stSidebar"] [data-testid="stWidgetLabel"] { color: #aeb4bc; }
      .stApp [data-testid="stSidebar"] [data-testid="stRadio"] label {
        padding: .42rem .55rem; border-radius: 9px; transition: background .15s ease;
      }
      .stApp [data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background: #25292e; }
      .side-brand {
        position:relative; isolation:isolate; display:flex; align-items:flex-start;
        justify-content:flex-start; min-height:150px; overflow:hidden;
        margin:0 0 1rem; padding:.25rem .8rem;
        border:1px solid rgba(123, 153, 255, .32); border-radius:14px;
        background:#000000; border-color:#000000; box-shadow:none;
      }
      .side-brand::before {
        content:""; position:absolute; z-index:-1; inset:0; pointer-events:none;
        display:none;
      }
      .side-brand::after {
        content:""; position:absolute; z-index:-1; inset:0; pointer-events:none;
        display:none;
      }
      .side-brand svg { position:absolute; inset:0; z-index:0; width:100%; height:100%; }
      .side-brand strong {
        position:relative; z-index:1; transform:none;
        font-size:1.8rem; letter-spacing:-.04em; color:#4ade80 !important;
        text-shadow:0 2px 14px rgba(0,0,0,.9);
      }
      .side-brand span { color:#9299a2; font-size:1rem; }
      .brandline strong { color:#4ade80 !important; }
      .stApp [data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(38, 28, 120, .34);
        border: 1px solid rgba(255,255,255,.20);
        border-radius: 18px;
        backdrop-filter: blur(18px);
      }
      .stApp [data-testid="stMetric"] {
        background: rgba(255,255,255,.10); border: 1px solid rgba(255,255,255,.15);
        border-radius: 16px; padding: 1.25rem 1.4rem; min-height: var(--stat-height, 145px);
      }
      .stApp [data-testid="stMetricLabel"] { font-size: 1rem; white-space: normal; }
      .stApp [data-testid="stMetricValue"] { font-size: clamp(2.5rem, 4vw, 3.5rem); line-height: 1.1; }
      .stApp [data-testid="stTabs"] button { color: rgba(255,255,255,.78); }
      .stApp [data-testid="stTabs"] button[aria-selected="true"] { color: #fff; }
      .stApp [data-testid="stDataFrame"] { background: rgba(255,255,255,.94); border-radius: 12px; }
      .stApp [data-testid="stDataFrame"] * { color: #20164f; }
      .stApp [class*="st-key-play_link_"] a:hover {
        background-color:#e53935 !important; border-color:#e53935 !important;
        color:#fff !important;
      }
      .stApp [class*="st-key-play_link_"] a:hover * { color:#fff !important; }
      .stApp .st-key-filter_all_movies button,
      .stApp .st-key-filter_horror_movies button,
      .stApp .st-key-filter_action_movies button {
        background:#14d6b5 !important; border-color:#14d6b5 !important;
        color:#07343b !important;
      }
      .stApp .st-key-filter_all_movies button *,
      .stApp .st-key-filter_horror_movies button *,
      .stApp .st-key-filter_action_movies button * { color:#07343b !important; }
      .st-key-movie_table_shell {
        padding: 8px;
        border: 3px solid transparent;
        border-radius: 18px;
        background:
          linear-gradient(135deg, rgba(8, 88, 89, .96), rgba(25, 42, 111, .96),
            rgba(88, 29, 105, .96)) padding-box,
          conic-gradient(from 0deg, #ff3b30, #ffb300, #f4f000, #00d76b,
            #00c9ff, #315bff, #ba35ff, #ff3b30) border-box;
      }
      .hero-copy { text-align:center; padding: 2.8rem 1rem 2.2rem; }
      .hero-copy h1 { font: 700 clamp(2.2rem, 5vw, 4.4rem)/1.04 Georgia, serif; margin: .45rem 0; }
      .hero-copy p { color: rgba(255,255,255,.82); font-size: 1.12rem; margin: 0; }
      .eyebrow { text-transform:uppercase; letter-spacing:.22em; font-size:.72rem; color:#d9caff; }
      .brandline { display:flex; align-items:center; justify-content:space-between; padding:.25rem .2rem 1rem; }
      .brandline strong { font-size:1.05rem; letter-spacing:.16em; }
      .brandline span { color:rgba(255,255,255,.74); font-size:.9rem; }
      @media (max-width: 700px) { .hero-copy { padding:1.5rem .5rem; } }
    </style>
    """
)

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
if not all((DATA_DIR / filename).is_file() for filename in ("movies.csv", "ratings.csv")):
    # Support repositories that keep the CSV files beside app.py.
    if all((APP_DIR / filename).is_file() for filename in ("movies.csv", "ratings.csv")):
        DATA_DIR = APP_DIR

try:
    TMDB_API_KEY = st.secrets.get("TMDB_API_KEY", os.getenv("TMDB_API_KEY", ""))
except Exception:
    TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")


@st.cache_data(ttl=86400)
def get_poster(title: str):
    """Look up a movie poster using its title and, when present, release year."""
    if not TMDB_API_KEY:
        return None

    year_match = re.search(r"\((\d{4})\)", title)
    year = year_match.group(1) if year_match else None
    clean_title = re.sub(r"\s*\(\d{4}\)", "", title).strip()
    params = {"api_key": TMDB_API_KEY, "query": clean_title}
    if year:
        params["year"] = year

    try:
        response = requests.get(
            "https://api.themoviedb.org/3/search/movie",
            params=params,
            timeout=10,
        )
        response.raise_for_status()
        results = response.json().get("results", [])
        if results and results[0].get("poster_path"):
            return f"https://image.tmdb.org/t/p/w500{results[0]['poster_path']}"
    except requests.RequestException:
        pass
    return None


@st.cache_data
def load_data(movies_modified: int, ratings_modified: int):
    # Include file modification times in the cache key so edited CSVs are reloaded.
    movies = pd.read_csv(DATA_DIR / "movies.csv")
    ratings = pd.read_csv(DATA_DIR / "ratings.csv")
    return movies, ratings


@st.cache_resource
def build_model(movies, ratings, content_weight):
    return HybridMovieRecommender(movies, ratings, content_weight)


content_weight = 0.45


with st.sidebar:
    st.markdown(
        '''<div class="side-brand">
          <svg viewBox="0 0 1200 340" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
            <defs>
              <radialGradient id="greenGlow"><stop stop-color="#00f59b" stop-opacity=".95"/><stop offset="1" stop-color="#00a768" stop-opacity="0"/></radialGradient>
              <radialGradient id="violetGlow"><stop stop-color="#f4c5ff" stop-opacity=".9"/><stop offset=".34" stop-color="#a51bea" stop-opacity=".6"/><stop offset="1" stop-color="#32103f" stop-opacity="0"/></radialGradient>
              <linearGradient id="reelMetal" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#b6c0ba" stop-opacity=".82"/><stop offset=".45" stop-color="#121719" stop-opacity=".88"/><stop offset="1" stop-color="#d8ddd8" stop-opacity=".74"/></linearGradient>
              <filter id="softGlow"><feGaussianBlur stdDeviation="24"/></filter>
              <filter id="softLine"><feGaussianBlur stdDeviation="5"/></filter>
            </defs>
            <rect width="1200" height="340" fill="#080a0b"/>
            <ellipse cx="165" cy="126" rx="330" ry="260" fill="url(#greenGlow)"/>
            <ellipse cx="970" cy="154" rx="340" ry="270" fill="url(#violetGlow)"/>
            <g fill="none" stroke-linecap="round" filter="url(#softLine)">
              <path d="M0 78 C190 36 150 268 360 144 S490 98 610 172" stroke="#00e69b" stroke-opacity=".4" stroke-width="22"/>
              <path d="M0 246 C170 112 270 318 444 188 S585 116 690 206" stroke="#31ffbb" stroke-opacity=".3" stroke-width="16"/>
              <path d="M610 74 C754 28 778 240 922 120 S1080 80 1200 160" stroke="#e879f9" stroke-opacity=".42" stroke-width="22"/>
              <path d="M590 268 C760 166 812 322 1000 188 S1130 156 1200 224" stroke="#b18dff" stroke-opacity=".34" stroke-width="18"/>
            </g>
            <circle cx="98" cy="92" r="54" fill="#effff7" opacity=".95" filter="url(#softGlow)"/>
            <circle cx="98" cy="92" r="24" fill="#f4fff8"/>
            <circle cx="1110" cy="202" r="70" fill="#fff2ff" opacity=".8" filter="url(#softGlow)"/>
            <g transform="translate(790 174)">
              <circle r="151" fill="#101418" fill-opacity=".62" stroke="url(#reelMetal)" stroke-width="12"/>
              <circle r="39" fill="#080a0d" stroke="#bec8c3" stroke-opacity=".68" stroke-width="5"/>
              <g fill="#080a0d" stroke="#d4ddd8" stroke-opacity=".66" stroke-width="5">
                <circle cx="0" cy="-91" r="31"/><circle cx="79" cy="-45" r="31"/>
                <circle cx="79" cy="45" r="31"/><circle cx="0" cy="91" r="31"/>
                <circle cx="-79" cy="45" r="31"/><circle cx="-79" cy="-45" r="31"/>
              </g>
            </g>
            <path d="M230 330 C350 278 388 302 462 330 S570 346 644 292" fill="none" stroke="#d0dbd5" stroke-opacity=".6" stroke-width="13"/>
            <path d="M230 330 C350 278 388 302 462 330 S570 346 644 292" fill="none" stroke="#51e2a2" stroke-opacity=".45" stroke-width="26" filter="url(#softGlow)"/>
          </svg>
          <strong>Pijush Creation</strong>
        </div>''',
        unsafe_allow_html=True,
    )
    theme_choice = st.segmented_control(
        "Appearance",
        ["\u2600\ufe0f Day", "\U0001f319 Night"],
        default="\U0001f319 Night",
        key="theme_mode",
        label_visibility="collapsed",
        help="Choose daylight colors or the aurora night theme.",
    )
    night_theme = theme_choice == "\U0001f319 Night"
    st.caption("Aurora night" if night_theme else "Daylight")
    movie_search = st.text_input(
        "Search movies", placeholder="Search the library", key="sidebar_movie_search"
    )
    st.markdown("**DISCOVER**")
    discover_sections = {
        "Search Movies": "Movie library",
        "My Watchlist": "My Watchlist",
    }
    selected_section = st.radio(
        "Navigation",
        list(discover_sections),
        format_func=lambda section: {
            "Search Movies": ":material/search: Search Movies",
            "My Watchlist": ":material/favorite: My Watchlist",
        }[section],
        label_visibility="collapsed",
        key="discover_navigation",
    )
    active_section = discover_sections[selected_section]
    st.divider()
    st.markdown("**LAYOUT SIZE**")
    menu_position = st.selectbox(
        "Menu position", ["Left", "Center", "Right"], key="menu_position",
        help="Move the navigation panel to the left, center, or right of the screen.",
    )
    menu_width = st.slider(
        "Menu Width", min_value=280, max_value=600, value=280, step=1,
        format="%d px", key="menu_width_v2",
        help="Adjust the sidebar width in pixels.",
    )
    menu_height = st.slider(
        "Menu Height", min_value=420, max_value=1000, value=659, step=1,
        format="%d px", key="menu_height_v3",
        help="Adjust the sidebar height in pixels.",
    )
    with st.expander("How Pijush Creation works"):
        st.write("Blends genre similarity with patterns from ratings by users with similar taste.")

menu_position_css = {
    "Left": "position: relative !important; z-index: auto; top: auto; left: auto; right: auto; transform: none;",
    "Center": "position: fixed !important; z-index: 1000; top: 50%; left: 50%; right: auto; transform: translate(-50%, -50%);",
    "Right": "position: fixed !important; z-index: 1000; top: 50%; left: auto; right: 0; transform: translateY(-50%);",
}[menu_position]

st.html(
    f'<style>.stApp [data-testid="stSidebar"] {{ {menu_position_css} '
    f'width: {menu_width}px !important; min-width: {menu_width}px !important; '
    f'max-width: {menu_width}px !important; height: min({menu_height}px, 100vh) !important; '
    f'max-height: min({menu_height}px, 100vh) !important; }} '
    f'@media (max-width: 700px) {{ .stApp [data-testid="stSidebar"] {{ '
    f'width: min({menu_width}px, 88vw) !important; min-width: min({menu_width}px, 88vw) !important; '
    f'max-width: min({menu_width}px, 88vw) !important; }} }}</style>'
)

if night_theme:
    theme_css = """
      .stApp {
        background:
          radial-gradient(ellipse at 27% 18%, rgba(213, 133, 255, .72), transparent 35%),
          radial-gradient(ellipse at 85% 21%, rgba(0, 255, 154, .48), transparent 30%),
          radial-gradient(ellipse at 70% 67%, rgba(20, 104, 255, .55), transparent 35%),
          radial-gradient(ellipse at 18% 82%, rgba(255, 52, 178, .52), transparent 32%),
          linear-gradient(145deg, #100d58 0%, #21127b 42%, #11104e 100%);
        background-attachment: fixed;
      }
      .stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3,
      .stApp [data-testid="stMetricValue"] { color: #fff !important; }
      .stApp [data-testid="stSidebar"] {
        background:
          radial-gradient(circle at 12% 8%, rgba(255,255,255,.95) 0 1px, transparent 1.8px),
          radial-gradient(circle at 79% 14%, rgba(255,230,255,.9) 0 1px, transparent 1.8px),
          radial-gradient(circle at 34% 25%, rgba(220,230,255,.85) 0 1px, transparent 1.8px),
          radial-gradient(circle at 91% 38%, rgba(255,255,255,.8) 0 1px, transparent 1.8px),
          radial-gradient(circle at 22% 63%, rgba(220,245,255,.8) 0 1px, transparent 1.8px),
          radial-gradient(ellipse 115% 27% at 52% 48%, rgba(60, 226, 248, .54), transparent 75%),
          radial-gradient(ellipse 105% 35% at 58% 42%, rgba(213, 58, 244, .52), transparent 76%),
          radial-gradient(ellipse 95% 32% at 42% 56%, rgba(0, 218, 212, .40), transparent 76%),
          repeating-linear-gradient(96deg, transparent 0 10%, rgba(105, 92, 255, .09) 11%, transparent 13% 18%, rgba(0, 247, 232, .08) 19%, transparent 21% 28%),
          linear-gradient(180deg, #32104d 0%, #24115f 48%, #07152f 100%);
        border:1px solid #000000; border-radius:16px;
        box-shadow:none;
      }
      .stApp [data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(38, 28, 120, .34); border-color: rgba(255,255,255,.20);
      }
      .stApp [data-testid="stMetric"] { background: rgba(255,255,255,.10); }
      .hero-copy p, .brandline span { color: rgba(255,255,255,.82) !important; }
      .eyebrow { color: #d9caff !important; }
      .st-key-movie_table_shell {
        background:
          linear-gradient(135deg, rgba(8, 88, 89, .96), rgba(25, 42, 111, .96),
            rgba(88, 29, 105, .96)) padding-box,
          conic-gradient(from 0deg, #ff3b30, #ffb300, #f4f000, #00d76b,
            #00c9ff, #315bff, #ba35ff, #ff3b30) border-box;
      }
    """
else:
    theme_css = """
      .stApp {
        background: #fff0cc;
      }
      .stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3,
      .stApp [data-testid="stMetricValue"] { color: #20263a !important; }
      .stApp [data-testid="stSidebar"] {
        background:
          radial-gradient(circle at 12% 8%, rgba(255,255,255,.95) 0 1px, transparent 1.8px),
          radial-gradient(circle at 79% 14%, rgba(255,230,255,.9) 0 1px, transparent 1.8px),
          radial-gradient(circle at 34% 25%, rgba(220,230,255,.85) 0 1px, transparent 1.8px),
          radial-gradient(circle at 91% 38%, rgba(255,255,255,.8) 0 1px, transparent 1.8px),
          radial-gradient(circle at 22% 63%, rgba(220,245,255,.8) 0 1px, transparent 1.8px),
          radial-gradient(ellipse 115% 27% at 52% 48%, rgba(60, 226, 248, .54), transparent 75%),
          radial-gradient(ellipse 105% 35% at 58% 42%, rgba(213, 58, 244, .52), transparent 76%),
          radial-gradient(ellipse 95% 32% at 42% 56%, rgba(0, 218, 212, .40), transparent 76%),
          repeating-linear-gradient(96deg, transparent 0 10%, rgba(105, 92, 255, .09) 11%, transparent 13% 18%, rgba(0, 247, 232, .08) 19%, transparent 21% 28%),
          linear-gradient(180deg, #32104d 0%, #24115f 48%, #07152f 100%);
        border:1px solid #000000; border-radius:16px;
        box-shadow:none;
      }
      .stApp [data-testid="stSidebar"] [data-testid="stWidgetLabel"],
      .stApp [data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color: #eee9ff !important; }
      .stApp [data-testid="stSidebar"] .side-brand strong,
      .stApp .brandline strong { color: #137a3e !important; }
      .stApp [data-testid="stSidebar"] .side-brand span { color: #667085; }
      .stApp [data-testid="stSidebar"] [data-testid="stTextInput"] input {
        background: #101010 !important; color: #f4f4f4 !important;
        border: 1px solid #383838 !important; border-radius: 18px !important;
      }
      .stApp [data-testid="stSidebar"] [data-testid="stTextInput"] input::placeholder {
        color: #778195 !important; opacity: 1;
      }
      .stApp [data-testid="stSidebar"] [data-testid="stSegmentedControl"] {
        background: #153846; border-radius: 999px; padding: 4px;
      }
      .stApp [data-testid="stSidebar"] [data-testid="stSegmentedControl"] button {
        color: #f7fafc !important; border-radius: 999px !important;
      }
      .stApp [data-testid="stSidebar"] [data-testid="stSegmentedControl"] button[aria-pressed="true"] {
        background: #d9f7f1 !important; color: #173342 !important;
      }
      .stApp [data-testid="stSidebar"] [data-testid="stRadio"] label { color: #f4f4f4 !important; }
      .stApp [data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background: #e9edf5; }
      .stApp [data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(255,255,255,.78); border-color: rgba(75, 91, 131, .20);
      }
      .stApp [data-testid="stMetric"] { background: rgba(255,255,255,.88); border-color: #dce2ef; }
      .hero-copy p, .brandline span { color: #536079 !important; }
      .eyebrow { color: #7046a0 !important; }
      .stApp [data-baseweb="select"] > div,
      .stApp [data-baseweb="input"] > div,
      .stApp [data-testid="stTextInput"] input {
        background: #fff !important; color: #20263a !important;
      }
      .stApp [class*="st-key-play_link_"] a {
        background:#e8f7ff !important; border:1px solid #76b4d2 !important;
        color:#17324d !important;
      }
      .stApp [class*="st-key-play_link_"] a * { color:#17324d !important; }
      .stApp [class*="st-key-watchlist_add_"] button {
        background:#e8fbf4 !important; border:1px solid #78c7a8 !important;
        color:#173b31 !important;
      }
      .stApp [class*="st-key-watchlist_add_"] button * { color:#173b31 !important; }
      .stApp [class*="st-key-watchlist_add_"] button:hover {
        background:#d4f5e8 !important; border-color:#50aa87 !important;
      }
      .st-key-movie_table_shell {
        background:
          linear-gradient(135deg, rgba(236, 250, 247, .98), rgba(240, 241, 255, .98),
            rgba(255, 240, 250, .98)) padding-box,
          conic-gradient(from 0deg, #ff3b30, #ffb300, #c8cd00, #00a95a,
            #0098cf, #315bff, #ba35ff, #ff3b30) border-box;
      }
    """
st.html(f"<style>{theme_css}</style>")

try:
    movies_file_time = (DATA_DIR / "movies.csv").stat().st_mtime_ns
    ratings_file_time = (DATA_DIR / "ratings.csv").stat().st_mtime_ns
    movies, ratings = load_data(movies_file_time, ratings_file_time)
    model = build_model(movies, ratings, content_weight)
    stats = model.dataset_stats()
except Exception as exc:
    st.error(f"Could not load the dataset: {exc}")
    st.info("Place movies.csv and ratings.csv together in the data/ folder or beside app.py, with the required columns.")
    st.stop()

st.session_state.setdefault("movie_watchlist", [])
_NEON_CURSOR(
    data={"greeting": "Good night" if night_theme else "Good morning"},
    key="fullscreen-neon-cursor",
    width="stretch",
    height=1,
)

with st.container(border=True):
    st.markdown(
        '<div class="hero-copy"><div class="eyebrow">Your next favorite is here</div>'
        '<h1>Find the feeling.<br>Find the film.</h1>'
        '<p>Personalized movie discoveries, shaped around your taste.</p></div>',
        unsafe_allow_html=True,
    )
    stats_top = st.columns(2)
    stats_top[0].metric("Movies", f"{stats['movies']:,}")
    stats_top[1].metric("Movie fans", f"{stats['users']:,}")
    stats_bottom = st.columns(2)
    stats_bottom[0].metric("Ratings", f"{stats['ratings']:,}")
    stats_bottom[1].metric("Average rating", f"{stats['mean_rating']:.1f} / 5")

st.markdown(" ")

if active_section == "Personalized picks":
    st.markdown("### Made for your taste")
    st.caption("Choose a profile and we’ll find highly rated films you haven’t seen.")
    user_ids = model.available_users()
    controls = st.columns([1, 1, .8], vertical_alignment="bottom")
    user_id = controls[0].selectbox("Sample viewer", user_ids)
    genre_options = ["All"] + model.available_genres()
    selected_genre = controls[1].selectbox("Filter by genre", genre_options)
    top_n = controls[2].slider("How many", 5, 20, 10)
    if st.button("Find my films", type="primary"):
        recs = model.recommend_for_user(user_id, top_n, selected_genre)
        if recs.empty:
            st.warning("No unseen films match this filter. Try another genre.")
        else:
            st.success(f"Top picks for viewer {user_id}")
            display = recs.copy()
            display["predicted_rating"] = display["predicted_rating"].map(lambda x: f"{x:.2f}/5")
            display["hybrid_score"] = display["hybrid_score"].map(lambda x: f"{x:.3f}")
            display["content_score"] = display["content_score"].map(lambda x: f"{x:.3f}")
            st.dataframe(
                display.rename(columns={
                    "movieId": "Movie ID", "title": "Movie", "genres": "Genres",
                    "predicted_rating": "Predicted rating", "hybrid_score": "Match score",
                    "content_score": "Genre match",
                }),
                width="stretch", hide_index=True,
                alt="Personalized movie picks with predicted ratings and match scores",
            )

elif active_section == "Similar films":
    st.markdown("### If you liked a film…")
    searched_movies = movies[movies["title"].astype(str).str.contains(movie_search, case=False, na=False)] if movie_search.strip() else movies
    title_to_id = dict(zip(searched_movies["title"], searched_movies["movieId"]))
    if not title_to_id:
        st.info("No titles match that search. Clear the search field to see the full library.")
        st.stop()
    controls = st.columns([1, .7], vertical_alignment="bottom")
    selected_title = controls[0].selectbox("Choose a starting movie", list(title_to_id.keys()))
    similar_n = controls[1].slider("Number of similar films", 5, 20, 10, key="similar_n")
    if st.button("Show similar films"):
        similar = model.similar_movies(int(title_to_id[selected_title]), similar_n)
        st.dataframe(
            similar.rename(columns={
                "movieId": "Movie ID", "title": "Movie", "genres": "Genres",
                "content_score": "Genre match", "collaborative_score": "Viewer overlap",
                "hybrid_score": "Match score",
            }).round(3), width="stretch", hide_index=True,
            alt="Films ranked by genre similarity and viewer rating overlap",
        )

elif active_section == "My Watchlist":
    st.markdown("### My Watchlist")
    watchlist_titles = st.session_state.movie_watchlist
    if not watchlist_titles:
        st.info("Your watchlist is empty. Add films from Search Movies.")
    else:
        watchlist_movies = movies[movies["title"].isin(watchlist_titles)]
        for _, movie in watchlist_movies.iterrows():
            with st.container(border=True):
                poster_col, title_col, action_col = st.columns(
                    [1, 4, 1], vertical_alignment="center"
                )
                poster = get_poster(str(movie["title"]))
                if poster:
                    poster_col.image(
                        poster,
                        width=100,
                        alt=f"Poster for {movie['title']}",
                    )
                else:
                    poster_col.caption("Poster unavailable")
                title_col.subheader(str(movie["title"]))
                title_col.caption(str(movie["genres"]).replace("|", " • "))
                if action_col.button(
                    "Remove",
                    key=f"watchlist_remove_{int(movie['movieId'])}",
                ):
                    st.session_state.movie_watchlist.remove(str(movie["title"]))
                    st.rerun()

elif active_section == "Overview":
    st.markdown("### Welcome to your movie home")
    st.caption("Explore your collection or pick up a film that viewers are rating most.")
    home_trending = movies[["title", "genres", "movieId"]].copy()
    home_counts = ratings.groupby("movieId").size().rename("Rating count")
    home_trending = home_trending.merge(home_counts, on="movieId", how="left")
    home_trending["Rating count"] = home_trending["Rating count"].fillna(0).astype(int)
    st.dataframe(
        home_trending.sort_values("Rating count", ascending=False).head(5).rename(
            columns={"title": "Popular films", "genres": "Genres"}
        )[["Popular films", "Genres", "Rating count"]],
        width="stretch",
        hide_index=True,
        alt="Five popular films from the movie collection",
    )

elif active_section == "Movie library":
    st.markdown("### Movie library")
    st.caption("Browse every movie in the catalogue, or filter by genre.")
    st.session_state.setdefault("library_genre", "All")
    all_button, horror_button, action_button = st.columns(3)
    if all_button.button(
        "All movies", width="stretch",
        type="primary" if st.session_state.library_genre == "All" else "secondary",
        key="filter_all_movies",
    ):
        st.session_state.library_genre = "All"
    if horror_button.button(
        "Horror", width="stretch",
        type="primary" if st.session_state.library_genre == "Horror" else "secondary",
        key="filter_horror_movies",
    ):
        st.session_state.library_genre = "Horror"
    if action_button.button(
        "Action", width="stretch",
        type="primary" if st.session_state.library_genre == "Action" else "secondary",
        key="filter_action_movies",
    ):
        st.session_state.library_genre = "Action"

    library_columns = ["movieId", "title", "genres"]
    if "full_movie_url" in movies.columns:
        library_columns.append("full_movie_url")
    library = movies[library_columns].copy()
    rating_counts = ratings.groupby("movieId").size().rename("Rating count")
    library = library.merge(rating_counts, on="movieId", how="left")
    library["Rating count"] = library["Rating count"].fillna(0).astype(int)
    selected_genre = st.session_state.library_genre
    if selected_genre != "All":
        library = library[library["genres"].str.contains(
            rf"(^|\|){selected_genre}(\||$)", regex=True, na=False
        )]
    if movie_search.strip():
        library = library[library["title"].astype(str).str.contains(
            movie_search, case=False, na=False
        )]
    st.caption(f"Showing {len(library):,} movies · {selected_genre}")
    with st.container(key="movie_table_shell"):
        if not TMDB_API_KEY:
            st.info("Add TMDB_API_KEY to .streamlit/secrets.toml to show movie posters.")

        for _, movie in library.iterrows():
            with st.container(border=True):
                poster_col, details_col = st.columns([1, 4], vertical_alignment="center")
                poster = get_poster(str(movie["title"]))
                with poster_col:
                    if poster:
                        st.image(
                            poster,
                            width=120,
                            alt=f"Poster for {movie['title']}",
                        )
                    else:
                        st.caption("Poster unavailable")
                with details_col:
                    st.subheader(str(movie["title"]))
                    st.caption(str(movie["genres"]).replace("|", " • "))
                    st.caption(f"{int(movie['Rating count']):,} ratings")
                    movie_url = movie.get("full_movie_url")
                    if pd.notna(movie_url) and str(movie_url).strip():
                        st.link_button(
                            "▶ Play",
                            str(movie_url).strip(),
                            key=f"play_link_{int(movie['movieId'])}",
                        )
                    movie_title = str(movie["title"])
                    if movie_title not in st.session_state.movie_watchlist:
                        if st.button(
                            "Add to watchlist",
                            key=f"watchlist_add_{int(movie['movieId'])}",
                            icon=":material/favorite:",
                        ):
                            st.session_state.movie_watchlist.append(movie_title)
                    else:
                        st.caption("In your watchlist")
    st.caption(f"Rating matrix sparsity: {stats['sparsity']:.1%}")

elif active_section == "Watch room":
    st.markdown("### Your watch room")
    st.info(
        "This player is for full-length videos you are authorized to watch or host, "
        "such as public-domain films or videos from a licensed provider."
    )
    if "full_movie_url" not in movies.columns:
        st.warning("Add a full_movie_url column to movies.csv to enable playback.")
    else:
        movie_urls = movies["full_movie_url"].astype("string").fillna("").str.strip()
        available = movies[movie_urls.ne("")].copy()
        if available.empty:
            st.warning("No full-movie URLs have been added yet. Add an authorized MP4 or HLS stream URL.")
        else:
            if movie_search.strip():
                available = available[available["title"].astype(str).str.contains(movie_search, case=False, na=False)]
            title_to_url = dict(zip(available["title"], available["full_movie_url"]))
            if not title_to_url:
                st.info("No playable titles match that search. Clear the search field to show all available videos.")
                st.stop()
            chosen_full_movie = st.selectbox("Choose a movie", list(title_to_url.keys()), key="full_movie_select")
            st.subheader(chosen_full_movie)
            st.video(str(title_to_url[chosen_full_movie]).strip(), alt=f"Authorized video player for {chosen_full_movie}")

st.markdown(
    '<div style="text-align:center;color:rgba(255,255,255,.68);padding:1.2rem 0">'
    'Pijush Creation · A movie night starts with a good match</div>',
    unsafe_allow_html=True,
)
