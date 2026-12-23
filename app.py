import os
import pickle
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import MinMaxScaler
from flask import Flask, request, jsonify, render_template

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_BUNDLE_PATH = os.path.join(BASE_DIR, "model_output", "recommender_bundle.pkl")

app = Flask(__name__)


def _parse_top_n(value, default=10, min_val=1, max_val=100):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    return max(min_val, min(max_val, n))

recommender = None
LEVELS = ["Beginner", "Intermediate", "Advanced"]
SUB_DOMAINS = []

# ── Trending courses (cold-start solution) ─────────────────────────────────────
TRENDING = [
    {"title": "Google Cybersecurity", "platform": "Google",
     "level": "Beginner", "category": "Cybersecurity",
     "rating": 4.8, "duration": "3 - 6 Months",
     "course_link": "https://www.coursera.org/professional-certificates/google-cybersecurity"},

    {"title": "Google Data Analytics", "platform": "Google",
     "level": "Beginner", "category": "Data Analytics",
     "rating": 4.8, "duration": "3 - 6 Months",
     "course_link": "https://www.coursera.org/professional-certificates/google-data-analytics"},

    {"title": "IBM Data Science", "platform": "IBM",
     "level": "Beginner", "category": "Data Science",
     "rating": 4.6, "duration": "3 - 6 Months",
     "course_link": "https://www.coursera.org/professional-certificates/ibm-data-science"},

    {"title": "Google Project Management", "platform": "Google",
     "level": "Beginner", "category": "Business & Management",
     "rating": 4.8, "duration": "3 - 6 Months",
     "course_link": "https://www.coursera.org/professional-certificates/google-project-management"},

    {"title": "Machine Learning Specialization", "platform": "DeepLearning.AI",
     "level": "Beginner", "category": "Data Science",
     "rating": 4.9, "duration": "3 - 6 Months",
     "course_link": "https://www.coursera.org/specializations/machine-learning-introduction"},

    {"title": "Google Digital Marketing & E-commerce", "platform": "Google",
     "level": "Beginner", "category": "Marketing",
     "rating": 4.8, "duration": "3 - 6 Months",
     "course_link": "https://www.coursera.org/professional-certificates/google-digital-marketing-ecommerce"},
]

# ── Load recommender bundle ────────────────────────────────────────────────────
class HybridRecommender:
    def __init__(self, df, tfidf, tfidf_matrix, cosine_sim, knn,
                 content_weight, pop_weight, rating_weight):
        self.df           = df.reset_index(drop=True)
        self.tfidf        = tfidf
        self.tfidf_matrix = tfidf_matrix
        self.cosine_sim   = cosine_sim
        self.knn          = knn
        self.content_w    = content_weight
        self.pop_w        = pop_weight
        self.rating_w     = rating_weight
        self._scaler      = MinMaxScaler()

    def _content_scores(self, query):
        vec  = self.tfidf.transform([query.lower()])
        sims = cosine_similarity(vec, self.tfidf_matrix).flatten()
        return pd.Series(sims, index=self.df.index)

    def _boost(self, scores, sub_domain=None, level=None):
        b = scores.copy()
        if sub_domain:
            mask = self.df["all_subdomains"].apply(
                lambda sds: sub_domain.lower() in [s.lower() for s in sds])
            b[mask] *= 1.35
        if level and level.lower() != "any":
            mask = self.df["level"].str.lower() == level.lower()
            b[mask] *= 1.20
        return b

    def recommend(self, query, level=None, sub_domain=None, top_n=10):
        c_raw  = self._content_scores(query)
        c_raw  = self._boost(c_raw, sub_domain, level)
        c_norm = pd.Series(
            self._scaler.fit_transform(c_raw.values.reshape(-1, 1)).flatten(),
            index=self.df.index)

        p_norm = self.df["pop_score"]
        r_norm = ((self.df["rating_clean"].fillna(0) - 1) / 4).clip(0, 1)

        hybrid = self.content_w * c_norm + self.pop_w * p_norm + self.rating_w * r_norm

        candidates = hybrid.nlargest(top_n * 4).index.tolist()
        seen, final = {}, []
        for idx in candidates:
            sd = self.df.loc[idx, "sub_domain"]
            if seen.get(sd, 0) < 2:
                final.append(idx)
                seen[sd] = seen.get(sd, 0) + 1
            if len(final) == top_n:
                break

        result = self.df.loc[final, [
            "title", "platform", "level", "category", "sub_domain",
            "rating_clean", "enrolled_count", "duration", "course_link"
        ]].copy().rename(columns={"rating_clean": "rating"})
        result["hybrid_score"] = hybrid[final].round(4)
        result = result.sort_values("hybrid_score", ascending=False)
        result.index = range(1, len(result) + 1)
        return result

class CustomUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if name == 'HybridRecommender':
            return HybridRecommender
        return super().find_class(module, name)

try:
    with open(MODEL_BUNDLE_PATH, "rb") as f:
        bundle = CustomUnpickler(f).load()
    recommender = bundle.get("recommender")
    if "df" in bundle and bundle["df"] is not None:
        df = bundle["df"]
    elif recommender is not None:
        df = getattr(recommender, "df", None)
    else:
        df = None

    if "tfidf" in bundle and bundle["tfidf"] is not None:
        tfidf = bundle["tfidf"]
    elif recommender is not None:
        tfidf = getattr(recommender, "tfidf", None)
    else:
        tfidf = None

    if "tfidf_matrix" in bundle and bundle["tfidf_matrix"] is not None:
        tfidf_matrix = bundle["tfidf_matrix"]
    elif recommender is not None:
        tfidf_matrix = getattr(recommender, "tfidf_matrix", None)
    else:
        tfidf_matrix = None

    if "knn" in bundle and bundle["knn"] is not None:
        knn = bundle["knn"]
    elif recommender is not None:
        knn = getattr(recommender, "knn", None)
    else:
        knn = None

    if df is None:
        raise ValueError("Model bundle missing course dataframe")
    print(f"[OK] Model loaded — {len(df)} courses")
    if recommender is not None:
        print("[OK] Saved recommender instance loaded")
    if df is not None:
        LEVELS = sorted(df["level"].dropna().astype(str).unique().tolist())
        SUB_DOMAINS = sorted(df["sub_domain"].dropna().astype(str).unique().tolist())
    # Print actual column values so you can see what's in your data at startup
    for col in ["sub_domain", "category", "level"]:
        if df is not None and col in df.columns:
            vals = df[col].dropna().unique().tolist()[:25]
            print(f"[INFO] {col}: {vals}")
except Exception as e:
    print(f"[WARN] Could not load model: {e}")
    df = None


# ── Recommender logic ──────────────────────────────────────────────────────────
def recommend(query, level=None, sub_domain=None, top_n=10,
              w_content=0.80, w_pop=0.10, w_rating=0.10):
    if df is None:
        return []

    use_saved_recommender = (
        recommender is not None and
        (not level or level == "All") and
        (not sub_domain or sub_domain == "All")
    )
    if use_saved_recommender:
        try:
            recs = recommender.recommend(query, level=level, sub_domain=sub_domain, top_n=top_n)
            return recs.to_dict(orient="records")
        except Exception as e:
            print(f"[WARN] saved recommender failed: {e}")

    # FIX 1: Fetch ALL rows first, filter AFTER.
    # Old code fetched only 100 neighbors — then level+sub_domain filters
    # could wipe the entire candidate pool leaving 0 results.
    q_vec = tfidf.transform([query])
    dists, idxs = knn.kneighbors(q_vec, n_neighbors=len(df))
    cos_scores = 1 - dists[0]

    candidates = df.iloc[idxs[0]].copy()
    candidates["content_score"] = cos_scores

    # FIX 2: Level — case-insensitive, strip whitespace
    if level and level.strip() and level != "All":
        lvl = level.strip().lower()
        candidates = candidates[
            candidates["level"].fillna("").str.strip().str.lower() == lvl
        ]

    # FIX 3: Sub-domain — partial contains match across BOTH sub_domain and
    # category columns. "Cybersecurity" in the URL now correctly matches courses
    # whose category="Cybersecurity" even if sub_domain="Network Security" etc.
    if sub_domain and sub_domain.strip() and sub_domain != "All":
        sd = sub_domain.strip().lower()
        mask = pd.Series(False, index=candidates.index)
        if "sub_domain" in candidates.columns:
            mask |= candidates["sub_domain"].fillna("").str.lower().str.contains(sd, regex=False)
        if "category" in candidates.columns:
            mask |= candidates["category"].fillna("").str.lower().str.contains(sd, regex=False)
        candidates = candidates[mask]

    if candidates.empty:
        return []

    # Safe fallback if pop_score / norm_rating missing in older pkl
    pop_col = candidates["pop_score"] if "pop_score" in candidates.columns else pd.Series(0.0, index=candidates.index)
    if "norm_rating" in candidates.columns:
        rating_col = candidates["norm_rating"]
    else:
        rating_col = ((candidates.get("rating", 0.0).fillna(0.0) - 1.0) / 4.0).clip(0, 1)

    candidates["hybrid_score"] = (
        w_content * candidates["content_score"] +
        w_pop     * pop_col +
        w_rating  * rating_col
    )

    top = candidates.nlargest(top_n, "hybrid_score")
    cols = ["title", "platform", "level", "category", "sub_domain",
            "rating", "duration", "course_link", "hybrid_score"]
    available = [c for c in cols if c in top.columns]
    return top[available].to_dict(orient="records")


# ── Debug endpoint — available only when FLASK_DEBUG=1 ────────────────────────
@app.route("/debug/columns")
def debug_columns():
    if not app.debug:
        return jsonify({"error": "Not found"}), 404
    if df is None:
        return jsonify({"error": "model not loaded"})
    info = {
        "total_courses": len(df),
        "columns": df.columns.tolist(),
    }
    for col in ["level", "category", "sub_domain"]:
        if col in df.columns:
            info[f"{col}_values"] = sorted(df[col].dropna().unique().tolist())
    return jsonify(info)


# ── API endpoint ───────────────────────────────────────────────────────────────
@app.route("/recommend", methods=["POST"])
def api_recommend():
    body       = request.get_json(silent=True) or {}
    query      = str(body.get("query", ""))
    level      = body.get("level")
    sub_domain = body.get("sub_domain")
    top_n      = _parse_top_n(body.get("top_n", 10))

    if not query.strip():
        return jsonify({"error": "query is required"}), 400

    results = recommend(query, level, sub_domain, top_n)
    return jsonify({"results": results, "count": len(results)})


# ── Page routes ────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html", trending=TRENDING, levels=LEVELS,
                           active_page="home")

@app.route("/search")
def search():
    query      = request.args.get("query", "")
    level      = request.args.get("level", "All")
    sub_domain = request.args.get("sub_domain", "All")
    top_n      = _parse_top_n(request.args.get("top_n", 10))
    return render_template("search.html",
                           query=query, level=level,
                           sub_domain=sub_domain, top_n=top_n,
                           levels=LEVELS, sub_domains=SUB_DOMAINS,
                           active_page="search")

@app.route("/data")
def data():
    if df is None:
        return render_template("data.html", columns=[], rows=[], count=0,
                               active_page="data", error="Dataset not loaded")
    rows = df.fillna("").to_dict(orient="records")
    columns = df.columns.tolist()
    return render_template("data.html", columns=columns, rows=rows,
                           count=len(rows), active_page="data")


@app.route("/report")
def report():
    return render_template("report.html", active_page="report")


if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_DEBUG", "0").lower() in ("1", "true", "yes")
    port = int(os.getenv("PORT", "5000"))
    app.run(debug=debug_mode, port=port)
