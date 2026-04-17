import streamlit as st
import json
import pandas as pd
from PIL import Image
import requests
from io import BytesIO

st.set_page_config(
    page_title="Image Classifier Review",
    page_icon="🏠",
    layout="wide",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Syne:wght@400;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Syne', sans-serif;
}

.stApp {
    background: #0d0f14;
    color: #e8e6e1;
}

.badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    font-family: 'DM Mono', monospace;
}

.badge-original  { background: #1a3a2a; color: #4ade80; border: 1px solid #2d6a4a; }
.badge-digitally_altered   { background: #3a1a1a; color: #f87171; border: 1px solid #6a2d2d; }
.badge-high      { background: #1a2a3a; color: #60a5fa; border: 1px solid #2d4a6a; }
.badge-medium    { background: #2a2a1a; color: #facc15; border: 1px solid #5a5a2d; }
.badge-low       { background: #2a1a2a; color: #c084fc; border: 1px solid #5a2d6a; }

.card {
    background: #161820;
    border: 1px solid #252830;
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 12px;
    transition: border-color 0.2s;
}

.card:hover { border-color: #3a3d4a; }

.room-tag {
    font-family: 'DM Mono', monospace;
    font-size: 11px;
    color: #888;
    background: #1e2028;
    padding: 2px 8px;
    border-radius: 4px;
}

.desc-text {
    font-size: 13px;
    line-height: 1.6;
    color: #9a9a9a;
    font-family: 'DM Mono', monospace;
}

.alteration-chip {
    display: inline-block;
    background: #2a1a1a;
    color: #f87171;
    border: 1px solid #4a2a2a;
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-family: 'DM Mono', monospace;
    margin: 2px;
}

.metric-box {
    background: #161820;
    border: 1px solid #252830;
    border-radius: 10px;
    padding: 16px 20px;
    text-align: center;
}

.metric-val {
    font-size: 32px;
    font-weight: 800;
    line-height: 1;
}

.metric-label {
    font-size: 12px;
    color: #666;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-top: 4px;
}

h1 { font-weight: 800 !important; letter-spacing: -0.02em !important; }

/* Equal-height cards across columns */
[data-testid="stHorizontalBlock"] {
    align-items: stretch !important;
}
[data-testid="stColumn"] {
    display: flex !important;
    flex-direction: column !important;
}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] {
    flex: 1 !important;
    display: flex !important;
    flex-direction: column !important;
}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > div:last-child {
    flex: 1 !important;
    display: flex !important;
    flex-direction: column !important;
}
.card {
    flex: 1 !important;
    display: flex !important;
    flex-direction: column !important;
}
.desc-text {
    flex: 1;
    overflow-y: auto;
}
</style>
""", unsafe_allow_html=True)

# ── Default file + upload override ───────────────────────────────────────────
DEFAULT_FILE = "zillow_results.json"

def load_default_file():
    try:
        with open(DEFAULT_FILE, "r") as fh:
            data = json.load(fh)
        return data, None
    except FileNotFoundError:
        return None, f"`{DEFAULT_FILE}` not found in the working directory."
    except Exception as e:
        return None, str(e)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 📂 Load Data")

    uploaded = st.file_uploader("Upload JSON to override default", type=["json"])

    raw_data = None
    if uploaded:
        try:
            raw_data = json.load(uploaded)
            st.success(f"Loaded {len(raw_data)} items from **{uploaded.name}**")
        except Exception as e:
            st.error(f"Could not parse file: {e}")
    else:
        default_data, err = load_default_file()
        if default_data is not None:
            raw_data = default_data
            st.info(f"Using **{DEFAULT_FILE}** — {len(raw_data)} items")
        else:
            st.warning(err)

    st.divider()
    st.markdown("### 🔍 Filters")
    filter_class = st.multiselect("Classification", ["original", "digitally_altered", "unknown"], default=["original", "digitally_altered", "unknown"])
    filter_conf  = st.multiselect("Confidence",     ["high", "medium", "low"],          default=["high", "medium", "low"])
    show_images  = st.toggle("Show images", value=True)
    show_desc    = st.toggle("Show descriptions", value=True)

# ── Parse and normalise ───────────────────────────────────────────────────────
@st.cache_data
def parse_items(raw):
    rows = []
    for item in raw:
        r = item.get("result", "{}")
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = {}
        rows.append({
            "url": item.get("url", ""),
            "classification": r.get("classification", "unknown"),
            "confidence": r.get("confidence", "unknown"),
            "room_type": r.get("room_type", "unknown"),
            "furnished_status": r.get("furnished_status", "unknown"),
            "alterations": r.get("alterations_detected", []),
            "description": r.get("description", ""),
        })
    return rows

@st.cache_data(show_spinner=False)
def fetch_image(url):
    try:
        resp = requests.get(url, timeout=6)
        return Image.open(BytesIO(resp.content))
    except Exception:
        return None

def badge(text, kind):
    cls = f"badge-{kind.lower()}" if kind.lower() in ("original","digitally_altered","high","medium","low") else "badge-high"
    return f'<span class="badge {cls}">{text}</span>'

# ── Main ──────────────────────────────────────────────────────────────────────
st.markdown("# 🏠 Image Classifier Review")

if raw_data is None:
    st.info("Place `zillow_results.json` next to this script, or upload a file in the sidebar.")
    st.stop()

items = parse_items(raw_data)

# Apply filters
items = [i for i in items if i["classification"] in filter_class and i["confidence"] in filter_conf]

# ── Summary metrics ───────────────────────────────────────────────────────────
total     = len(items)
originals = sum(1 for i in items if i["classification"] == "original")
digitally_altered   = sum(1 for i in items if i["classification"] == "digitally_altered")
flagged   = sum(1 for i in items if i["alterations"])

c1, c2, c3, c4 = st.columns(4)
for col, val, label, color in [
    (c1, total,     "Total Images",   "#e8e6e1"),
    (c2, originals, "Original",       "#4ade80"),
    (c3, digitally_altered,   "digitally_altered",        "#f87171"),
    (c4, flagged,   "With Flags",     "#facc15"),
]:
    col.markdown(f"""
    <div class="metric-box">
        <div class="metric-val" style="color:{color}">{val}</div>
        <div class="metric-label">{label}</div>
    </div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Grid view ────────────────────────────────────────────────────────────────
cols_per_row = st.select_slider("Columns", options=[1, 2, 3, 4], value=3)
cols = st.columns(cols_per_row)

for idx, item in enumerate(items):
    with cols[idx % cols_per_row]:
        cls   = item["classification"]
        conf  = item["confidence"]
        alts  = item["alterations"]

        img_html = ""
        if show_images:
            img = fetch_image(item["url"])
            if img:
                st.image(img, width='stretch')

        alt_chips = "".join(f'<span class="alteration-chip">{a}</span>' for a in alts) if alts else '<span style="color:#555;font-size:12px;font-family:\'DM Mono\',monospace">none</span>'

        desc_block = f'<div class="desc-text" style="margin-top:8px">{item["description"]}</div>' if show_desc else ""

        st.markdown(f"""
        <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px">
                {badge(cls, cls)} {badge(conf, conf)}
                <span class="room-tag">{item['room_type']}</span>
            </div>
            <div style="margin-top:8px;font-size:12px;color:#666">
                Furnished: <span style="color:#aaa">{item['furnished_status']}</span>
            </div>
            <div style="margin-top:6px;font-size:12px;color:#666">Alterations: {alt_chips}</div>
            {desc_block}
        </div>""", unsafe_allow_html=True)

# ── Raw table ─────────────────────────────────────────────────────────────────
with st.expander("📊 Raw Table"):
    df = pd.DataFrame(items)
    df["alterations"] = df["alterations"].apply(lambda x: ", ".join(x) if x else "—")
    st.dataframe(df, width='stretch')
    st.download_button("⬇ Download CSV", df.to_csv(index=False), "results.csv", "text/csv")