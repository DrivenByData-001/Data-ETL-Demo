
# Life ETL → Cashflow Streamlit Demo

One-click deploy on Streamlit Community Cloud.

## Files
- `app.py` – main app with pages and interactive DAG (expandable node + forward/back slice).
- `requirements.txt` – minimal dependencies.
- `data/raw_policies.csv` – dummy input data.

## Deploy
1. Create a new **public GitHub repo** and upload the contents of this folder.
2. Go to **streamlit.io/cloud** → *New app* → select your repo/branch → `app.py`.
3. Click *Deploy*. Share the URL with colleagues.

## Local run
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Notes
- Click the **Mapping Bundle** node in the DAG to expand/collapse.
- Use the **Slice** control to show forward/back/both neighborhoods from a focused node.
- All charts use dummy data.
