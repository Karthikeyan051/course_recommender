<div align="center">

<img src="docs/assets/hero-motion-poster.svg" alt="CourseIQ — Hybrid Course Recommender v2 Motion Poster" width="100%" />

<br />

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1.3-0d1117?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-1.7.2-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![React](https://img.shields.io/badge/React-19.2-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-7.2-646CFF?style=for-the-badge&logo=vite&logoColor=white)](https://vite.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981?style=for-the-badge)](LICENSE)

[![Courses](https://img.shields.io/badge/Courses-623-f59e0b?style=flat-square)](#dataset-explorer)
[![SD-P@10](https://img.shields.io/badge/SD--P%4010-96.25%25-10b981?style=flat-square)](#model-performance--visual-data)
[![5-Fold CV](https://img.shields.io/badge/5--Fold%20CV-95.08%25%20%C2%B1%202.44%25-38bdf8?style=flat-square)](#5-fold-cross-validation)
[![Train Time](https://img.shields.io/badge/Train%20Time-5.31s-a78bfa?style=flat-square)](#training-pipeline)

**A hybrid ML course recommendation engine and interactive web app that pairs TF-IDF + Cosine KNN content similarity with Bayesian popularity and rating signals.**

[Quick Start](#-quick-start) · [Visual Data](#-model-performance--visual-data) · [Architecture](#-architecture--pipeline) · [API Reference](#-api--routes) · [Retraining](#-retraining-the-model)

</div>

---

## Overview

**CourseIQ** helps learners discover relevant Coursera courses from a catalog of **623 courses** across **13 categories** and **17 sub-domains**. It serves fast, filterable recommendations through a Flask web application enhanced with interactive React + Vite UI islands (animated rotating headline, pixel/wave backgrounds, and a bento-style model evaluation dashboard).

### What Makes v2 Better

Compared to the v1 baseline (`SD-P@10: 54.25%`), the v2 pipeline in [`train_course_recommender_v2.py`](train_course_recommender_v2.py) jumps to **`SD-P@10: 96.25%`** (`+42.0` percentage points) by introducing:

- **Signal-focused text features** — drops noisy course descriptions and builds weighted `content_text` (`title × 4`, `tags × 3`)
- **Sublinear TF-IDF with 1–3 n-grams** — `max_features=8000`, `min_df=1`, `sublinear_tf=True`
- **Multi-label taxonomy mapping** — courses map to all matching categories and sub-domains instead of only the first hit
- **Bayesian popularity smoothing** — balances enrollment volume against review count (`global_mean_rating = 4.6409`, `min_reviews_threshold = 1400`)
- **Dual evaluation + finer grid search** — evaluates 38 hybrid weight combinations across both multi-label sub-domain precision and title similarity
- **Cold-start discovery** — curated trending courses shown on the home page before any search query

---

## Architecture & Pipeline

<p align="center">
  <img src="docs/assets/architecture.svg" alt="CourseIQ Architecture and Training Pipeline" width="100%" />
</p>

### Hybrid Scoring Formula

Every candidate course receives a normalized score combining content relevance, popularity, and rating:

$$\text{HybridScore}(q, c) = 0.80 \cdot \text{ContentSim}(q, c) + 0.10 \cdot \text{Popularity}(c) + 0.10 \cdot \text{Rating}_{\text{norm}}(c)$$

- **`ContentSim`**: cosine similarity over the TF-IDF vector space (`623 × 8000`), optionally boosted by sub-domain (`1.35×`) and difficulty level (`1.20×`) in `HybridRecommender.recommend()`
- **`Popularity`**: precomputed Bayesian-smoothed log-enrollment & rating score scaled to `[0, 1]`
- **`Rating_norm`**: course rating linearly normalized from `[1, 5]` to `[0, 1]`
- **Diversity cap**: when using the default unfiltered recommender, results cap at 2 courses per primary sub-domain for balanced discovery

---

## Model Performance & Visual Data

All numbers below are sourced directly from [`model_output/training_report.json`](model_output/training_report.json).

<p align="center">
  <img src="docs/assets/model-metrics.svg" alt="CourseIQ Model Metrics, 5-Fold CV, and Hybrid Weights" width="100%" />
</p>

### Headline Metrics

| Metric | v1 Baseline | v2 Best Config | 5-Fold CV Mean |
| :--- | :---: | :---: | :---: |
| **SD-P@10** (multi-label sub-domain) | `54.25%` | **`96.25%`** | `95.08% ± 2.44%` |
| **Title-P@10** (title sim ≥ 0.15) | — | **`22.25%`** | `26.08% ± 3.86%` |
| **Diversity** | — | **`82.50%`** | `84.88%` |
| **Catalog Coverage** | — | **`64.85%`** | `46.61%` |
| **Composite Score** | — | **`62.69%`** | — |

> **Composite score weights:** `0.35 × SD-P@10 + 0.35 × Title-P@10 + 0.20 × Coverage + 0.10 × Diversity`

### 5-Fold Cross-Validation Breakdown

| Fold | SD-P@10 | Title-P@10 | Diversity | Coverage |
| :---: | :---: | :---: | :---: | :---: |
| **Fold 1** | `96.40%` | `25.40%` | `82.80%` | `46.55%` |
| **Fold 2** | `97.60%` | `22.20%` | `82.00%` | `44.78%` |
| **Fold 3** | `94.00%` | `22.00%` | `87.60%` | `45.43%` |
| **Fold 4** | `90.80%` | `28.80%` | `84.60%` | `48.15%` |
| **Fold 5** | `96.60%` | `32.00%` | `87.40%` | `48.15%` |
| **Mean ± Std** | **`95.08% ± 2.44%`** | **`26.08% ± 3.86%`** | **`84.88%`** | **`46.61%`** |

### Training Pipeline Timing

| Step | Stage | Duration |
| :--- | :--- | :---: |
| Step 1 | Load & clean dataset (623 rows, descriptions dropped) | `0.017s` |
| Step 2 | Multi-label category & sub-domain mapping | `0.040s` |
| Step 3 | Weighted `content_text` assembly (`title × 4`, `tags × 3`) | `0.005s` |
| Step 4 | TF-IDF tuning (4 configs tested, best vocab = 8,000) | `0.536s` |
| Step 5 | Bayesian popularity scoring | `0.028s` |
| Step 7 | Hybrid weight grid search (38 combinations) | `4.249s` |
| Step 8 | 5-Fold cross-validation | `0.387s` |
| Step 9 | Final model assembly & export | `0.001s` |
| **Total** | **End-to-end training** | **`5.310s`** |

---

## Dataset Explorer

<p align="center">
  <img src="docs/assets/dataset-distribution.svg" alt="CourseIQ Dataset Distribution Charts" width="100%" />
</p>

Source file: [`coursera_course_dataset_v3.csv`](coursera_course_dataset_v3.csv) (**623 courses**, average rating **`4.64 / 5.0`**).

| Dimension | Breakdown |
| :--- | :--- |
| **Difficulty** | Beginner: **413** (66.3%) · Intermediate: **153** (24.6%) · Mixed: **39** (6.3%) · Advanced: **18** (2.9%) |
| **Course Format** | Course: **299** (48.0%) · Specialization: **223** (35.8%) · Professional Certificate: **81** (13.0%) · Guided Project: **19** (3.0%) · Project: **1** (0.2%) |
| **Duration** | 3–6 Months: **277** (44.5%) · 1–3 Months: **189** (30.3%) · 1–4 Weeks: **137** (22.0%) · Less Than 2 Hours: **20** (3.2%) |
| **Top Providers** | IBM (**69**) · Google Cloud (**67**) · Google (**65**) · DeepLearning.AI (**24**) · UPenn (**22**) · Johns Hopkins (**21**) · Coursera Project Network (**19**) · Duke (**18**) |

---

## Project Structure

```text
course_recommender/
├── app.py                          # Flask server, API endpoints & hybrid recommender loader
├── train_course_recommender_v2.py  # End-to-end v2 training, tuning & 5-fold CV script
├── coursera_course_dataset_v3.csv  # Course catalog dataset (623 rows)
├── requirements.txt                # Pinned Python dependencies (matches pickled bundle)
├── model_report_dashboard.html     # Standalone static HTML model report export
├── .env.example                    # Optional runtime environment variable template
├── .gitignore                      # Ignores venv, node_modules, caches, secrets
├── LICENSE                         # MIT License
├── model_output/
│   ├── recommender_bundle.pkl      # Pre-trained TF-IDF + KNN + DataFrame bundle (~8.2 MB)
│   └── training_report.json        # Full training metrics, grid search & CV results
├── templates/
│   ├── index.html                  # Home / Discover page (trending + animated hero)
│   ├── search.html                 # Interactive recommendation explorer & filters
│   ├── report.html                 # Model Report page (mounts React MagicBento)
│   └── data.html                   # Full course dataset table viewer
├── static/
│   ├── style.css                   # Shared navy + amber academic-tech theme
│   ├── app.js                      # Client-side search & UI logic
│   ├── LineWaves.js                # Animated hero wave canvas
│   └── dist/                       # Pre-built React/Vite assets (served directly by Flask)
├── frontend/
│   ├── package.json                # React 19, Vite 7, Motion, GSAP
│   ├── vite.config.js              # Builds islands directly into ../static/dist/
│   └── src/                        # RotatingText, Subtitle, PixelBackground, ModelReport
└── docs/assets/
    ├── hero-motion-poster.svg      # Animated README hero motion poster
    ├── architecture.svg            # Animated pipeline & architecture diagram
    ├── model-metrics.svg           # Animated metrics, CV & weight charts
    └── dataset-distribution.svg    # Animated catalog taxonomy charts
```

---

## Quick Start

Both the pre-trained model (`model_output/recommender_bundle.pkl`) and built frontend assets (`static/dist/`) are included so the app runs immediately after installing Python dependencies.

### 1. Clone & Set Up Python Environment

```bash
git clone https://github.com/Karthikeyan051/course_recommender.git
cd course_recommender

python -m venv venv
# Windows (PowerShell)
.\venv\Scripts\Activate.ps1
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Run the Flask App

```bash
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

### Optional Environment Variables

Copy `.env.example` or set variables directly in your shell:

| Variable | Default | Purpose |
| :--- | :---: | :--- |
| `FLASK_DEBUG` | `0` | Set to `1` for auto-reload and to enable `/debug/columns` |
| `PORT` | `5000` | HTTP port for the Flask server |

### Retraining the Model

If you update the dataset, tune weights, or run on a different Python/scikit-learn version where unpickling fails:

```bash
python train_course_recommender_v2.py
```

This regenerates both `model_output/recommender_bundle.pkl` and `model_output/training_report.json` in ~5 seconds.

### Rebuilding the Frontend (Optional)

Only needed if you edit React components inside `frontend/src/`:

```bash
cd frontend
npm install
npm run build   # outputs directly to ../static/dist/
```

For development and linting:

```bash
npm run dev     # Vite dev server
npm run lint    # ESLint check
```

---

## API & Routes

### Web Pages

| Route | Description |
| :--- | :--- |
| `GET /` | Discover homepage with animated hero and curated trending courses |
| `GET /search?query=...&level=All&sub_domain=All&top_n=10` | Interactive search results page with level, sub-domain, and count filters |
| `GET /report` | Interactive Model Report dashboard (React `MagicBento` island) |
| `GET /data` | Browseable table of all 623 courses in the loaded bundle |
| `GET /debug/columns` | Inspect dataset columns & unique values *(only active when `FLASK_DEBUG=1`)* |

### JSON API

#### `POST /recommend`

Returns ranked course recommendations for a search query.

**Request Body:**

```json
{
  "query": "machine learning python",
  "level": "Beginner",
  "sub_domain": "All",
  "top_n": 5
}
```

> `top_n` is validated and clamped to `1–100` (default `10`). `level` and `sub_domain` are optional.

**Example with `curl`:**

```bash
curl -X POST http://127.0.0.1:5000/recommend \
  -H "Content-Type: application/json" \
  -d '{"query": "machine learning python", "level": "Beginner", "top_n": 5}'
```

**Response:**

```json
{
  "count": 5,
  "results": [
    {
      "title": "Machine Learning Specialization",
      "platform": "DeepLearning.AI",
      "level": "Beginner",
      "category": "Data Science",
      "sub_domain": "Machine Learning",
      "rating": 4.9,
      "duration": "3 - 6 Months",
      "course_link": "https://www.coursera.org/...",
      "hybrid_score": 0.9124
    }
  ]
}
```

---

## Tech Stack

- **Machine Learning & Data**: Python, `pandas`, `numpy`, `scikit-learn` (`TfidfVectorizer`, `NearestNeighbors`, `MinMaxScaler`, `KFold`)
- **Backend**: Flask 3.1 (Jinja2 templates + JSON API + custom `pickle.Unpickler` for `HybridRecommender`)
- **Frontend**: Vanilla CSS/JS + React 19 & Vite 7 island architecture (`motion`, `gsap`), Chart.js on the report page
- **Visual Docs**: Pure CSS/SMIL animated SVGs (zero external CDN or JS dependencies — renders natively on GitHub)

---

## Notes & Limitations

- **Pickle compatibility**: `model_output/recommender_bundle.pkl` was trained with Python 3.10 and the pinned versions in [`requirements.txt`](requirements.txt) (`scikit-learn==1.7.2`, `pandas==2.3.3`, `numpy==2.2.6`). On newer Python/library versions, simply re-run `python train_course_recommender_v2.py` to rebuild the bundle cleanly.
- **Standalone HTML report**: [`model_report_dashboard.html`](model_report_dashboard.html) is a self-contained static export kept alongside the live `/report` page for offline sharing.
- **Dataset attribution**: Course metadata is sourced from the Coursera dataset (`coursera_course_dataset_v3.csv`). Course links point to their original Coursera listings.

---

## License

Released under the [MIT License](LICENSE) © 2026 Karthikeyan051.
