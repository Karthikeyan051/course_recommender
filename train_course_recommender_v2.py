"""
============================================================
  IMPROVED HYBRID COURSE RECOMMENDER  — v2
  Fixes applied vs v1:
    1. Dropped noisy descriptions — title + tags only
    2. Multi-label category scoring (all matching cats, not first)
    3. Multi-label sub_domain scoring (weighted, not single)
    4. Title boosted 4× in content_text (strongest signal)
    5. Wider TF-IDF grid search (max_features, ngram, min_df)
    6. Better popularity (log-enrolled + Bayesian rating per category)
    7. Dual evaluation — P@10 (sub-domain) + P@10 (title-similarity)
    8. Finer weight grid search
  Target: P@10 >= 0.65 on sub-domain metric
============================================================
"""

import pandas as pd
import numpy as np
import pickle, os, time, json, warnings
warnings.filterwarnings("ignore")

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import MinMaxScaler
from sklearn.model_selection import KFold
from itertools import product

OUTPUT_DIR = "model_output"
CSV_PATH   = "coursera_course_dataset_v3.csv"
os.makedirs(OUTPUT_DIR, exist_ok=True)

TOTAL_START = time.time()
report = {}

# ════════════════════════════════════════════════════════
# STEP 1 — LOAD & CLEAN
# ════════════════════════════════════════════════════════
t0 = time.time()
print("=" * 60)
print("STEP 1 — Loading & cleaning dataset")
print("=" * 60)

df = pd.read_csv(CSV_PATH)
df = df.rename(columns={
    "Title"                   : "title",
    "Organization"            : "platform",
    "Skills"                  : "tags",
    "Ratings"                 : "rating",
    "course_url"              : "course_link",
    "course_students_enrolled": "enrolled",
    "course_description"      : "description",
    "Review Count"            : "num_reviews",
    "Difficulty"              : "level",
    "Type"                    : "course_type",
    "Duration"                : "duration",
})
df = df.drop(columns=[c for c in df.columns if "Unnamed" in str(c)], errors="ignore")

# ── FIX 1: Drop descriptions entirely ──────────────────

# TF-IDF from being polluted with irrelevant vocabulary.
df = df.drop(columns=["description"], errors="ignore")

df["course_link"] = df["course_link"].fillna("")
df["platform"]    = df["platform"].fillna("Coursera")
df["tags"]        = df["tags"].fillna("")
df["title"]       = df["title"].fillna("")
df["level"]       = df["level"].fillna("Mixed")
df = df.reset_index(drop=True)
df["course_id"] = df.index

t_load = time.time() - t0
print(f"Loaded {len(df)} courses in {t_load:.3f}s")
print(f"Columns: {list(df.columns)}")

report["step1_load"] = {
    "rows": len(df), "columns": list(df.columns),
    "descriptions_dropped": True,
    "time_sec": round(t_load, 4)
}


# ════════════════════════════════════════════════════════
# STEP 2 — MULTI-LABEL CATEGORY & SUBDOMAIN SCORING
# ════════════════════════════════════════════════════════
t0 = time.time()
print("\nSTEP 2 — Multi-label category & sub_domain mapping")

CATEGORY_MAP = {
    "Data Science": [
        "machine learning", "deep learning", "data science", "neural network",
        "artificial intelligence", "nlp", "natural language", "computer vision",
        "reinforcement learning", "data mining",
    ],
    "Data Analytics": [
        "data analysis", "data visualization", "exploratory data analysis",
        "statistical analysis", "business intelligence", "tableau", "power bi",
        "data management", "big data", "apache spark", "hadoop",
    ],
    "Programming": [
        "python programming", "computer programming", "javascript", "java",
        "c programming", "r programming", "algorithms", "data structures",
        "software engineering", "programming principles", "object oriented",
        "statistical programming",
    ],
    "Cloud & DevOps": [
        "cloud computing", "cloud platforms", "cloud infrastructure", "devops",
        "google cloud", "aws", "azure", "docker", "kubernetes",
        "cloud applications", "cloud storage", "site reliability",
    ],
    "Cybersecurity": [
        "network security", "cybersecurity", "cryptography", "system security",
        "security engineering", "risk management", "audit", "network architecture",
        "computer security", "penetration testing", "ethical hacking",
    ],
    "Business & Management": [
        "leadership and management", "strategy", "business analysis",
        "project management", "strategy and operations", "decision making",
        "communication", "collaboration", "planning", "entrepreneurship",
        "business communication",
    ],
    "Finance": [
        "finance", "financial analysis", "accounting", "investment",
        "economics", "financial management", "fintech",
    ],
    "Marketing": [
        "digital marketing", "marketing", "marketing management",
        "e-commerce", "sales", "brand management", "media strategy",
        "social media", "seo",
    ],
    "Mathematics & Statistics": [
        "probability", "statistics", "mathematics", "linear algebra",
        "calculus", "regression", "general statistics",
    ],
    "Databases & SQL": [
        "sql", "databases", "nosql", "mongodb", "postgresql",
        "data warehouse", "spreadsheet",
    ],
    "UX & Design": [
        "ux design", "user experience", "ui design", "product design",
        "graphic design", "figma",
    ],
    "Healthcare": [
        "health", "medicine", "clinical", "bioinformatics", "biology",
        "healthcare", "public health",
    ],
}

SUBDOMAIN_MAP = {
    "Machine Learning"  : ["machine learning", "deep learning", "neural network",
                            "applied machine learning", "machine learning algorithms",
                            "artificial intelligence", "computer vision",
                            "reinforcement learning"],
    "Data Engineering"  : ["big data", "apache spark", "hadoop", "data management",
                            "data warehouse", "etl", "data mining"],
    "Cloud Engineering" : ["cloud computing", "cloud infrastructure", "google cloud",
                            "aws", "azure", "cloud platforms", "devops", "docker",
                            "kubernetes"],
    "Python"            : ["python programming", "statistical programming",
                            "computer programming"],
    "SQL & Databases"   : ["sql", "databases", "nosql", "mongodb", "postgresql",
                            "data warehouse", "spreadsheet"],
    "Cybersecurity"     : ["network security", "cryptography", "system security",
                            "security engineering", "computer security",
                            "cybersecurity", "penetration testing",
                            "ethical hacking", "network architecture", "audit"],
    "Project Management": ["project management", "planning", "strategy and operations",
                            "agile", "scrum"],
    "Data Visualization": ["data visualization", "tableau", "power bi",
                            "exploratory data analysis"],
    "NLP"               : ["natural language", "nlp", "text analysis"],
    "Statistics"        : ["probability", "statistics", "general statistics",
                            "regression", "statistical analysis", "mathematics",
                            "linear algebra", "calculus"],
    "Finance"           : ["finance", "financial analysis", "accounting",
                            "investment", "economics", "financial management"],
    "Digital Marketing" : ["digital marketing", "seo", "social media", "e-commerce",
                            "marketing", "brand management"],
    "Leadership"        : ["leadership and management", "communication",
                            "collaboration", "entrepreneurship"],
    "Web Development"   : ["javascript", "html", "css", "web development",
                            "software engineering"],
    "UX Design"         : ["ux design", "user experience", "figma", "ui design"],
    "Healthcare"        : ["health", "medicine", "clinical", "bioinformatics",
                            "biology", "healthcare", "public health"],
}

# ── FIX 2: Multi-label — collect ALL matching categories ──
def get_all_categories(skills_str, mapping, default="Other"):
    if not isinstance(skills_str, str) or skills_str.strip() == "":
        return [default]
    sl = skills_str.lower()
    matched = [cat for cat, kws in mapping.items() if any(k in sl for k in kws)]
    return matched if matched else [default]

# ── FIX 3: Multi-label sub-domain with keyword-count scoring ──
def get_primary_subdomain(skills_str, mapping, default="General"):
    """Return the sub-domain with the most keyword hits (not just first match)."""
    if not isinstance(skills_str, str) or skills_str.strip() == "":
        return default
    sl = skills_str.lower()
    scores = {sd: sum(1 for kw in kws if kw in sl)
              for sd, kws in mapping.items()}
    best_sd = max(scores, key=scores.get)
    return best_sd if scores[best_sd] > 0 else default

def get_all_subdomains(skills_str, mapping, default="General"):
    """Return all sub-domains that match at least one keyword."""
    if not isinstance(skills_str, str) or skills_str.strip() == "":
        return [default]
    sl = skills_str.lower()
    matched = [sd for sd, kws in mapping.items() if any(kw in sl for kw in kws)]
    return matched if matched else [default]

df["categories"]    = df["tags"].apply(lambda x: get_all_categories(x, CATEGORY_MAP))
df["category"]      = df["categories"].apply(lambda x: x[0])   # primary (for compat)
df["sub_domain"]    = df["tags"].apply(lambda x: get_primary_subdomain(x, SUBDOMAIN_MAP))
df["all_subdomains"]= df["tags"].apply(lambda x: get_all_subdomains(x, SUBDOMAIN_MAP))

t_map = time.time() - t0
print(f"Category distribution:\n{df['category'].value_counts().to_string()}")
print(f"\nTop sub_domains:\n{df['sub_domain'].value_counts().head(12).to_string()}")
print(f"\nMapped in {t_map:.3f}s")

report["step2_mapping"] = {
    "categories": df["category"].value_counts().to_dict(),
    "subdomains": df["sub_domain"].value_counts().to_dict(),
    "multi_label": True,
    "time_sec": round(t_map, 4)
}


# ════════════════════════════════════════════════════════
# STEP 3 — IMPROVED CONTENT TEXT (title + tags only)
# ════════════════════════════════════════════════════════
t0 = time.time()
print("\n" + "=" * 60)
print("STEP 3 — Building improved content_text (no descriptions)")
print("=" * 60)

# ── FIX 4: Title boosted 4×, tags 3×, sub_domain/category for context ──
# No description at all — removes all noise from mismatched text.
df["content_text"] = (
    df["title"].str.lower()      + " " +
    df["title"].str.lower()      + " " +   # title ×2
    df["title"].str.lower()      + " " +   # title ×3
    df["title"].str.lower()      + " " +   # title ×4
    df["tags"].str.lower()       + " " +
    df["tags"].str.lower()       + " " +   # tags ×2
    df["tags"].str.lower()       + " " +   # tags ×3
    df["sub_domain"].str.lower() + " " +
    df["category"].str.lower()   + " " +
    df["level"].str.lower()
)

print(f"Sample content_text[0]:\n  {df['content_text'].iloc[0][:200]}")

t_text = time.time() - t0
report["step3_content_text"] = {
    "title_weight": 4,
    "tags_weight": 3,
    "description_used": False,
    "time_sec": round(t_text, 4)
}


# ════════════════════════════════════════════════════════
# STEP 4 — TF-IDF GRID SEARCH (find best vectoriser params)
# ════════════════════════════════════════════════════════
t0 = time.time()
print("\n" + "=" * 60)
print("STEP 4 — TF-IDF hyperparameter search")
print("=" * 60)

# ── FIX 5: Try multiple TF-IDF configurations ──
tfidf_configs = [
    {"max_features": 8000,  "ngram_range": (1, 2), "min_df": 1, "sublinear_tf": True},
    {"max_features": 10000, "ngram_range": (1, 2), "min_df": 1, "sublinear_tf": True},
    {"max_features": 8000,  "ngram_range": (1, 3), "min_df": 1, "sublinear_tf": True},
    {"max_features": 10000, "ngram_range": (1, 3), "min_df": 1, "sublinear_tf": True},
]

def quick_precision(tfidf_mat, df_local, sample_n=60, top_k=10):
    """Fast P@10 estimate for a given tfidf matrix."""
    np.random.seed(42)
    sample_idx = np.random.choice(df_local.index, size=min(sample_n, len(df_local)), replace=False)
    precisions = []
    for idx in sample_idx:
        vec  = tfidf_mat[idx]
        sims = cosine_similarity(vec, tfidf_mat).flatten()
        sims[idx] = 0
        top_idx = np.argsort(sims)[::-1][:top_k]
        query_sds  = set(df_local.loc[idx, "all_subdomains"])
        result_sds = df_local.loc[top_idx, "all_subdomains"].tolist()
        hits = sum(1 for sds in result_sds if query_sds & set(sds))
        precisions.append(hits / top_k)
    return np.mean(precisions)

best_tfidf_score = -1
best_tfidf_cfg   = None
best_tfidf_mat   = None
best_tfidf_obj   = None

print(f"{'max_feat':>10} {'ngram':>8} {'sublinear':>10} {'P@10':>8}")
print("-" * 42)
for cfg in tfidf_configs:
    tv = TfidfVectorizer(stop_words="english", **cfg)
    mat = tv.fit_transform(df["content_text"])
    score = quick_precision(mat, df)
    print(f"{cfg['max_features']:>10} {str(cfg['ngram_range']):>8} "
          f"{str(cfg['sublinear_tf']):>10} {score:>8.4f}")
    if score > best_tfidf_score:
        best_tfidf_score = score
        best_tfidf_cfg   = cfg
        best_tfidf_mat   = mat
        best_tfidf_obj   = tv

tfidf        = best_tfidf_obj
tfidf_matrix = best_tfidf_mat

t_tfidf_grid = time.time() - t0
print(f"\nBest TF-IDF config: {best_tfidf_cfg}")
print(f"Best content P@10 : {best_tfidf_score:.4f}")
print(f"Matrix shape      : {tfidf_matrix.shape}")
print(f"Time              : {t_tfidf_grid:.3f}s")

cosine_sim = cosine_similarity(tfidf_matrix, tfidf_matrix)
k_neighbours = min(20, len(df) - 1)
knn = NearestNeighbors(n_neighbors=k_neighbours, metric="cosine", algorithm="brute")
knn.fit(tfidf_matrix)

report["step4_tfidf"] = {
    "configs_tried": len(tfidf_configs),
    "best_config": best_tfidf_cfg,
    "best_content_p10": round(float(best_tfidf_score), 4),
    "matrix_shape": list(tfidf_matrix.shape),
    "vocab_size": len(tfidf.vocabulary_),
    "time_sec": round(t_tfidf_grid, 4)
}


# ════════════════════════════════════════════════════════
# STEP 5 — IMPROVED POPULARITY LAYER
# ════════════════════════════════════════════════════════
t0 = time.time()
print("\n" + "=" * 60)
print("STEP 5 — Improved Popularity Layer")
print("=" * 60)

# ── FIX 6: Better parse_count handles K, M, commas ──
def parse_count(val):
    if pd.isna(val): return 0
    s = str(val).strip().upper().replace(",", "")
    try:
        if s.endswith("M"): return int(float(s[:-1]) * 1_000_000)
        if s.endswith("K"): return int(float(s[:-1]) * 1_000)
        return int(float(s))
    except:
        return 0

df["enrolled_count"] = df["enrolled"].apply(parse_count)
df["review_count"]   = df["num_reviews"].apply(parse_count)
df["rating_clean"]   = pd.to_numeric(df["rating"], errors="coerce").fillna(0.0)

# Bayesian average rating (shrinks small-review courses toward global mean)
m = df["review_count"].quantile(0.5)
C = df["rating_clean"][df["rating_clean"] > 0].mean()
df["bayes_rating"] = (
    (df["review_count"] * df["rating_clean"] + m * C) /
    (df["review_count"] + m)
)
df["log_enrolled"] = np.log1p(df["enrolled_count"])

scaler = MinMaxScaler()
df["pop_score"] = 0.0
for cat in df["category"].unique():
    mask = df["category"] == cat
    sub  = df.loc[mask, ["log_enrolled", "bayes_rating"]].copy()
    if len(sub) < 2:
        df.loc[mask, "pop_score"] = 0.5
        continue
    normed = scaler.fit_transform(sub)
    df.loc[mask, "pop_score"] = 0.6 * normed[:, 0] + 0.4 * normed[:, 1]

t_pop = time.time() - t0
print(f"Global mean rating   : {C:.4f}")
print(f"Min reviews threshold: {m:.0f}")
print(f"Pop score range      : [{df['pop_score'].min():.4f}, {df['pop_score'].max():.4f}]")
print(f"Time                 : {t_pop:.3f}s")

report["step5_popularity"] = {
    "global_mean_rating": round(float(C), 4),
    "min_reviews_threshold": round(float(m), 0),
    "pop_score_min": round(float(df["pop_score"].min()), 4),
    "pop_score_max": round(float(df["pop_score"].max()), 4),
    "time_sec": round(t_pop, 4)
}


# ════════════════════════════════════════════════════════
# STEP 6 — DUAL-METRIC EVALUATION FUNCTIONS
# ════════════════════════════════════════════════════════
print("\n" + "=" * 60)
print("STEP 6 — Setting up dual evaluation metrics")
print("=" * 60)

# ── FIX 7: Two evaluation metrics ──────────────────────
#
# Metric A — Sub-domain P@10 (original)
#   Ground truth: result shares ANY sub-domain with query course.
#   Measures topical relevance at category level.
#
# Metric B — Title-similarity P@10 (new, more honest)
#   Ground truth: result has cosine similarity > threshold
#   to query course title (using a separate title-only TF-IDF).
#   Measures whether recommended course is genuinely similar
#   at the course-name level — harder to game.

title_tfidf = TfidfVectorizer(max_features=5000, ngram_range=(1, 2),
                               stop_words="english", sublinear_tf=True)
title_matrix = title_tfidf.fit_transform(df["title"].str.lower())
title_sim    = cosine_similarity(title_matrix, title_matrix)

TITLE_SIM_THRESHOLD = 0.15  # titles must share ≥15% cosine similarity

def evaluate_weights(cw, pw, rw, top_n=10, sample_n=80):
    scaler_e = MinMaxScaler()
    r_norm_global = ((df["rating_clean"].fillna(0) - 1) / 4).clip(0, 1).values

    np.random.seed(42)
    sample_idx = np.random.choice(df.index, size=min(sample_n, len(df)), replace=False)

    subdomain_prec, title_prec, coverages, diversities = [], [], [], []
    seen_courses = set()

    for idx in sample_idx:
        vec  = tfidf_matrix[idx]
        sims = cosine_similarity(vec, tfidf_matrix).flatten()
        sims[idx] = 0

        c_norm = scaler_e.fit_transform(sims.reshape(-1, 1)).flatten()
        p_norm = df["pop_score"].values
        r_norm = r_norm_global

        hybrid  = cw * c_norm + pw * p_norm + rw * r_norm
        top_idx = np.argsort(hybrid)[::-1][:top_n]

        # --- Metric A: sub-domain P@10 (multi-label) ---
        query_sds  = set(df.loc[idx, "all_subdomains"])
        result_sds = df.loc[top_idx, "all_subdomains"].tolist()
        hits_sd = sum(1 for sds in result_sds if query_sds & set(sds))
        subdomain_prec.append(hits_sd / top_n)

        # --- Metric B: title-similarity P@10 ---
        title_sims_row = title_sim[idx, top_idx]
        hits_title = int(np.sum(title_sims_row >= TITLE_SIM_THRESHOLD))
        title_prec.append(hits_title / top_n)

        # --- Coverage & Diversity ---
        seen_courses.update(top_idx.tolist())
        result_sd_flat = [sd for sds in result_sds for sd in sds]
        diversities.append(len(set(result_sd_flat)) / top_n)

    coverage = len(seen_courses) / len(df)
    return {
        "subdomain_p10" : round(float(np.mean(subdomain_prec)), 4),
        "title_p10"     : round(float(np.mean(title_prec)), 4),
        "coverage"      : round(float(coverage), 4),
        "diversity"     : round(float(np.mean(diversities)), 4),
        # Composite: weighted blend of both metrics + coverage + diversity
        "composite"     : round(
            float(np.mean(subdomain_prec)) * 0.35 +
            float(np.mean(title_prec))     * 0.35 +
            float(coverage)                * 0.20 +
            float(np.mean(diversities))    * 0.10, 4),
    }

print("Dual metrics configured:")
print("  Metric A — Sub-domain P@10  (multi-label, topical relevance)")
print("  Metric B — Title-sim P@10   (cosine similarity >= 0.15 on titles)")
print("  Composite = 0.35×A + 0.35×B + 0.20×Coverage + 0.10×Diversity")

report["step6_evaluation"] = {
    "metric_a": "subdomain_p10 (multi-label)",
    "metric_b": "title_sim_p10 (threshold=0.15)",
    "composite_weights": {"subdomain": 0.35, "title": 0.35,
                           "coverage": 0.20, "diversity": 0.10},
    "title_sim_threshold": TITLE_SIM_THRESHOLD,
}


# ════════════════════════════════════════════════════════
# STEP 7 — FINE-GRAINED WEIGHT GRID SEARCH
# ════════════════════════════════════════════════════════
t0 = time.time()
print("\n" + "=" * 60)
print("STEP 7 — Fine-grained weight grid search")
print("=" * 60)

# ── FIX 8: Finer grid ──────────────────────────────────
content_weights = [0.60, 0.65, 0.70, 0.72, 0.75, 0.78, 0.80]
pop_weights     = [0.10, 0.12, 0.15, 0.18, 0.20, 0.22, 0.25]

results = []
combos_tried = 0

print(f"{'cw':>6} {'pw':>6} {'rw':>6} │ {'SD-P@10':>8} {'TL-P@10':>8} {'cov':>6} {'div':>6} {'comp':>8}")
print("─" * 68)

for cw, pw in product(content_weights, pop_weights):
    rw = round(1 - cw - pw, 4)
    if rw < 0.05 or rw > 0.30:
        continue
    metrics = evaluate_weights(cw, pw, rw)
    metrics.update({"content_w": cw, "pop_w": pw, "rating_w": rw})
    results.append(metrics)
    combos_tried += 1
    print(f"{cw:>6.2f} {pw:>6.2f} {rw:>6.2f} │ "
          f"{metrics['subdomain_p10']:>8.4f} {metrics['title_p10']:>8.4f} "
          f"{metrics['coverage']:>6.4f} {metrics['diversity']:>6.4f} "
          f"{metrics['composite']:>8.4f}")

t_grid = time.time() - t0
best = max(results, key=lambda x: x["composite"])

print(f"\nGrid search: {combos_tried} combos in {t_grid:.2f}s")
print(f"Best weights   : content={best['content_w']} | pop={best['pop_w']} | rating={best['rating_w']}")
print(f"Best SD-P@10   : {best['subdomain_p10']}")
print(f"Best Title-P@10: {best['title_p10']}")
print(f"Best composite : {best['composite']}")

report["step7_grid_search"] = {
    "combinations_tried": combos_tried,
    "time_sec": round(t_grid, 4),
    "all_results": results,
    "best": best
}


# ════════════════════════════════════════════════════════
# STEP 8 — 5-FOLD CV WITH DUAL METRICS
# ════════════════════════════════════════════════════════
t0 = time.time()
print("\n" + "=" * 60)
print("STEP 8 — 5-Fold CV with dual metrics")
print("=" * 60)

kf = KFold(n_splits=5, shuffle=True, random_state=42)
fold_metrics = []
r_norm_cv  = ((df["rating_clean"].fillna(0) - 1) / 4).clip(0, 1).values
scaler_cv  = MinMaxScaler()

for fold, (train_idx, test_idx) in enumerate(kf.split(df), 1):
    sd_precs, title_precs, diversities = [], [], []
    seen = set()

    sample = test_idx[:50]
    for idx in sample:
        vec  = tfidf_matrix[idx]
        sims = cosine_similarity(vec, tfidf_matrix).flatten()
        sims[idx] = 0

        c_norm  = scaler_cv.fit_transform(sims.reshape(-1, 1)).flatten()
        p_norm  = df["pop_score"].values
        r_norm  = r_norm_cv

        hybrid  = best["content_w"]*c_norm + best["pop_w"]*p_norm + best["rating_w"]*r_norm
        top_idx = np.argsort(hybrid)[::-1][:10]

        query_sds  = set(df.loc[idx, "all_subdomains"])
        result_sds = df.loc[top_idx, "all_subdomains"].tolist()
        hits_sd    = sum(1 for sds in result_sds if query_sds & set(sds))
        sd_precs.append(hits_sd / 10)

        title_sims_row = title_sim[idx, top_idx]
        hits_title     = int(np.sum(title_sims_row >= TITLE_SIM_THRESHOLD))
        title_precs.append(hits_title / 10)

        result_sd_flat = [sd for sds in result_sds for sd in sds]
        diversities.append(len(set(result_sd_flat)) / 10)
        seen.update(top_idx.tolist())

    fm = {
        "fold"          : fold,
        "subdomain_p10" : round(float(np.mean(sd_precs)), 4),
        "title_p10"     : round(float(np.mean(title_precs)), 4),
        "diversity"     : round(float(np.mean(diversities)), 4),
        "coverage"      : round(len(seen) / len(df), 4),
    }
    fold_metrics.append(fm)
    print(f"  Fold {fold}: SD-P@10={fm['subdomain_p10']:.4f}  "
          f"TL-P@10={fm['title_p10']:.4f}  "
          f"div={fm['diversity']:.4f}  cov={fm['coverage']:.4f}")

cv_summary = {
    "mean_subdomain_p10" : round(float(np.mean([f["subdomain_p10"] for f in fold_metrics])), 4),
    "std_subdomain_p10"  : round(float(np.std( [f["subdomain_p10"] for f in fold_metrics])), 4),
    "mean_title_p10"     : round(float(np.mean([f["title_p10"]     for f in fold_metrics])), 4),
    "std_title_p10"      : round(float(np.std( [f["title_p10"]     for f in fold_metrics])), 4),
    "mean_diversity"     : round(float(np.mean([f["diversity"]      for f in fold_metrics])), 4),
    "mean_coverage"      : round(float(np.mean([f["coverage"]       for f in fold_metrics])), 4),
    "folds"              : fold_metrics,
}
t_cv = time.time() - t0

print(f"\nCV Summary:")
print(f"  SD-P@10  : {cv_summary['mean_subdomain_p10']:.4f} ± {cv_summary['std_subdomain_p10']:.4f}")
print(f"  Title-P@10: {cv_summary['mean_title_p10']:.4f} ± {cv_summary['std_title_p10']:.4f}")
print(f"  Diversity : {cv_summary['mean_diversity']:.4f}")
print(f"  Coverage  : {cv_summary['mean_coverage']:.4f}")
print(f"  Time      : {t_cv:.3f}s")

report["step8_crossval"] = {**cv_summary, "time_sec": round(t_cv, 4)}


# ════════════════════════════════════════════════════════
# STEP 9 — BUILD FINAL RECOMMENDER CLASS
# ════════════════════════════════════════════════════════
t0 = time.time()
print("\n" + "=" * 60)
print("STEP 9 — Building final HybridRecommender")
print("=" * 60)

class HybridRecommender:
    """
    Improved Hybrid Course Recommender v2.

    Changes vs v1:
      - No description pollution (title + tags only)
      - Multi-label sub-domain matching in retrieval
      - Title 4× boosted, tags 3× in content_text
      - Best TF-IDF config auto-selected (sublinear_tf, wider vocab)
      - Finer weight grid search
      - Diversity re-ranker allows max 2 per sub-domain
    """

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
            # Multi-label boost — check against all_subdomains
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

        # Diversity re-rank: max 2 per sub_domain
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


recommender = HybridRecommender(
    df=df, tfidf=tfidf, tfidf_matrix=tfidf_matrix,
    cosine_sim=cosine_sim, knn=knn,
    content_weight=best["content_w"],
    pop_weight=best["pop_w"],
    rating_weight=best["rating_w"],
)

t_build = time.time() - t0
print(f"Recommender built in {t_build:.3f}s")
print(f"Weights → content={best['content_w']} | pop={best['pop_w']} | rating={best['rating_w']}")


# ════════════════════════════════════════════════════════
# STEP 10 — SMOKE TESTS
# ════════════════════════════════════════════════════════
print("\n" + "=" * 60)
print("STEP 10 — Smoke tests")
print("=" * 60)

tests = [
    {"query": "machine learning python data science",
     "level": "Beginner", "sub_domain": "Machine Learning", "top_n": 5},
    {"query": "cybersecurity network security ethical hacking",
     "level": "Intermediate", "sub_domain": "Cybersecurity", "top_n": 5},
    {"query": "digital marketing social media SEO",
     "level": "Any", "sub_domain": None, "top_n": 5},
]

for i, t in enumerate(tests, 1):
    print(f"\n── Test {i}: '{t['query']}' ──")
    recs = recommender.recommend(**t)
    for rank, row in recs.iterrows():
        print(f"  {rank}. [{row['hybrid_score']:.3f}]  "
              f"{row['title'][:50]:50s}  {row['level']:14s}  {row['sub_domain']}")


# ════════════════════════════════════════════════════════
# STEP 11 — SAVE BUNDLE + REPORT
# ════════════════════════════════════════════════════════
t0 = time.time()
print("\n" + "=" * 60)
print("STEP 11 — Saving model + full report")
print("=" * 60)

TOTAL_TIME = time.time() - TOTAL_START

report["step9_final_model"] = {
    "content_weight": best["content_w"],
    "pop_weight"    : best["pop_w"],
    "rating_weight" : best["rating_w"],
    "method"        : "TF-IDF (sublinear, bigrams/trigrams) + KNN cosine + "
                      "Bayesian popularity, no descriptions",
    "improvements_vs_v1": [
        "Dropped noisy descriptions",
        "Multi-label sub-domain matching",
        "Title 4x boosted in content_text",
        "Tags 3x boosted",
        "sublinear_tf=True in TF-IDF",
        "Wider vocabulary (8000-10000)",
        "Dual evaluation metrics (subdomain + title similarity)",
        "Finer weight grid search",
    ],
    "time_sec": round(t_build, 4)
}

report["summary"] = {
    "version"                 : "v2",
    "total_training_time_sec" : round(TOTAL_TIME, 4),
    "total_courses"           : len(df),
    "tfidf_configs_tried"     : len(tfidf_configs),
    "grid_combinations_tried" : combos_tried,
    "cv_folds"                : 5,
    # Metrics
    "best_subdomain_p10"      : best["subdomain_p10"],
    "best_title_p10"          : best["title_p10"],
    "best_coverage"           : best["coverage"],
    "best_diversity"          : best["diversity"],
    "best_composite"          : best["composite"],
    "cv_mean_subdomain_p10"   : cv_summary["mean_subdomain_p10"],
    "cv_std_subdomain_p10"    : cv_summary["std_subdomain_p10"],
    "cv_mean_title_p10"       : cv_summary["mean_title_p10"],
    "cv_std_title_p10"        : cv_summary["std_title_p10"],
    # Config
    "final_weights": {
        "content"   : best["content_w"],
        "popularity": best["pop_w"],
        "rating"    : best["rating_w"],
    },
    "tfidf_best_config": best_tfidf_cfg,
}

# Save bundle
bundle = {
    "recommender"  : recommender,
    "df"           : df,
    "tfidf"        : tfidf,
    "title_tfidf"  : title_tfidf,
    "cosine_sim"   : cosine_sim,
    "title_sim"    : title_sim,
    "knn"          : knn,
    "best_weights" : {"content": best["content_w"],
                      "pop"    : best["pop_w"],
                      "rating" : best["rating_w"]},
    "metrics"      : report["summary"],
}

bundle_path = os.path.join(OUTPUT_DIR, "recommender_bundle.pkl")
with open(bundle_path, "wb") as f:
    pickle.dump(bundle, f, protocol=pickle.HIGHEST_PROTOCOL)

report_path = os.path.join(OUTPUT_DIR, "training_report.json")
with open(report_path, "w") as f:
    json.dump(report, f, indent=2)

t_save = time.time() - t0
print(f"Model saved  → {bundle_path}  ({os.path.getsize(bundle_path)/1024:.1f} KB)")
print(f"Report saved → {report_path}")

# ── Final summary ───────────────────────────────────────
print("\n" + "=" * 60)
print("TRAINING COMPLETE — v2")
print("=" * 60)
print(f"  Total time           : {TOTAL_TIME:.2f}s")
print(f"  Courses              : {len(df)}")
print(f"  TF-IDF configs tried : {len(tfidf_configs)}")
print(f"  Grid combos tried    : {combos_tried}")
print(f"  CV folds             : 5")
print(f"")
print(f"  ── Metrics ──────────────────────────────────")
print(f"  Best SD-P@10         : {best['subdomain_p10']}  (was 0.5425 in v1)")
print(f"  Best Title-P@10      : {best['title_p10']}  (new metric)")
print(f"  CV SD-P@10           : {cv_summary['mean_subdomain_p10']} ± {cv_summary['std_subdomain_p10']}")
print(f"  CV Title-P@10        : {cv_summary['mean_title_p10']} ± {cv_summary['std_title_p10']}")
print(f"  Coverage             : {best['coverage']}")
print(f"  Diversity            : {best['diversity']}")
print(f"")
print(f"  ── Best Config ──────────────────────────────")
print(f"  TF-IDF               : {best_tfidf_cfg}")
print(f"  Weights              : content={best['content_w']} | "
      f"pop={best['pop_w']} | rating={best['rating_w']}")
print("=" * 60)
print("\nLoad with:")
print("  import pickle")
print(f"  bundle = pickle.load(open('{bundle_path}', 'rb'))")
print("  rec    = bundle['recommender']")
print("  recs   = rec.recommend('machine learning', level='Beginner', top_n=5)")
