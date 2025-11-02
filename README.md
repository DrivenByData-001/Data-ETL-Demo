
# Life ETL → Cashflow Streamlit Demo (v3, YAML-driven DAG)

Everything from v2 is kept. New: DAG is defined in `dag.yaml`.
- Toggle expansion by clicking any expandable bundle (e.g., Mapping Bundle).
- Forward/back/both slicing still works.

## Deploy
1. Push this folder to a public GitHub repo.
2. Deploy on Streamlit Community Cloud with `app.py`.

## Edit the DAG
- Adjust nodes/edges in `dag.yaml` (ids must match in edges).
- To make a bundle expandable, set `expandable: true` and add `children:`.
