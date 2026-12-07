# HazardLens v3
Monsoon preparedness research simulator. Run `python -m pip install -r requirements.txt` then `python -m streamlit run app.py`.
The app uses local trained models and three complete historical reference days, with actual batch inference on rainfall scenarios. Population estimates are inherited from the supplied risk dataset and summed for flagged areas; they are not predicted affected population. The flood threshold is the existing validation threshold; false alarms are frequent. Terrain susceptibility is fixed. State labels are inherited, not independently validated. The scenic SVG is an original illustration; online OpenStreetMap tiles and optional fonts require internet. No API key. Not an emergency warning system.

Version 4: explicit Run action, persistent scenario results, light theme, area inspector and interactive study-method walkthrough.

## Community prototype
Citizen accounts and reports persist in local SQLite. Set officer password in PowerShell before launch: `$env:HAZARDLENS_OFFICER_PASSWORD = "your-own-strong-password"`. Officer username is `officer`. Optional image screening uses CLIP via transformers; install requirements-cv.txt in a supported Python environment (Python 3.11 recommended); first inference downloads model weights. No authenticity verification or emergency dispatch. Use test photos only; SQLite is local and not suitable for public production deployment without further security/privacy work.

## Final integration
Officer command centre joins incident reports to historical study-area risk, groups active reports with DBSCAN (15 km, minimum 2), prioritizes assistance keywords, and exports a CSV incident brief. Text screening is rule-based NLP (English and selected Hindi keywords), not an LLM. Optional CLIP requires separate installation and model download. No external government integration. SQLite is local; use persistent storage for deployment. Do not expose a public officer demo with a weak password or real citizen photos.
