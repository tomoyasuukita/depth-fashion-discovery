import streamlit as st
import csv
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from recommendation_engine_v02 import recommend, ENT, REL, BY_NAME
from taste_dna import (
    AXIS_LABELS, EDITORIAL_PROFILE, load_products, score_products,
)

# Test deployments must never pollute production analytics.
# Set DEPTH_ANALYTICS=off (env or Streamlit secret) on any test app.
def _analytics_enabled():
    if os.environ.get("DEPTH_ANALYTICS", "").lower() == "off":
        return False
    try:
        return str(st.secrets.get("depth", {}).get("analytics", "on")).lower() != "off"
    except Exception:
        return True

ANALYTICS_ENABLED = _analytics_enabled()
DEBUG = os.environ.get("DEPTH_DEBUG", "") == "1"

try:
    from supabase import create_client
except Exception:
    create_client = None


# ============================================================
# PAGE
# ============================================================

st.set_page_config(
    page_title="DEPTH — Fashion Discovery",
    page_icon="↘",
    layout="wide"
)

BASE = Path(__file__).parent
LOG = BASE / "behavior_log.csv"

LOG_FIELDS = [
    "ts_utc",
    "session_id",
    "event",
    "source",
    "campaign",
    "selected",
    "mode",
    "entity",
    "depth",
]


# ============================================================
# QUERY PARAMS
# ============================================================

def qp(name, default="direct"):
    v = st.query_params.get(name, default)
    return v[0] if isinstance(v, list) else v


# ============================================================
# SESSION
# ============================================================

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "source" not in st.session_state:
    st.session_state.source = qp("src", "direct")

if "campaign" not in st.session_state:
    st.session_state.campaign = qp("campaign", "none")

if "logged_session" not in st.session_state:
    st.session_state.logged_session = False

if "saved_entities" not in st.session_state:
    st.session_state.saved_entities = []

if "saved_products" not in st.session_state:
    st.session_state.saved_products = []

if "lang" not in st.session_state:
    st.session_state.lang = "ja"


def t(ja, en):
    return ja if st.session_state.lang == "ja" else en


AXIS_LABELS_JA = {
    "functional_beauty": "機能美",
    "retro_future": "レトロ×未来",
    "utility_detail": "実用ディテール",
    "alternative_model": "派生モデル",
    "outdoor_city": "アウトドア×街",
    "design_twist": "意外な形",
    "color_character": "色の個性",
    "relaxed_volume": "ゆとり",
    "archive_story": "歴史・背景",
    "low_logo": "ロゴに頼らない",
}

if "focus" not in st.session_state:
    st.session_state.focus = None

if "detail_entity" not in st.session_state:
    st.session_state.detail_entity = None


# ============================================================
# SUPABASE
# ============================================================

@st.cache_resource
def get_supabase():

    if create_client is None:
        return None, "supabase library could not be imported"

    try:
        url = st.secrets["supabase"]["url"]
        key = st.secrets["supabase"]["key"]

        client = create_client(url, key)

        return client, None

    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def log_event(event, selected="", mode="", entity="", depth=""):

    if not ANALYTICS_ENABLED:
        return

    row = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "session_id": st.session_state.session_id,
        "event": event,
        "source": st.session_state.source,
        "campaign": st.session_state.campaign,
        "selected": "|".join(selected)
        if isinstance(selected, list)
        else selected,
        "mode": mode,
        "entity": entity,
        "depth": depth,
    }

    db, db_error = get_supabase()

    if db_error and DEBUG:
        st.error(f"Supabase connection error: {db_error}")

    if db is not None:

        try:
            db.table("depth_events").insert(
                row,
                returning="minimal"
            ).execute()

            return

        except Exception as e:
            if DEBUG:
                st.error(f"Supabase insert error: {type(e).__name__}: {e}")

    # Local fallback
    try:

        new = not LOG.exists()

        with LOG.open(
            "a",
            newline="",
            encoding="utf-8"
        ) as f:

            w = csv.DictWriter(
                f,
                fieldnames=LOG_FIELDS
            )

            if new:
                w.writeheader()

            w.writerow(row)

    except Exception as e:
        if DEBUG:
            st.error(f"Local log error: {type(e).__name__}: {e}")


# ============================================================
# FIRST SESSION EVENT
# ============================================================

if not st.session_state.logged_session:

    log_event("session_start")

    st.session_state.logged_session = True


# ============================================================
# ENTITY HELPERS
# ============================================================

IDMAP = {
    e["entity_id"]: e
    for e in ENT
}


def get_entity(name):

    if not name:
        return None

    return BY_NAME.get(name.lower())


def entity_depth(name):

    e = get_entity(name)

    if not e:
        return ""

    return e.get("discovery_depth", "")


# ============================================================
# VISUAL SYSTEM
# ============================================================
#
# IMPORTANT:
#
# TEMPORARY MVP VISUALS ONLY.
# They are NOT official product photography and must never be presented
# as a real product, model, archive item, or collaboration.
# Approved retailer/affiliate imagery can replace them later.
#
# The objective is:
#
#   "Does this image make the visitor understand
#    the world of the entity before reading?"
#
# ============================================================


VISUALS = {

    "WTAPS": {
        "image":
            "https://images.unsplash.com/photo-1523398002811-999ca8dec234"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "MILITARY / UTILITY / TOKYO",
        "note":
            "Uniforms, utility and the quieter side of Tokyo street.",
    },

    "DESCENDANT": {
        "image":
            "https://images.unsplash.com/photo-1523398002811-999ca8dec234"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "MILITARY / UTILITY / TOKYO",
        "note":
            "Relaxed utility, uniforms and everyday Tokyo street.",
    },

    "nonnative": {
        "image":
            "https://images.unsplash.com/photo-1506629082955-511b1aa562c8"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "UTILITY / TRAVEL / URBAN",
        "note":
            "Everyday clothing shaped by movement, utility and city life.",
    },

    "nanamica": {
        "image":
            "https://images.unsplash.com/photo-1551632811-561732d1e306"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "TECHNICAL / OUTDOOR / CITY",
        "note":
            "Outdoor function translated into calm everyday clothing.",
    },

    "THE NORTH FACE PURPLE LABEL": {
        "image":
            "https://images.unsplash.com/photo-1551632811-561732d1e306"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "TECHNICAL / JAPAN / OUTDOOR",
        "note":
            "A Japanese lens on outdoor utility and everyday design.",
    },

    "1LDK": {
        "image":
            "https://images.unsplash.com/photo-1441986300917-64674bd600d8"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "TOKYO / CONTEMPORARY / BALANCE",
        "note":
            "A Tokyo point of view connecting quiet contemporary labels.",
    },

    "UNIVERSAL PRODUCTS.": {
        "image":
            "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "EVERYDAY / BASIC / TOKYO",
        "note":
            "Ordinary wardrobe pieces refined through proportion and detail.",
    },

    "Graphpaper": {
        "image":
            "https://images.unsplash.com/photo-1490481651871-ab68de25d43d"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "MINIMAL / VOLUME / TOKYO",
        "note":
            "Clean forms, generous volume and contemporary restraint.",
    },

    "A.PRESSE": {
        "image":
            "https://images.unsplash.com/photo-1594938298603-c8148c4dae35"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "HERITAGE / VINTAGE / CRAFT",
        "note":
            "Old garments, craft, patina and reinterpretations of the familiar.",
    },

    "meanswhile": {
        "image":
            "https://images.unsplash.com/photo-1529139574466-a303027c1d8b"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "TECHNICAL / UTILITY / URBAN",
        "note":
            "Function and construction designed for everyday movement.",
    },

    "NEIGHBORHOOD": {
        "image":
            "https://images.unsplash.com/photo-1520975954732-35dd22299614"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "MOTOR / MILITARY / TOKYO",
        "note":
            "Motor culture, military references and Tokyo street identity.",
    },

    "COMOLI": {
        "image":
            "https://images.unsplash.com/photo-1523381210434-271e8be1f52b"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "QUIET / MATERIAL / JAPAN",
        "note":
            "Quiet clothing built around material, ease and everyday life.",
    },

    "AURALEE": {
        "image":
            "https://images.unsplash.com/photo-1496217590455-aa63a8350eea"
            "?auto=format&fit=crop&w=1200&q=82",
        "world":
            "MATERIAL / REFINED / QUIET",
        "note":
            "Material-first clothing with refined proportions and restraint.",
    },

}


# Different fallbacks.
# This prevents every unknown entity showing exactly the same image.

FALLBACK_IMAGES = [

    "https://images.unsplash.com/photo-1445205170230-053b83016050"
    "?auto=format&fit=crop&w=1200&q=82",

    "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab"
    "?auto=format&fit=crop&w=1200&q=82",

    "https://images.unsplash.com/photo-1523381210434-271e8be1f52b"
    "?auto=format&fit=crop&w=1200&q=82",

    "https://images.unsplash.com/photo-1441986300917-64674bd600d8"
    "?auto=format&fit=crop&w=1200&q=82",

    "https://images.unsplash.com/photo-1483985988355-763728e1935b"
    "?auto=format&fit=crop&w=1200&q=82",

]


def stable_fallback(name):

    if not name:
        return FALLBACK_IMAGES[0]

    index = sum(
        ord(c)
        for c in name
    ) % len(FALLBACK_IMAGES)

    return FALLBACK_IMAGES[index]


def visual_for(name):

    if name in VISUALS:
        return VISUALS[name]

    e = get_entity(name)

    if e:

        axes = [
            ("STREET", float(e.get("street", 0))),
            ("MINIMAL", float(e.get("minimal", 0))),
            ("UTILITY", float(e.get("utility", 0))),
            ("HERITAGE", float(e.get("heritage", 0))),
            ("TECHNICAL", float(e.get("technical", 0))),
            ("MILITARY", float(e.get("military", 0))),
        ]

        axes.sort(
            key=lambda x: x[1],
            reverse=True
        )

        world = " / ".join(
            x[0]
            for x in axes[:3]
        )

    else:
        world = "JAPAN / DISCOVERY / INDEPENDENT"

    return {
        "image": stable_fallback(name),
        "world": world,
        "note":
            "A visual mood for discovery — not official product photography.",
    }


# ============================================================
# NEW / JUST ADDED
# ============================================================
#
# MVP:
# Keep this explicit.
#
# Later:
# move to Supabase / graph metadata and automate updates.
#
# ============================================================

NEW_ENTITIES = {
    "A.PRESSE": "NEW",
    "meanswhile": "JUST ADDED",
    "THE NORTH FACE PURPLE LABEL": "DEEP CUT",
}


BADGE_JA = {
    "NEW": "新着",
    "JUST ADDED": "追加したて",
    "DEEP CUT": "深掘り",
}


def new_badge(name):

    badge = NEW_ENTITIES.get(name)
    if badge and st.session_state.lang == "ja":
        return BADGE_JA.get(badge, badge)
    return badge


# ============================================================
# RELATIONSHIP HELPERS
# ============================================================

def linked_entities(name):

    e = get_entity(name)

    if not e:
        return []

    entity_id = e["entity_id"]

    results = []

    for r in REL:

        other_id = None

        if r["from_id"] == entity_id:
            other_id = r["to_id"]

        elif r["to_id"] == entity_id:
            other_id = r["from_id"]

        if not other_id:
            continue

        other = IDMAP.get(other_id)

        if not other:
            continue

        results.append({
            "name": other["name"],
            "relation_type": r.get(
                "relation_type",
                "connection"
            ),
            "strength": float(
                r.get(
                    "strength",
                    0
                )
                or 0
            ),
            "evidence": r.get(
                "evidence",
                ""
            ),
        })

    results.sort(
        key=lambda x: x["strength"],
        reverse=True
    )

    return results


def relationship_copy(relation_type, evidence):

    relation_type = (
        relation_type
        or ""
    ).lower()

    evidence = (
        evidence
        or ""
    ).lower()

    if relation_type == "official_relation":
        return "OFFICIAL CONNECTION"

    if relation_type == "house_brand":
        return "HOUSE BRAND"

    if relation_type == "group_context":
        return "OFFICIAL CONTEXT"

    if relation_type == "taste":
        return "TASTE CONNECTION"

    if evidence == "official":
        return "OFFICIAL CONNECTION"

    return "DISCOVERY CONNECTION"


# ============================================================
# SAVE SYSTEM
# ============================================================

def save_entity(name, selected):

    if name not in st.session_state.saved_entities:

        st.session_state.saved_entities.append(name)

        log_event(
            "save_click",
            selected,
            "MY_DEPTH",
            name,
            entity_depth(name)
        )


def unsave_entity(name):

    if name in st.session_state.saved_entities:
        st.session_state.saved_entities.remove(name)


# ============================================================
# PRODUCT DISCOVERY (Taste DNA)
# ============================================================

@st.cache_data(ttl=3600)
def _catalog(catalog_version="2026-12-21-v16"):
    return load_products()


CATEGORY_JA = {
    "jacket": "ジャケット", "shirt": "シャツ", "shirt jacket": "シャツジャケット",
    "sneakers": "スニーカー", "insulated jacket": "中綿ジャケット",
    "down jacket": "ダウンジャケット", "moc shoe": "モックシューズ",
    "coat": "コート", "pants": "パンツ", "bag": "バッグ", "cap": "キャップ",
    "vest": "ベスト", "sweatshirt": "スウェット", "knit": "ニット",
}


def render_products(seed_brands, key_prefix, heading="PRODUCT DISCOVERY"):
    """CORE / NEAR / DISCOVERY product cards.

    Only verified products render. Images render only with displayable
    rights; prices only with currency + fetch date. FIND IT goes to the
    affiliate URL when present, otherwise the verified product page.
    """
    scored = score_products(
        _catalog(), EDITORIAL_PROFILE, seed_brands=set(seed_brands or [])
    )
    visible = [s for s in scored if s.classification != "OUT"]
    if not visible:
        return

    st.markdown(
        f"<div class='rule'></div><div class='k'>{heading}</div>",
        unsafe_allow_html=True,
    )
    st.caption(t(
        "ロゴではなく、デザインで選んだ実在のモデル。",
        "Real models, judged by design — not by logo.",
    ))

    groups = {}
    for s in visible:
        groups.setdefault(s.classification, []).append(s)

    for cls in ("CORE", "NEAR", "DISCOVERY"):
        items = groups.get(cls, [])
        if not items:
            continue
        gloss = {"CORE": "王道", "NEAR": "近いけど新しい",
                 "DISCOVERY": "意外な出会い"}[cls]
        st.markdown(
            f"<div class='k'>{cls} — {gloss}</div>"
            if st.session_state.lang == "ja"
            else f"<div class='k'>{cls}</div>",
            unsafe_allow_html=True,
        )
        for row_start in range(0, len(items), 3):
            row = items[row_start:row_start + 3]
            cols = st.columns(len(row))
            for col, s in zip(cols, row):
                p = s.product
                with col:
                    if p.image_displayable:
                        st.image(p.image_url, width="stretch")
                    else:
                        # No licensed image yet: a bold typographic block
                        # carries the card instead of a fake product photo.
                        st.markdown(
                            f"<div class='pblock pblock-{cls.lower()}'>"
                            f"<div class='pblock-cat'>{CATEGORY_JA.get((p.category or '').strip().lower(), (p.category or '').upper()) if st.session_state.lang == 'ja' else (p.category or '').upper()}</div>"
                            f"<div class='pblock-brand'>{p.brand}</div></div>",
                            unsafe_allow_html=True,
                        )
                    st.markdown(f"**{p.model_name}**")
                    meta = " / ".join(
                        x for x in [p.country, p.color] if x
                    )
                    if meta:
                        st.caption(meta.upper())
                    why = (p.raw.get("why_this_ja") or "").strip() \
                        if st.session_state.lang == "ja" else s.why
                    st.caption(why or s.why)
                    for axis in s.top_axes:
                        label = AXIS_LABELS_JA[axis] \
                            if st.session_state.lang == "ja" else AXIS_LABELS[axis]
                        value = int(p.dna[axis])
                        st.markdown(
                            f"<div class='dna-row'><span>{label}</span>"
                            f"<div class='dna-bar'><div style='width:{value}%'>"
                            f"</div></div></div>",
                            unsafe_allow_html=True,
                        )
                    if p.price_displayable:
                        st.caption(
                            f"{p.price} {p.currency} · "
                            + t(f"確認日 {p.fetched_at}",
                                f"checked {p.fetched_at}")
                        )
                    label = f"{p.brand} {p.model_name}"
                    if p.product_id in st.session_state.saved_products:
                        if st.button(t("保存済み ✓", "SAVED ✓"), key=f"{key_prefix}_sv_{p.product_id}"):
                            st.session_state.saved_products.remove(p.product_id)
                            st.rerun()
                    elif st.button(t("保存 +", "SAVE +"), key=f"{key_prefix}_save_{p.product_id}"):
                        st.session_state.saved_products.append(p.product_id)
                        log_event("save_click", list(seed_brands or []),
                                  cls, label, "")
                        st.rerun()
                    url = (p.affiliate_url or p.product_url or "").strip()
                    if url:
                        st.link_button(t("買える場所 ↗", "FIND IT ↗"), url)


# ============================================================
# CSS
# ============================================================

st.markdown(
    """
<style>

:root{
    --acid:#caff00;
    --ink:#0d0d0d;
    --paper:#f2f0e9;
    --muted:#74746f;
}

.stApp{
    background:var(--paper);
    color:var(--ink);
}

.block-container{
    max-width:1240px;
    padding-top:1.5rem;
    padding-bottom:5rem;
}

h1{
    font-size:clamp(4rem,9vw,8rem)!important;
    line-height:.82!important;
    letter-spacing:-.06em!important;
}

h2,
h3{
    letter-spacing:-.045em;
}

.k{
    font-size:.67rem;
    letter-spacing:.18em;
    text-transform:uppercase;
}

.rule{
    border-top:1px solid #111;
    margin:1.5rem 0 1.8rem;
}

.acid{
    background:var(--acid);
    display:inline-block;
    padding:.08rem .34rem;
}

.cardtitle{
    font-size:2rem;
    font-weight:650;
    letter-spacing:-.05em;
    line-height:1;
    margin:.3rem 0 .5rem;
}

.world{
    color:#74746f;
    font-size:.68rem;
    letter-spacing:.14em;
    text-transform:uppercase;
    margin-bottom:.6rem;
}

.visualnote{
    color:#666;
    font-size:.78rem;
    line-height:1.5;
}

.badge{
    display:inline-block;
    background:var(--acid);
    color:#111;
    font-size:.58rem;
    letter-spacing:.14em;
    padding:.18rem .35rem;
    margin-bottom:.45rem;
}

.detailbox{
    border:1px solid #111;
    padding:1.4rem;
    margin-top:.8rem;
}

.savedbox{
    border-top:1px solid #111;
    padding-top:1rem;
    margin-top:1rem;
}

div[data-testid="stImage"] img{
    border-radius:0;
}

div[data-testid="stButton"] button{
    border-radius:0;
    border:1px solid #111;
    background:#111;
    color:white;
    width:100%;
}

div[data-testid="stButton"] button:hover{
    background:var(--acid);
    color:#111;
}

div[data-testid="stMultiSelect"]
span[data-baseweb="tag"]{
    background:var(--acid);
    color:#111;
}

.visual-strip{
    border-top:1px solid #111;
    border-bottom:1px solid #111;
    padding:1rem 0;
    margin:1.2rem 0 2rem;
}
.product-ready{border:1px solid #111;padding:1rem;margin:.8rem 0;background:#f7f5ee}
.product-ready strong{display:block;margin-bottom:.35rem}
.discovery-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:.8rem 0 1.2rem}
.discovery-tile{border:1px solid #111;background:#f7f5ee;padding:12px;min-height:118px}
.discovery-tile .eyebrow{font-size:.58rem;letter-spacing:.13em;color:#6f6f69;margin-bottom:18px}
.discovery-tile .name{font-size:1.18rem;line-height:1;font-weight:700;letter-spacing:-.035em}
.discovery-tile .meta{margin-top:7px;font-size:.62rem;line-height:1.35;color:#666;text-transform:uppercase;letter-spacing:.08em}
.route-note{font-size:.72rem;color:#666;line-height:1.55;margin:.2rem 0 1rem}
.pblock{aspect-ratio:4/3;display:flex;flex-direction:column;justify-content:space-between;padding:14px;margin-bottom:10px}
.pblock-core{background:#d8ff3d;color:#111}
.pblock-near{background:#e8e4d8;color:#111}
.pblock-discovery{background:#111;color:#d8ff3d}
.pblock-cat{font-size:.62rem;letter-spacing:.14em;text-transform:uppercase;opacity:.75}
.pblock-brand{font-size:1.5rem;font-weight:800;line-height:1.05;letter-spacing:-.02em}
.dna-row{display:flex;align-items:center;gap:8px;font-size:.68rem;color:#555;margin:2px 0}
.dna-row span{min-width:6.5em}
.dna-bar{flex:1;height:5px;background:#ddd}
.dna-bar div{height:100%;background:#111}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:14px 0 6px}
.step{border:1px solid #111;padding:12px;background:#f7f5ee}
.step .n{font-size:1.6rem;font-weight:800}
.step .jp{font-weight:700}
.step .en{font-size:.62rem;letter-spacing:.1em;text-transform:uppercase;color:#666}
@media (max-width:768px){.block-container{max-width:100%;padding:1rem .85rem 4.5rem}h1{font-size:clamp(3.2rem,20vw,5.6rem)!important}.discovery-grid{gap:8px}.discovery-tile{min-height:108px;padding:10px}}
</style>
""",
    unsafe_allow_html=True
)


# ============================================================
# HEADER / HERO — say what this is in one glance, JP first
# ============================================================

st.markdown(
    """
<div class='k'>
DEPTH / FASHION DISCOVERY
</div>
<div class='rule'></div>
""",
    unsafe_allow_html=True
)

st.markdown(
    "<div style='font-size:clamp(2.6rem,8vw,4.6rem);font-weight:800;"
    "line-height:1.08;letter-spacing:-.02em'>"
    + t("知らない服に、<br>出会う。", "Find what you didn't<br>know to search for.")
    + "</div>",
    unsafe_allow_html=True,
)
st.write(t(
    "好きなブランドを1つ選ぶだけ。似ているのに知らなかった服・靴・バッグが出てきます。",
    "Pick one brand you like. DEPTH surfaces clothes, shoes and bags "
    "you didn't know existed.",
))
st.markdown(
    """
<div class='steps'>
  <div class='step'><div class='n'>1</div><div class='jp'>選ぶ</div><div class='en'>Pick a favourite</div></div>
  <div class='step'><div class='n'>2</div><div class='jp'>出会う</div><div class='en'>Discover</div></div>
  <div class='step'><div class='n'>3</div><div class='jp'>保存・買う</div><div class='en'>Save / Buy</div></div>
</div>
""",
    unsafe_allow_html=True,
)



# ============================================================
# MY DEPTH
# ============================================================

with st.expander(
    t(f"保存したもの / {len(st.session_state.saved_entities)}件", f"MY DEPTH / {len(st.session_state.saved_entities)} SAVED"),
    expanded=False
):

    if not st.session_state.saved_entities:

        st.caption(
            "Save discoveries you want to return to."
        )

    else:

        saved_cols = st.columns(
            min(
                3,
                len(st.session_state.saved_entities)
            )
        )

        for col, name in zip(
            saved_cols,
            st.session_state.saved_entities[:3]
        ):

            with col:

                v = visual_for(name)

                st.image(
                    v["image"],
                    width="stretch"
                )

                st.markdown(
                    f"**{name}**"
                )

                st.caption(
                    v["world"]
                )

                if st.button(
                    t("外す", "REMOVE"),
                    key=f"remove_{name}"
                ):

                    unsave_entity(name)

                    st.rerun()


# ============================================================
# 01 / TASTE
# ============================================================

choices = [
    e["name"]
    for e in ENT
    if e["type"] in (
        "brand",
        "shop",
        "line"
    )
]

st.markdown(
    "<div class='rule'></div><div class='k'>01 / "
    + t("好きなものを選ぶ", "YOUR TASTE") + "</div>",
    unsafe_allow_html=True,
)

st.markdown(t(
    "好きなブランド・ショップ・ラインを最大5つまで。",
    "Choose up to five brands, shops or lines you already like.",
))

selected = st.multiselect(
    "Taste",
    choices,
    default=[],
    max_selections=5,
    placeholder=t("ブランド名で探す…", "Start with a brand…"),
    label_visibility="collapsed"
)

c1, c2, c3, c4, c5 = st.columns(5)

with c1:
    street = st.toggle(t("ストリート","STREET"), False)
with c2:
    military = st.toggle(t("ミリタリー","MILITARY"), False)
with c3:
    technical = st.toggle(t("テック","TECHNICAL"), False)
with c4:
    minimal = st.toggle(t("ミニマル","MINIMAL"), False)
with c5:
    heritage = st.toggle(t("ヘリテージ","HERITAGE"), False)

extra = {}

for k, v in [
    ("street", street),
    ("military", military),
    ("technical", technical),
    ("minimal", minimal),
    ("heritage", heritage),
]:

    if v:
        extra[k] = 100

# Product picks come right after step 1 (pick), and respond to it.
render_products(
    selected, "home",
    t("あなたへのおすすめ", "FOR YOU") if selected
    else t("今のおすすめ", "EDITORIAL PICKS"),
)


# ============================================================
# RECOMMENDATIONS
# ============================================================

if selected:

    r = recommend(
        selected,
        extra or None
    )

    state_signature = (
        tuple(selected),
        tuple(sorted(extra))
    )

    if (
        st.session_state.get("last_selected")
        != state_signature
    ):

        log_event(
            "recommendation_view",
            selected
        )

        st.session_state.last_selected = (
            state_signature
        )


    # ========================================================
    # 02 / NEXT DISCOVERY
    # ========================================================

    st.markdown(
        "<div class='rule'></div><div class='k'>02 / "
        + t("次の出会い", "NEXT DISCOVERY")
        + "</div>",
        unsafe_allow_html=True
    )


    cards = [

        (
            t("王道", "SAFE"),
            r["SAFE"],
            t("安心して選べる、近い存在。", "Familiar enough to trust.")
        ),

        (
            t("深掘り", "GO DEEPER"),
            r["GO_DEEPER"],
            t("好きな糸口から、少し先へ。", "A familiar thread, taken somewhere less obvious.")
        ),

        (
            t("意外な出会い", "SURPRISE ME"),
            r["SURPRISE_ME"],
            t("自分では探さなかったはずの1つ。", "The one you probably weren't going to search for.")
        ),
    ]


    cols = st.columns(3)


    for col, (
        mode,
        item,
        copy
    ) in zip(
        cols,
        cards
    ):

        with col:

            name = item["name"]

            visual = visual_for(name)

            badge = new_badge(name)

            if badge:

                st.markdown(
                    f"<span class='badge'>{badge}</span>",
                    unsafe_allow_html=True
                )

            st.markdown(
                f"<div class='k'>{mode}</div>",
                unsafe_allow_html=True
            )

            st.markdown(
                f"<div class='cardtitle'>{name}</div>",
                unsafe_allow_html=True
            )

            st.markdown(
                f"<div class='world'>{visual['world']}</div>",
                unsafe_allow_html=True
            )

            st.image(
                visual["image"],
                width="stretch"
            )

            st.markdown(
                "<div class='world'>EDITORIAL MOOD / NOT A PRODUCT</div>",
                unsafe_allow_html=True
            )

            st.markdown(
                f"<div class='visualnote'>{visual['note']}</div>",
                unsafe_allow_html=True
            )

            st.caption(copy)
            st.caption(t("開く → 理由を見る → 保存 / 深掘り / 買える場所", "OPEN → WHY THIS → SAVE / GO DEEPER / FIND IT"))


            if st.button(
                t("くわしく見る ↘", "EXPLORE ↘"),
                key=f"x_{mode}_{name}"
            ):

                log_event(
                    "explore_click",
                    selected,
                    mode,
                    name,
                    item.get(
                        "depth",
                        ""
                    )
                )

                log_event(
                    "detail_view",
                    selected,
                    mode,
                    name,
                    item.get(
                        "depth",
                        ""
                    )
                )

                st.session_state.focus = name
                st.session_state.detail_entity = name

                st.rerun()


            if name in st.session_state.saved_entities:

                if st.button(
                    t("保存済み ✓", "SAVED ✓"),
                    key=f"saved_{mode}_{name}"
                ):

                    unsave_entity(name)

                    st.rerun()

            else:

                if st.button(
                    t("保存 +", "SAVE TO MY DEPTH +"),
                    key=f"save_{mode}_{name}"
                ):

                    save_entity(
                        name,
                        selected
                    )

                    st.rerun()


    # ========================================================
    # DISCOVERY DETAIL
    # ========================================================

    detail_name = (
        st.session_state.detail_entity
    )

    if detail_name:

        detail_visual = visual_for(
            detail_name
        )

        detail_entity = get_entity(
            detail_name
        )

        st.markdown(
            "<div class='rule'></div><div class='k'>"
            + t("くわしく見る", "DISCOVERY DETAIL") + "</div>",
            unsafe_allow_html=True,
        )

        left, right = st.columns(
            [1, 1],
            gap="large"
        )

        with left:

            st.image(
                detail_visual["image"],
                width="stretch"
            )

        with right:

            badge = new_badge(
                detail_name
            )

            if badge:

                st.markdown(
                    f"<span class='badge'>{badge}</span>",
                    unsafe_allow_html=True
                )

            st.markdown(
                f"## {detail_name}"
            )

            st.markdown(
                f"<div class='world'>{detail_visual['world']}</div>",
                unsafe_allow_html=True
            )

            st.write(
                detail_visual["note"]
            )

            st.markdown(
                """
                <div class="product-ready">
                    <strong>PRODUCT DISCOVERY / COMING NEXT</strong>
                    Real product, look and archive imagery will appear here only
                    when an approved retailer, affiliate feed or other authorized
                    source is connected. DEPTH will not substitute AI-made products.
                </div>
                """,
                unsafe_allow_html=True
            )

            if detail_entity:

                st.caption(
                    "DISCOVERY DEPTH / "
                    + detail_entity.get(
                        "discovery_depth",
                        "Explore"
                    ).upper()
                )

                st.caption(
                    "ORIGIN / "
                    + detail_entity.get(
                        "origin",
                        "Japan"
                    ).upper()
                )

            if (
                detail_name
                not in
                st.session_state.saved_entities
            ):

                if st.button(
                    t("保存 ↘", "SAVE TO MY DEPTH ↘"),
                    key=f"detail_save_{detail_name}"
                ):

                    save_entity(
                        detail_name,
                        selected
                    )

                    st.rerun()

            else:

                st.markdown(
                    "<span class='acid'>SAVED TO MY DEPTH ✓</span>",
                    unsafe_allow_html=True
                )


    # ========================================================
    # FOCUS
    # ========================================================

    focus = (
        st.session_state.focus
        or r["GO_DEEPER"]["name"]
    )


    # ========================================================
    # 03 / RABBIT HOLE
    # ========================================================

    st.markdown(
        "<div class='rule'></div><div class='k'>03 / "
        + t("つながりをたどる", "RABBIT HOLE") + "</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        t(f"## {focus} から、さらに深く ↘", f"## From {focus}, keep going ↘")
    )


    links = linked_entities(
        focus
    )


    # Fallback discovery path
    if not links:

        fallback_names = [
            "nonnative",
            "nanamica",
            "THE NORTH FACE PURPLE LABEL",
        ]

        links = [
            {
                "name": x,
                "relation_type":
                    "taste",
                "strength":
                    50,
                "evidence":
                    "hypothesis",
            }
            for x in fallback_names
            if x.lower() in BY_NAME
            and x != focus
        ]


    # Don't repeat current focus
    links = [
        x
        for x in links
        if x["name"] != focus
    ]


    rabbit_cols = st.columns(3)


    for col, link in zip(
        rabbit_cols,
        links[:3]
    ):

        with col:

            name = link["name"]

            visual = visual_for(
                name
            )

            badge = new_badge(
                name
            )

            if badge:

                st.markdown(
                    f"<span class='badge'>{badge}</span>",
                    unsafe_allow_html=True
                )

            st.markdown(
                f"<div class='cardtitle'>{name}</div>",
                unsafe_allow_html=True
            )

            st.markdown(
                f"<div class='world'>{visual['world']}</div>",
                unsafe_allow_html=True
            )

            st.image(
                visual["image"],
                width="stretch"
            )

            relation_label = (
                relationship_copy(
                    link["relation_type"],
                    link["evidence"]
                )
            )

            st.markdown(
                f"<div class='k'>{relation_label}</div>",
                unsafe_allow_html=True
            )

            st.caption(
                visual["note"]
            )


            if st.button(
                "GO ↘",
                key=f"rh_{focus}_{name}"
            ):

                log_event(
                    "rabbit_hole_click",
                    selected,
                    "RABBIT_HOLE",
                    name,
                    entity_depth(name)
                )

                log_event(
                    "detail_view",
                    selected,
                    "RABBIT_HOLE",
                    name,
                    entity_depth(name)
                )

                st.session_state.focus = name
                st.session_state.detail_entity = name

                st.rerun()


            if (
                name
                not in
                st.session_state.saved_entities
            ):

                if st.button(
                    t("保存 +", "SAVE +"),
                    key=f"rabbit_save_{focus}_{name}"
                ):

                    save_entity(
                        name,
                        selected
                    )

                    st.rerun()

            else:

                st.caption(
                    t("保存済み ✓", "SAVED TO MY DEPTH ✓")
                )


    # ========================================================
    # 04 / FIND IT
    # ========================================================

    st.markdown(
        "<div class='rule'></div><div class='k'>04 / "
        + t("買える場所", "FIND IT") + "</div>",
        unsafe_allow_html=True
    )

    st.write(t(
        "気になるもの、見つかりましたか？",
        "Found something worth chasing?",
    ))

    if st.button(
        t(f"{focus} の買える場所 ↗", f"FIND {focus.upper()} ↗")
    ):

        log_event(
            "find_it_click",
            selected,
            "FIND_IT",
            focus,
            entity_depth(focus)
        )

        st.info(t(
            "興味を記録しました。買える場所は、需要の確認後に接続します。",
            "Interest recorded. Purchase destinations will be connected "
            "after MVP demand validation.",
        ))



# ============================================================
# EMPTY STATE
# ============================================================

else:

    st.markdown(
        "<div class='rule'></div><div class='k'>"
        + t("まずはここから", "START SOMEWHERE") + "</div>",
        unsafe_allow_html=True
    )

    st.markdown(t("### まずは1つ選んでみてください。", "### Start with something you already like."))
    st.write(t(
        "選ぶと、王道・深掘り・意外な出会いの3つが出てきます。",
        "DEPTH will surface a familiar connection, a deeper cut and a "
        "less obvious discovery.",
    ))
    st.caption(t(
        "モデル・スニーカー・コラボ・アーカイブも、確認できたものから順に増やしていきます。",
        "Models, sneakers, collaborations and archive pieces are planned for the "
        "Fashion Graph as verified data sources are connected.",
    ))



# ============================================================
# RETURN REASON
# ============================================================

st.markdown(
    "<div class='rule'></div><div class='k'>"
    + t("また、深く", "COME BACK DEEPER") + "</div>",
    unsafe_allow_html=True
)

st.markdown(t(
    "### 刺さったものは保存。知らなかったものに、また出会いに。",
    "### Save what hits. Return for what you did not know to search for.",
))

st.caption(t(
    "ブランド・ライン・ショップ・モデル・コラボ、そしてアーカイブまで、つながりを少しずつ広げています。",
    "DEPTH is building a Fashion Graph across brands, lines, shops, models, "
    "collaborations and — later — archive pieces. Current behavior events are "
    "measured for validation; recommendation rules are not automatically rewritten "
    "from low-volume data.",
))


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    lang_choice = st.radio(
        "Language", ["日本語", "EN"],
        index=0 if st.session_state.lang == "ja" else 1,
        horizontal=True, label_visibility="collapsed",
    )
    new_lang = "ja" if lang_choice == "日本語" else "en"
    if new_lang != st.session_state.lang:
        st.session_state.lang = new_lang
        st.rerun()

    st.markdown(
        "### DEPTH"
    )

    st.caption(
        "Taste-driven Fashion Discovery"
    )

    st.markdown("---")

    saved_total = (
        len(st.session_state.saved_entities)
        + len(st.session_state.saved_products)
    )
    st.markdown(t(f"**保存したもの — {saved_total}件**", f"**MY DEPTH — {saved_total} SAVED**"))

    if saved_total:

        for name in st.session_state.saved_entities:
            st.caption(f"↘ {name}")

        catalog_by_id = {p.product_id: p for p in _catalog()}
        for pid in st.session_state.saved_products:
            item = catalog_by_id.get(pid)
            if item:
                st.caption(f"↘ {item.brand} — {item.model_name}")

    else:

        st.caption(
            t("まだ保存がありません。", "Nothing saved yet.")
        )

    st.markdown("---")
