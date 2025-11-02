
import streamlit as st
import pandas as pd
import numpy as np
import yaml
from streamlit_echarts import st_echarts

st.set_page_config(page_title="Life ETL → Cashflow Demo (YAML)", layout="wide")

@st.cache_data
def load_data():
    return pd.read_csv("data/raw_policies.csv", parse_dates=["issue_date"])

@st.cache_data
def load_dag():
    with open("dag.yaml","r") as f:
        return yaml.safe_load(f)

df_raw = load_data()
dag_cfg = load_dag()

def cleanse(df: pd.DataFrame) -> pd.DataFrame:
    df2 = df.copy()
    df2["premium"] = df2["premium"].abs()
    mode_map = {"monthly":"MN", "quarterly":"QT", "annual":"AN"}
    df2["mode_std"] = df2["mode"].map(mode_map)
    df2["product_code"] = df2["product_code"].fillna("UNKNOWN")
    return df2

df_clean = cleanse(df_raw)

st.sidebar.title("Controls")
cohort = st.sidebar.selectbox("Currency filter", ["All","EUR","USD","GBP"])
slice_mode = st.sidebar.radio("DAG Slice", ["none","forward","back","both"], horizontal=True)

# Track expansion state per expandable node
if "expanded_bundles" not in st.session_state:
    st.session_state.expanded_bundles = set()
if "focus_node" not in st.session_state:
    st.session_state.focus_node = None

st.title("Life ETL → Cashflow (POC)")
st.caption("YAML-driven DAG • Expandable bundles • Forward/backward slicing • DQ & mapping visuals")

df_view = df_raw if cohort=="All" else df_raw[df_raw["currency"]==cohort]
c1,c2,c3,c4 = st.columns(4)
with c1: st.metric("Records (raw)", len(df_view))
with c2: st.metric("Invalid premiums", int((df_view['premium']<0).sum()))
with c3: st.metric("Missing product_code", int(df_view['product_code'].isna().sum()))
with c4: st.metric("Currencies", df_view['currency'].nunique())

with st.expander("Data sample", expanded=False):
    st.dataframe(df_view.head(20))

# ===================== YAML-driven DAG =====================
st.markdown("### Interactive ETL Flow (from YAML)")
st.caption("Click an expandable bundle (e.g., Mapping Bundle) to expand/collapse. Click any node to focus, then use the sidebar to slice.")

def build_from_yaml(cfg, expanded_ids):
    # Index nodes
    node_idx = {n["id"]: n for n in cfg["nodes"]}
    expandable = {n["id"] for n in cfg["nodes"] if n.get("expandable")}
    children_map = {n["id"]: [c["id"] for c in n.get("children", [])] for n in cfg["nodes"] if n.get("children")}

    # Visible nodes: start with top-level nodes; include children only for expanded bundles
    visible_ids = set()
    for n in cfg["nodes"]:
        if n.get("children"):
            if n["id"] in expanded_ids:
                visible_ids |= set(children_map[n["id"]])
            visible_ids.add(n["id"])
        else:
            visible_ids.add(n["id"])

    # Visible edges: base edges + child chain edges when expanded
    base_edges = [(s,t) for s,t in cfg["edges"] if (s in visible_ids and t in visible_ids)]
    # Node visuals
    def sym_size(sym):
        return 70 if sym=="diamond" else 55
    e_nodes = [{
        "id": nid,
        "name": (node_idx[nid].get("label") or nid) + ((" (expanded)" if nid in expanded_ids and nid in expandable else "")),
        "symbol": node_idx[nid].get("symbol","circle"),
        "category": node_idx[nid].get("category","Other"),
        "symbolSize": sym_size(node_idx[nid].get("symbol","circle")),
    } for nid in visible_ids]

    e_edges = [{"source": s, "target": t} for s,t in base_edges]
    return e_nodes, e_edges, expandable

def filter_slice(nodes, edges, focus_id, mode):
    if mode=="none" or not focus_id:
        return nodes, edges
    adj_fwd, adj_back = {}, {}
    for e in edges:
        s,t = e["source"], e["target"]
        adj_fwd.setdefault(s, []).append(t)
        adj_back.setdefault(t, []).append(s)
    keep = set([focus_id])
    if mode in ("forward","both"):
        q=[focus_id]
        while q:
            u=q.pop(0)
            for v in adj_fwd.get(u, []):
                if v not in keep:
                    keep.add(v); q.append(v)
    if mode in ("back","both"):
        q=[focus_id]
        while q:
            u=q.pop(0)
            for v in adj_back.get(u, []):
                if v not in keep:
                    keep.add(v); q.append(v)
    nodes2 = [n for n in nodes if n["id"] in keep]
    edges2 = [e for e in edges if e["source"] in keep and e["target"] in keep]
    return nodes2, edges2

def dag_chart(cfg, expanded_ids, focus_id, slice_mode):
    nodes, edges, expandable = build_from_yaml(cfg, expanded_ids)
    nodes2, edges2 = filter_slice(nodes, edges, focus_id, slice_mode)
    categories = [{"name":c} for c in sorted({n["category"] for n in nodes})]
    option = {
        "tooltip": {"show": True},
        "series": [{
            "type": "graph",
            "layout": "force",
            "roam": True,
            "draggable": True,
            "label": {"show": True},
            "categories": categories,
            "data": nodes2,
            "edges": edges2,
            "emphasis": {"focus": "adjacency"},
            "force": {"repulsion": 500, "edgeLength": 160, "gravity": 0.05},
        }]
    }
    events = {"click": "function(params) { return params.data && params.data.id ? params.data.id : null; }"}
    return option, events, expandable

colA, colB = st.columns([2,1])
with colA:
    option, events, expandable = dag_chart(dag_cfg, st.session_state.expanded_bundles, st.session_state.focus_node, slice_mode)
    clicked = st_echarts(options=option, events=events, height="520px", key=f"dag-yaml-{len(st.session_state.expanded_bundles)}-{slice_mode}")
with colB:
    st.subheader("DAG Controls")
    st.write("Focused node:", st.session_state.focus_node or "—")
    st.write("Expanded bundles:", ", ".join(sorted(st.session_state.expanded_bundles)) or "—")
    if clicked:
        st.session_state.focus_node = clicked
        if clicked in expandable:
            if clicked in st.session_state.expanded_bundles:
                st.session_state.expanded_bundles.remove(clicked)
            else:
                st.session_state.expanded_bundles.add(clicked)

# ===================== DQ & Profiling =====================
st.markdown("## Data Quality & Profiling")

rules = {
    "Negative Premium": (df_raw["premium"] < 0),
    "Missing Product": (df_raw["product_code"].isna()),
    "Zero Sum Insured": (df_raw["sum_insured"] <= 0),
    "Future Issue": (df_raw["issue_date"] > pd.Timestamp.now()),
}
dq_df = pd.DataFrame({"rule": list(rules.keys()), "fails": [int(m.sum()) for m in rules.values()]}).sort_values("fails", ascending=False)
c1,c2 = st.columns([1.2,1])
with c1:
    st.subheader("Top rule fails")
    st.bar_chart(dq_df.set_index("rule"))
with c2:
    st.subheader("Invalid records preview")
    top_rule = dq_df.iloc[0]["rule"]
    mask = list(rules.values())[list(rules.keys()).index(top_rule)]
    st.dataframe(df_raw[mask].head(10))

st.subheader("Null/invalid heatmap")
def pct_null(s): return s.isna().mean()*100
heat = pd.DataFrame({
    "policy_id": [0,0],
    "issue_date": [pct_null(df_raw["issue_date"]), 0],
    "status": [pct_null(df_raw["status"]), 0],
    "product_code": [pct_null(df_raw["product_code"]), (df_raw['product_code'].fillna('UNKNOWN').isna()).mean()*100],
    "currency": [pct_null(df_raw["currency"]), 0],
    "premium": [pct_null(df_raw["premium"]), 0],
    "sum_insured": [pct_null(df_raw["sum_insured"]), 0],
}, index=["Raw","Cleansed"]).T
st.dataframe(heat.style.background_gradient(cmap="Reds").format("{:.1f}%"))

st.subheader("Premium distribution (raw vs cleansed)")
dist = pd.DataFrame({
    "premium_raw": df_raw["premium"].abs(),
    "premium_clean": cleanse(df_raw)["premium"]
})
st.line_chart(dist.rolling(50, min_periods=1).mean())

# ===================== Mapping & Transformation =====================
st.markdown("## Mapping & Transformation")

mapping_matrix = pd.DataFrame({
    "policy_id":[1,1,0,0,0],
    "issue_date":[0,1,1,0,0],
    "product_code":[0,1,1,0,0],
    "currency":[0,0,1,0,0],
    "premium":[0,0,1,1,0],
    "sum_insured":[0,0,1,1,0],
}, index=["src.policy_id","src.issue_date","src.product_code","src.currency","src.premium"])
st.dataframe(mapping_matrix.style.background_gradient(cmap="Greens"))

# ===================== Sample Policy Trace =====================
st.markdown("## Sample Policy Trace")
sample = df_raw.sample(1, random_state=7).iloc[0]
sample_after = df_clean[df_clean["policy_id"]==sample["policy_id"]].iloc[0]
c1,c2 = st.columns(2)
with c1:
    st.write("Before (raw)")
    st.json({k: (str(v) if hasattr(v,"isoformat") else v) for k,v in sample.items()})
with c2:
    st.write("After (cleansed)")
    st.json({k: (str(v) if hasattr(v,"isoformat") else v) for k,v in sample_after.items()})
st.caption("Demo cleansing fixes negative premiums, standardizes mode, and fills missing product codes.")

# ===================== Exceptions export =====================
st.markdown("## Exceptions export")
bad = df_raw[(df_raw["premium"]<0) | (df_raw["product_code"].isna())]
st.download_button("Download exceptions CSV", bad.to_csv(index=False), file_name="exceptions_demo.csv", mime="text/csv")
