
import streamlit as st
import pandas as pd
import numpy as np
from streamlit_echarts import st_echarts

st.set_page_config(page_title="Life ETL → Cashflow Demo", layout="wide")

@st.cache_data
def load_data():
    return pd.read_csv("data/raw_policies.csv", parse_dates=["issue_date"])

df = load_data()

st.sidebar.title("Controls")
cohort = st.sidebar.selectbox("Currency filter", ["All","EUR","USD","GBP"])
slice_mode = st.sidebar.radio("DAG Slice", ["none","forward","back","both"], horizontal=True)
if "expand_mapping" not in st.session_state:
    st.session_state.expand_mapping = False
if "focus_node" not in st.session_state:
    st.session_state.focus_node = None

st.title("Life ETL → Cashflow (POC)")
st.caption("Dummy data • Expandable DAG • Forward/backward slicing")

# KPI row
c1,c2,c3,c4 = st.columns(4)
with c1: st.metric("Records (raw)", len(df))
with c2: st.metric("Invalid premiums", int((df['premium']<0).sum()))
with c3: st.metric("Missing product_code", int(df['product_code'].isna().sum()))
with c4: st.metric("Currencies", df['currency'].nunique())

# Filter
if cohort != "All":
    df_view = df[df["currency"]==cohort]
else:
    df_view = df

with st.expander("Data sample", expanded=False):
    st.dataframe(df_view.head(20))

st.markdown("### Interactive ETL Flow (click **Mapping Bundle** to expand/collapse; click any node to focus)")

######################################################################
# DAG model & interactions (ECharts graph via streamlit-echarts)
######################################################################

def build_dag(expand_mapping: bool):
    # Core nodes
    nodes = [
        {"id":"ingest","name":"Raw Ingest","symbol":"circle","category":0},
        {"id":"standardize","name":"Standardize","symbol":"circle","category":1},
        {"id":"cleanse","name":"Cleanse","symbol":"circle","category":1},
        {"id":"decision1","name":"Rules Gate","symbol":"diamond","category":2},
        {"id":"rejects","name":"Rejects","symbol":"roundRect","category":3},
        {"id":"derive","name":"Cashflow Derive","symbol":"circle","category":4},
        {"id":"reconcile","name":"Reconcile","symbol":"circle","category":5},
        {"id":"output","name":"Cashflow-Ready Output","symbol":"rect","category":6},
    ]
    edges = [
        ("ingest","standardize"),
        ("standardize","cleanse"),
    ]

    if expand_mapping:
        nodes += [
            {"id":"map_bundle","name":"Mapping Bundle (expanded)","symbol":"roundRect","category":1},
            {"id":"map_fields","name":"Field Map","symbol":"circle","category":1},
            {"id":"map_lookup","name":"Lookup Join","symbol":"circle","category":1},
            {"id":"map_curr","name":"Currency Normalize","symbol":"circle","category":1},
        ]
        edges += [
            ("cleanse","map_fields"),
            ("map_fields","map_lookup"),
            ("map_lookup","map_curr"),
            ("map_curr","decision1"),
        ]
    else:
        nodes += [{"id":"map_bundle","name":"Mapping Bundle","symbol":"roundRect","category":1}]
        edges += [("cleanse","map_bundle"), ("map_bundle","decision1")]

    edges += [
        ("decision1","rejects"),
        ("decision1","derive"),
        ("derive","reconcile"),
        ("reconcile","output"),
    ]

    # To ECharts format
    e_nodes = []
    for n in nodes:
        e_nodes.append({
            "id": n["id"], "name": n["name"], "symbol": n["symbol"],
            "symbolSize": 70 if n["symbol"]=="diamond" else 55,
            "category": n["category"], "value": 1,
        })
    e_edges = [{"source": s, "target": t} for s,t in edges]
    return e_nodes, e_edges

def filter_slice(nodes, edges, focus_id, mode):
    if mode=="none" or not focus_id:
        return nodes, edges

    adj_fwd = {}
    adj_back = {}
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

def dag_chart(expand_mapping, focus_id, slice_mode):
    nodes, edges = build_dag(expand_mapping)
    nodes2, edges2 = filter_slice(nodes, edges, focus_id, slice_mode)
    categories = [
        {"name":"Ingest"}, {"name":"Transform"}, {"name":"Decision"},
        {"name":"Rejects"},{"name":"Derive"},{"name":"Reconcile"},{"name":"Output"}
    ]
    option = {
        "tooltip": {"show": True},
        "legend": [{"data":[c["name"] for c in categories]}],
        "series": [{
            "type": "graph",
            "layout": "force",
            "roam": True,
            "draggable": True,
            "symbolKeepAspect": True,
            "label": {"show": True},
            "categories": categories,
            "data": nodes2,
            "edges": edges2,
            "emphasis": {"focus": "adjacency"},
            "force": {"repulsion": 500, "edgeLength": 160, "gravity": 0.05},
        }]
    }
    events = {
        "click": "function(params) { return params.data && params.data.id ? params.data.id : null; }"
    }
    return option, events

colA, colB = st.columns([2,1])

with colA:
    option, events = dag_chart(st.session_state.expand_mapping, st.session_state.focus_node, slice_mode)
    clicked = st_echarts(options=option, events=events, height="520px", key=f"dag-{st.session_state.expand_mapping}-{slice_mode}")
    st.caption("Click nodes to focus. Click 'Mapping Bundle' to expand/collapse.")
with colB:
    st.subheader("DAG Controls")
    st.write("Focused node:", st.session_state.focus_node or "—")
    if st.button("Toggle Mapping Bundle"):
        st.session_state.expand_mapping = not st.session_state.expand_mapping
    if clicked:
        st.session_state.focus_node = clicked
        if clicked == "map_bundle":
            st.session_state.expand_mapping = not st.session_state.expand_mapping
    st.divider()
    st.write("Slice mode controls are in the sidebar.")

st.markdown("### Quick data checks (dummy)")
c1,c2,c3 = st.columns(3)
with c1:
    st.bar_chart(df_view["mode"].value_counts())
with c2:
    st.bar_chart(df_view["status"].value_counts())
with c3:
    st.line_chart(df_view.groupby(df_view["issue_date"].dt.to_period("M"))["premium"].sum().rename_axis("month").reset_index(name="premium").set_index("month"))

st.markdown("### Exceptions export (demo)")
bad = df_view[(df_view["premium"]<0) | (df_view["product_code"].isna())]
st.download_button("Download exceptions CSV", bad.to_csv(index=False), file_name="exceptions_demo.csv", mime="text/csv")
