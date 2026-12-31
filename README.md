# HazardLens AI

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://hazardlens-ai.streamlit.app/)

AI- and GIS-based flood and landslide risk assessment for Assam and Meghalaya, Northeast India.

HazardLens combines historical environmental data, machine learning, geospatial visualization and community incident reporting to support disaster preparedness and regional prioritization.

## Model Behaviour and Performance

### Dataset and methodology

The research dataset contains 522,522 historical cell-date records across 693 geographical grid cells from 2021–2023. The application uses processed historical reference data, terrain attributes, rainfall features, population exposure and derived risk scores.

| Component | Method | Purpose |
|---|---|---|
| Flood prediction | XGBoost | Next-day flood screening using environmental and rainfall features |
| Landslide susceptibility | Random Forest | Spatial susceptibility assessment using terrain and environmental features |
| Incident text analysis | Rule-based NLP | Identification of hazard, access and assistance indicators in citizen reports |
| Image screening | Pretrained CLIP ViT-B/32 | Optional zero-shot screening of flood, landslide and ordinary-scene images |
| Incident clustering | DBSCAN | Identification of geographical clusters of active reports |

The flood model uses chronological training, validation and test periods. Its decision threshold is selected on validation data to target at least 75% recall. The landslide model provides a static susceptibility layer across the study area.

### Flood model evaluation

Results from the application's stored 2023 holdout evaluation (`data/metrics.json`):

| Metric | Result |
|---|---:|
| ROC-AUC | 0.968398 |
| Average precision (PR-AUC) | 0.006803 |
| Recall | 89.29% |
| Precision | 0.1837% |
| Decision threshold | 0.00397758 |

**Confusion matrix**

| Actual / Predicted | Negative | Positive |
|---|---:|---:|
| Negative | 120,138 | 13,583 |
| Positive | 3 | 25 |

The model detected 25 of 28 positive test cases. The selected threshold prioritizes sensitivity to rare flood events, resulting in high recall at the expense of precision.

### Prediction workflow

Historical environmental inputs → preprocessing and feature engineering → trained model inference → hazard scores and population exposure → GIS-based prioritization.

The rainfall simulator performs batch inference on modified rainfall inputs and displays the resulting changes in flood screening and geographical priority. Landslide susceptibility remains a static terrain-based layer. Citizen reports are analyzed using text indicators, optional image screening and spatial clustering to support officer review.

## User Interface

The application is built with Streamlit and interactive Plotly visualizations.

| Feature | Functionality |
|---|---|
| Risk overview | Geographical visualization of flood risk, landslide susceptibility and population exposure |
| Rainfall simulator | Interactive historical reference selection, rainfall adjustment and scenario comparison |
| Area inspection | Grid-level environmental attributes and risk information |
| Citizen portal | Account registration, incident reporting, location and photo submission |
| Officer dashboard | Incident review, text screening, optional image screening, hotspot identification and status management |
| Research walkthrough | Model methodology and performance visualization |
| Export | Downloadable scenario results and incident briefs |

## Project Deployment

- **GitHub repository:** [Siddhii22/HazardLens](https://github.com/Siddhii22/HazardLens)
- **Live application:** [HazardLens AI](https://hazardlens-ai.streamlit.app/)
- **Deployment platform:** Streamlit Community Cloud
- **Technology stack:** Python, Streamlit, Plotly, pandas, scikit-learn, XGBoost, SQLite and Transformers (optional image screening).

### Local setup

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

For local officer access, configure a password before launching the application (PowerShell):

```powershell
$env:HAZARDLENS_OFFICER_PASSWORD = "your-own-strong-password"
python -m streamlit run app.py
```

The officer username is `officer`. On Streamlit Community Cloud, configure `HAZARDLENS_OFFICER_PASSWORD` in Streamlit Secrets. Do not commit credentials.

For optional image screening, install `requirements-cv.txt` if the dependencies are not already installed. Python 3.11 is recommended for the optional CV environment. The first inference downloads the pretrained CLIP weights. No external LLM API key is required.

Citizen accounts and reports use local SQLite storage. The officer command centre combines historical risk information with active reports using DBSCAN (15 km radius, minimum two reports), assistance indicators in English and selected Hindi keywords, and CSV incident briefs. Use test photos for demonstrations. Online map tiles require internet access.

The application is a research and preparedness prototype: population exposure is an estimate of residents in flagged areas, not predicted casualties, and scenario outputs are not operational emergency warnings.

### Repository structure

| File / directory | Purpose |
|---|---|
| `app.py` | Main application and user interface |
| `train.py` | Model training and evaluation |
| `engine.py` | Model inference and scenario calculations |
| `community.py` | Citizen and officer workflows, image screening |
| `incident.py` | Text analysis and incident clustering |
| `data/` | Processed datasets and evaluation metrics |
| `models/` | Serialized trained models |
| `requirements.txt` | Application dependencies |
| `requirements-cv.txt` | Optional image-screening dependencies |
| `.streamlit/` | Streamlit configuration |
| `assets/` | Application visual assets |
| `README.md` | Project setup and documentation |
