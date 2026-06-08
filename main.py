import streamlit as st
import json
import pandas as pd

# ------------------------------------------------------------------------------
# PAGE CONFIG & STYLING
# ------------------------------------------------------------------------------
st.set_page_config(
    page_title="Image Classifier Review",
    page_icon="🏠",
    layout="wide",
)
# Scroll to top if flag is set (only after pagination change)
if st.session_state.get("scroll_to_top", False):
    st.markdown(
        """
        <script>
            window.scrollTo(0, 0);
        </script>
        """,
        unsafe_allow_html=True
    )
    st.session_state.scroll_to_top = False
st.markdown("""
<style>
    .stApp {
        background: #0d0f14;
        color: #e8e6e1;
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
    div[data-testid="stVerticalBlock"] > div[data-testid="stVerticalBlock"] {
        background: #161820;
        border: 1px solid #252830;
        border-radius: 12px;
        padding: 16px;
        transition: border-color 0.2s;
        height: 100%;
    }
    div[data-testid="stVerticalBlock"] > div[data-testid="stVerticalBlock"]:hover {
        border-color: #3a3d4a;
    }
</style>
""", unsafe_allow_html=True)

# ------------------------------------------------------------------------------
# DATA LOADING
# ------------------------------------------------------------------------------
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

# ------------------------------------------------------------------------------
# SIDEBAR
# ------------------------------------------------------------------------------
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
    filter_class = st.multiselect(
        "Classification",
        ["original", "digitally_altered", "unknown"],
        default=["original", "digitally_altered", "unknown"]
    )
    filter_conf = st.multiselect(
        "Confidence",
        ["high", "medium", "low","unknown"],
        default=["high", "medium", "low","unknown"]
    )
    show_images = st.toggle("Show images", value=True)
    show_desc = st.toggle("Show descriptions", value=True)

    items_per_page = 20

# ------------------------------------------------------------------------------
# PARSE JSON (cached)
# ------------------------------------------------------------------------------
@st.cache_data
def parse_items(raw):
    """Convert raw JSON list to a list of normalised dicts."""
    rows = []
    for item in raw:
        if "result" in item:
            r = item.get("result", "{}")
            if isinstance(r, str):
                try:
                    r = json.loads(r)
                except Exception:
                    r = {}
        else:
            r = item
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

# ------------------------------------------------------------------------------
# MAIN APP
# ------------------------------------------------------------------------------
st.markdown("# 🏠 Image Classifier Review")

if raw_data is None:
    st.info("Place `zillow_results.json` next to this script, or upload a file in the sidebar.")
    st.stop()

# Parse all items (cached)
all_items = parse_items(raw_data)
# Apply filters (cached based on filter values)
@st.cache_data
def filter_items(items, class_filter, conf_filter):
    return [
        i for i in items
        if i["classification"] in class_filter and i["confidence"] in conf_filter
    ]

filtered_items = filter_items(all_items, tuple(filter_class), tuple(filter_conf))

# ------------------------------------------------------------------------------
# SUMMARY METRICS
# ------------------------------------------------------------------------------
total = len(filtered_items)
originals = sum(1 for i in filtered_items if i["classification"] == "original")
digitally_altered = sum(1 for i in filtered_items if i["classification"] == "digitally_altered")
flagged = sum(1 for i in filtered_items if i["alterations"])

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

# ------------------------------------------------------------------------------
# GRID DISPLAY (using native Streamlit components)
# ------------------------------------------------------------------------------
cols_per_row = 2
cols = st.columns(cols_per_row)

# Pagination calculation
total_pages = max(1, (len(filtered_items) + items_per_page - 1) // items_per_page)

# Get current page from session state or default to 1
if "current_page" not in st.session_state:
    st.session_state.current_page = 1

# Ensure page is within valid range after filtering changes
if st.session_state.current_page > total_pages:
    st.session_state.current_page = total_pages

start_idx = (st.session_state.current_page - 1) * items_per_page
end_idx = start_idx + items_per_page
paged_items = filtered_items[start_idx:end_idx]

# Display the grid
for idx, item in enumerate(paged_items):
    with cols[idx % cols_per_row]:
        with st.container(border=True):
            # Image (browser loads it directly, no server download)
            if show_images and item["url"]:
                st.image(item["url"], width='stretch')

            # Badges row (using columns for inline layout)
            badge_cols = st.columns([1, 1, 2])
            with badge_cols[0]:
                st.markdown(
                    f"<span style='background:#1a3a2a;color:#4ade80;padding:2px 8px;border-radius:12px;font-size:11px;font-weight:600;'>"
                    f"{item['classification'].upper()}</span>",
                    unsafe_allow_html=True
                )
            with badge_cols[1]:
                color_map = {"high": "#60a5fa", "medium": "#facc15", "low": "#c084fc"}
                bg_map = {"high": "#1a2a3a", "medium": "#2a2a1a", "low": "#2a1a2a"}
                conf_color = color_map.get(item["confidence"], "#888")
                conf_bg = bg_map.get(item["confidence"], "#1a1a1a")
                st.markdown(
                    f"<span style='background:{conf_bg};color:{conf_color};padding:2px 8px;border-radius:12px;font-size:11px;font-weight:600;'>"
                    f"{item['confidence'].upper()}</span>",
                    unsafe_allow_html=True
                )
            with badge_cols[2]:
                st.caption(f"🏷️ {item['room_type']}")

            # Furnished status
            st.caption(f"🛋️ Furnished: {item['furnished_status']}")

            # Alterations
            if item["alterations"]:
                alt_text = ", ".join(item["alterations"])
                st.markdown(
                    f"<span style='background:#2a1a1a;color:#f87171;padding:2px 6px;border-radius:4px;font-size:11px;'>"
                    f"⚠️ {alt_text}</span>",
                    unsafe_allow_html=True
                )
            else:
                st.caption("✅ No alterations")

            # Description (collapsible or plain text)
            if show_desc and item["description"]:
                with st.expander("📝 Description"):
                    st.write(item["description"])

# ------------------------------------------------------------------------------
# PAGINATION CONTROLS (at the bottom) + AUTO SCROLL TO TOP
# ------------------------------------------------------------------------------
st.markdown("---")
col_page1, col_page2, col_page3 = st.columns([2, 3, 5])

with col_page1:
    new_page = st.number_input(
        "Page",
        min_value=1,
        max_value=total_pages,
        value=st.session_state.current_page,
        step=1,
        key="page_input_bottom"
    )
    if new_page != st.session_state.current_page:
        st.session_state.current_page = new_page
        st.session_state.scroll_to_top = True   # 🚩 flag for JS
        st.rerun()

with col_page2:
    st.caption(f"Page {st.session_state.current_page} of {total_pages}  ·  {len(filtered_items)} items total")

with col_page3:
    st.write("")
# ------------------------------------------------------------------------------
# RAW TABLE (with download)
# ------------------------------------------------------------------------------
with st.expander("📊 Raw Table (filtered data)"):
    df = pd.DataFrame(filtered_items)
    df["alterations"] = df["alterations"].apply(lambda x: ", ".join(x) if x else "—")
    st.dataframe(df, width='stretch')
    st.download_button(
        "⬇ Download CSV",
        df.to_csv(index=False),
        "filtered_results.csv",
        "text/csv"
    )