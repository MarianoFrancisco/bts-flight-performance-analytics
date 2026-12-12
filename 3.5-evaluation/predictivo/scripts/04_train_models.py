"""
04 - Entrenamiento, ajuste y evaluación de modelos (Data Analyst 2 - Predictivo).

Objetivo: predecir ArrDel15 (llegada con 15 minutos o más de retraso) con variables
conocidas antes del vuelo (ver 03_build_features.py).

Diseño de la prueba (CRISP-DM 3.4):
  - Entrenamiento 2011-2018 (muestra), validación 2019 (muestra), prueba 2021 (año completo),
    robustez 2020 (año completo, choque COVID).
  - Las transformaciones que aprenden de los datos (TargetEncoder, StandardScaler) se
    ajustan solo con entrenamiento, dentro de un Pipeline.
  - Hiperparámetros y umbral de decisión se eligen en validación (máx. PR-AUC y máx. F1).
  - Desbalance de clases (~19% positivos): class_weight="balanced".

Modelos:
  R0  Referencia: siempre "a tiempo" (DummyClassifier)
  R1  Referencia: regla histórica = tasa de retraso de entrenamiento por (Origin, dep_hour)
  M1  Regresión logística
  M2  Random Forest
  M3  Gradient Boosting (HistGradientBoostingClassifier)

Uso:
    python scripts/04_train_models.py
    SMOKE=1 -> prueba rápida con muestras pequeñas; escribe en modelos_smoke/ y resultados_smoke/
"""
from __future__ import annotations

import json
import platform
import time
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, balanced_accuracy_score,
                             confusion_matrix, f1_score, precision_recall_curve, precision_score,
                             recall_score, roc_auc_score, roc_curve)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler, TargetEncoder

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

import unicodedata  # noqa: E402

from config import MODEL_DATA as DATA  # noqa: E402
from config import MODELOS as MODELS  # noqa: E402
from config import RESULTADOS as REPORT  # noqa: E402
from config import SMOKE  # noqa: E402

SEED = 42
CHUNK = 1_000_000

META = json.loads((DATA / "features_meta.json").read_text(encoding="utf8"))
NUM, CAT, TARGET = META["features_num"], META["features_cat"], META["target"]

# Paleta (dataviz skill, referencia validada): slots categóricos 1-3 para los 3 modelos
COLORS = {"M1": "#257de0", "M2": "#f47230", "M3": "#00b894", "R1": "#666666", "R0": "#c2c2c2"}
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SEQ = LinearSegmentedColormap.from_list("seq_blue", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
})

NAMES = {
    "R0": "Referencia: siempre a tiempo",
    "R1": "Referencia: regla histórica (origen × hora)",
    "M1": "Regresión logística",
    "M2": "Random Forest",
    "M3": "Gradient Boosting (HistGB)",
}


# ----------------------------------------------------------------------------- modelos
def te() -> TargetEncoder:
    # Codificación con validación cruzada interna (cross-fitting) para no filtrar el objetivo
    return TargetEncoder(target_type="binary", cv=StratifiedKFold(5, shuffle=True, random_state=SEED))


def linear_pipeline(alpha: float) -> Pipeline:
    onehot = ["Month", "DayOfWeek", "dep_hour"]
    scaled = [c for c in NUM if c not in onehot]
    pre = ColumnTransformer([
        ("te", Pipeline([("enc", te()), ("sc", StandardScaler())]), CAT),
        ("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32), onehot),
        ("num", StandardScaler(), scaled),
    ])
    clf = LogisticRegression(alpha=alpha, class_weight="balanced", max_iter=500, random_state=SEED)
    return Pipeline([("pre", pre), ("clf", clf)])


def tree_pre() -> ColumnTransformer:
    return ColumnTransformer([("te", te(), CAT), ("num", "passthrough", NUM)])


def rf_pipeline(max_depth: int) -> Pipeline:
    clf = RandomForestClassifier(
        n_estimators=150, max_depth=max_depth, min_samples_leaf=100, max_features="sqrt",
        max_samples=50_000 if SMOKE else 1_000_000, class_weight="balanced_subsample", n_jobs=-1, random_state=SEED)
    return Pipeline([("pre", tree_pre()), ("clf", clf)])


def hgb_pipeline(max_leaf_nodes: int) -> Pipeline:
    clf = HistGradientBoostingClassifier(
        learning_rate=0.1, max_iter=600, max_leaf_nodes=max_leaf_nodes, min_samples_leaf=200,
        l2_regularization=1.0, early_stopping=True, validation_fraction=0.1,
        n_iter_no_change=30, scoring="loss", class_weight="balanced", random_state=SEED)
    return Pipeline([("pre", tree_pre()), ("clf", clf)])


GRID = {
    "M1": [("alpha=1 (C=1)", lambda: linear_pipeline(1.0)), ("alpha=10 (C=0.1)", lambda: linear_pipeline(10.0))],
    "M2": [("max_depth=14", lambda: rf_pipeline(14)), ("max_depth=20", lambda: rf_pipeline(20))],
    "M3": [("max_leaf_nodes=31", lambda: hgb_pipeline(31)), ("max_leaf_nodes=127", lambda: hgb_pipeline(127))],
}


class HistoricalRule:
    """R1: probabilidad = tasa de retraso de entrenamiento por (Origin, dep_hour), con respaldo global."""

    def fit(self, X: pd.DataFrame, y: pd.Series):
        g = pd.DataFrame({"o": X.Origin.values, "h": X.dep_hour.values, "y": y.values})
        stats = g.groupby(["o", "h"]).y.agg(["sum", "count"])
        self.prior_ = float(y.mean())
        k = 50  # suavizado hacia la media global
        self.table_ = ((stats["sum"] + k * self.prior_) / (stats["count"] + k)).rename("p")
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        idx = pd.MultiIndex.from_arrays([X.Origin.values, X.dep_hour.values])
        p = self.table_.reindex(idx).fillna(self.prior_).to_numpy()
        return np.column_stack([1 - p, p])


# ----------------------------------------------------------------------------- utilidades
def slug(name: str) -> str:
    """Nombre de archivo ASCII: 'Regresión logística' -> 'regresion_logistica'."""
    ascii_name = unicodedata.normalize("NFKD", name.split(" (")[0]).encode("ascii", "ignore").decode()
    return ascii_name.replace(" ", "_").lower()


def load(split: str) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    df = pd.read_parquet(DATA / f"{split}.parquet")
    if SMOKE:
        df = df.sample(min(len(df), 150_000), random_state=SEED).reset_index(drop=True)
    for c in CAT:
        df[c] = df[c].astype(object)
    return df[NUM + CAT], df[TARGET], df


def proba(model, X: pd.DataFrame) -> tuple[np.ndarray, float]:
    t = time.time()
    out = np.concatenate([model.predict_proba(X.iloc[i:i + CHUNK])[:, 1] for i in range(0, len(X), CHUNK)])
    return out, time.time() - t


def best_threshold(y: np.ndarray, p: np.ndarray) -> float:
    prec, rec, thr = precision_recall_curve(y, p)
    f1 = 2 * prec * rec / np.clip(prec + rec, 1e-12, None)
    return float(thr[np.nanargmax(f1[:-1])])


def metrics(y: np.ndarray, p: np.ndarray, thr: float) -> dict:
    yhat = (p >= thr).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(y, yhat, labels=[0, 1]).ravel()
    one_class = len(np.unique(p)) == 1
    return {
        "roc_auc": np.nan if one_class else roc_auc_score(y, p),
        "pr_auc": average_precision_score(y, p),
        "umbral": thr,
        "accuracy": accuracy_score(y, yhat),
        "balanced_accuracy": balanced_accuracy_score(y, yhat),
        "precision": precision_score(y, yhat, zero_division=0),
        "recall": recall_score(y, yhat, zero_division=0),
        "especificidad": tn / (tn + fp) if (tn + fp) else np.nan,
        "f1": f1_score(y, yhat, zero_division=0),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "n": int(len(y)), "tasa_positivos": float(np.mean(y)),
    }


def segment_table(df: pd.DataFrame, y: np.ndarray, p: np.ndarray, thr: float, col: str) -> pd.DataFrame:
    d = pd.DataFrame({"seg": df[col].values, "y": y, "p": p, "yhat": (p >= thr).astype(np.int8)})
    rows = []
    for seg, g in d.groupby("seg"):
        tp = int(((g.yhat == 1) & (g.y == 1)).sum())
        rows.append({
            col: seg, "n": len(g), "tasa_real": g.y.mean(), "tasa_predicha": g.yhat.mean(),
            "precision": tp / max(int(g.yhat.sum()), 1), "recall": tp / max(int(g.y.sum()), 1),
            "roc_auc": roc_auc_score(g.y, g.p) if g.y.nunique() == 2 else np.nan,
        })
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- gráficos
def plot_confusions(results: dict, keys: list[str], split_label: str, path: Path) -> None:
    fig, axes = plt.subplots(1, len(keys), figsize=(4.2 * len(keys), 4.0), sharey=True,
                             gridspec_kw={"wspace": 0.08})
    for ax, k in zip(np.atleast_1d(axes), keys):
        m = results[k]
        cm = np.array([[m["tn"], m["fp"]], [m["fn"], m["tp"]]])
        row_pct = cm / cm.sum(axis=1, keepdims=True)
        ax.imshow(row_pct, cmap=SEQ, vmin=0, vmax=1)
        ax.grid(False)
        for i in range(2):
            for j in range(2):
                ink = "#ffffff" if row_pct[i, j] > 0.55 else INK
                ax.text(j, i, f"{cm[i, j]:,}\n{row_pct[i, j]:.1%} de la fila",
                        ha="center", va="center", color=ink, fontsize=9.5)
        ax.set_xticks([0, 1], ["Pred. a tiempo", "Pred. retraso"])
        ax.set_yticks([0, 1], ["Real a tiempo", "Real retraso"])
        ax.tick_params(length=0)
        ax.set_title(f"{NAMES[k]}\nUmbral {m['umbral']:.2f} · F1 {m['f1']:.3f} · Recall {m['recall']:.2f}",
                     fontsize=10, color=INK, loc="left")
        for s in ax.spines.values():
            s.set_visible(False)
    fig.subplots_adjust(top=0.78)
    fig.suptitle(f"Matrices de confusión — {split_label}", x=0.01, y=0.99, ha="left", fontsize=12, fontweight="bold")
    fig.text(0.01, -0.03, "Color = % de cada fila real (recall en la diagonal inferior). "
             "Umbral elegido en validación 2019 (máx. F1).", color=INK2, fontsize=8.5)
    fig.savefig(path)
    plt.close(fig)


def plot_curves(curves: dict, y: np.ndarray, split_label: str, path: Path) -> None:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4.3))
    for k, p in curves.items():
        lw = 2 if k.startswith("M") else 1.5
        ls = "-" if k.startswith("M") else "--"
        fpr, tpr, _ = roc_curve(y, p)
        a1.plot(fpr, tpr, color=COLORS[k], lw=lw, ls=ls, label=f"{NAMES[k]} (AUC {roc_auc_score(y, p):.3f})")
        prec, rec, _ = precision_recall_curve(y, p)
        a2.plot(rec, prec, color=COLORS[k], lw=lw, ls=ls, label=f"{NAMES[k]} (AP {average_precision_score(y, p):.3f})")
    a1.plot([0, 1], [0, 1], color=AXIS, lw=1, ls=":")
    a2.axhline(y.mean(), color=AXIS, lw=1, ls=":")
    a1.set(xlabel="Tasa de falsos positivos", ylabel="Tasa de verdaderos positivos (recall)", title="Curva ROC")
    a2.set(xlabel="Recall", ylabel="Precisión", title="Curva precisión-recall")
    for a in (a1, a2):
        a.title.set_ha("left")
        a.title.set_x(0)
        a.legend(frameon=False, fontsize=8, loc="lower right" if a is a1 else "upper right")
    fig.suptitle(f"Curvas de desempeño — {split_label}", x=0.01, ha="left", fontsize=12, fontweight="bold")
    fig.savefig(path)
    plt.close(fig)


def plot_metric_bars(df: pd.DataFrame, split_label: str, path: Path) -> None:
    cols = ["roc_auc", "pr_auc", "f1", "precision", "recall"]
    labels = ["ROC-AUC", "PR-AUC", "F1", "Precisión", "Recall"]
    keys = [k for k in ["R1", "M1", "M2", "M3"] if k in df.index]
    x = np.arange(len(cols))
    w = 0.8 / len(keys)
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for i, k in enumerate(keys):
        vals = df.loc[k, cols].astype(float).values
        bars = ax.bar(x + (i - (len(keys) - 1) / 2) * w, vals, width=w * 0.9, color=COLORS[k], label=NAMES[k])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, color=INK2)
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 1)
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, ncol=2, fontsize=8.5, loc="upper right")
    ax.set_title(f"Métricas por modelo — {split_label}", loc="left", fontsize=12, fontweight="bold")
    fig.text(0.01, -0.03, "Clase positiva = llegada con ≥15 min de retraso. Umbral elegido en validación 2019.",
             color=INK2, fontsize=8.5)
    fig.savefig(path)
    plt.close(fig)


def plot_importance(imp: pd.DataFrame, label: str, path: Path) -> None:
    imp = imp.sort_values("importancia_media")
    fig, ax = plt.subplots(figsize=(7.5, 0.32 * len(imp) + 1.2))
    ax.barh(imp.variable, imp.importancia_media, xerr=imp.importancia_std, color=COLORS["M3"] if label == "M3" else COLORS[label],
            height=0.6, error_kw={"ecolor": INK2, "lw": 1})
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Caída de PR-AUC al permutar la variable")
    ax.set_title(f"Importancia por permutación — {NAMES[label]} (validación 2019)", loc="left", fontsize=11, fontweight="bold")
    fig.savefig(path)
    plt.close(fig)


# ----------------------------------------------------------------------------- principal
def main() -> None:
    MODELS.mkdir(exist_ok=True)
    REPORT.mkdir(parents=True, exist_ok=True)
    t_all = time.time()

    Xtr, ytr, _ = load("train")
    Xva, yva, _ = load("valid")
    print(f"train {len(Xtr):,} | valid {len(Xva):,}", flush=True)

    tuning, fitted, val_proba = [], {}, {}

    # Referencias
    for k, model in [("R0", DummyClassifier(strategy="most_frequent")), ("R1", HistoricalRule())]:
        t = time.time()
        model.fit(Xtr, ytr)
        fit_s = time.time() - t
        p, pred_s = proba(model, Xva)
        fitted[k], val_proba[k] = (model, "-", fit_s), p
        print(f"{k} listo", flush=True)

    # Candidatos con ajuste de hiperparámetros en validación
    for k, options in GRID.items():
        best = None
        for params, make in options:
            model = make()
            t = time.time()
            model.fit(Xtr, ytr)
            fit_s = time.time() - t
            p, pred_s = proba(model, Xva)
            ap, auc = average_precision_score(yva, p), roc_auc_score(yva, p)
            extra = ""
            if k == "M3":
                extra = f"iter={model.named_steps['clf'].n_iter_}"
            tuning.append({"modelo": k, "nombre": NAMES[k], "params": params, "valid_pr_auc": ap,
                           "valid_roc_auc": auc, "fit_s": round(fit_s, 1), "pred_s_valid": round(pred_s, 1), "nota": extra})
            print(f"{k} {params}: PR-AUC {ap:.4f} ROC-AUC {auc:.4f} fit {fit_s:.0f}s {extra}", flush=True)
            if best is None or ap > best[0]:
                best = (ap, model, params, fit_s, p)
        _, model, params, fit_s, p = best
        fitted[k], val_proba[k] = (model, params, fit_s), p
        joblib.dump(model, MODELS / f"{k}_{slug(NAMES[k])}.joblib", compress=("xz", 9))
    pd.DataFrame(tuning).to_csv(REPORT / "tuning_log.csv", index=False)

    # Umbrales (validación) y métricas de validación
    thresholds = {k: (0.5 if k == "R0" else best_threshold(yva.values, val_proba[k])) for k in fitted}
    valid_metrics = {k: metrics(yva.values, val_proba[k], thresholds[k]) for k in fitted}

    # Importancia por permutación del mejor modelo (muestra de validación)
    best_key = max(["M1", "M2", "M3"], key=lambda k: valid_metrics[k]["pr_auc"])
    sub = Xva.sample(min(len(Xva), 100_000 if not SMOKE else 10_000), random_state=SEED)
    pi = permutation_importance(fitted[best_key][0], sub, yva.loc[sub.index], scoring="average_precision",
                                n_repeats=3, random_state=SEED, n_jobs=1)
    imp = pd.DataFrame({"variable": NUM + CAT, "importancia_media": pi.importances_mean,
                        "importancia_std": pi.importances_std}).sort_values("importancia_media", ascending=False)
    imp.to_csv(REPORT / f"feature_importance_{best_key}.csv", index=False)
    plot_importance(imp, best_key, REPORT / f"feature_importance_{best_key}.png")
    print(f"Mejor en validación: {best_key}", flush=True)
    del Xtr, ytr

    # Evaluación en prueba 2021 y robustez 2020
    all_metrics = {"valid_2019": valid_metrics}
    for split, label in [("test", "Prueba 2021 (año completo)"), ("covid", "Robustez 2020 (COVID, año completo)")]:
        X, y, df = load(split)
        res, curves = {}, {}
        for k, (model, params, fit_s) in fitted.items():
            p, pred_s = proba(model, X)
            res[k] = metrics(y.values, p, thresholds[k])
            res[k].update({"params": params, "fit_s": round(fit_s, 1), "pred_s_por_millon": round(pred_s / len(X) * 1e6, 2)})
            curves[k] = p
            print(f"{split} {k}: ROC-AUC {res[k]['roc_auc']:.4f} PR-AUC {res[k]['pr_auc']:.4f} F1 {res[k]['f1']:.4f}", flush=True)
        all_metrics[split] = res
        tag = "test_2021" if split == "test" else "covid_2020"
        mdf = pd.DataFrame(res).T
        mdf.insert(0, "modelo", [NAMES[k] for k in mdf.index])
        mdf.to_csv(REPORT / f"metrics_{tag}.csv", index_label="id")
        plot_confusions(res, ["M1", "M2", "M3"], label, REPORT / f"confusion_matrices_{tag}.png")
        plot_curves({k: curves[k] for k in ["R1", "M1", "M2", "M3"]}, y.values, label, REPORT / f"roc_pr_{tag}.png")
        plot_metric_bars(mdf, label, REPORT / f"metrics_comparison_{tag}.png")
        if split == "test":
            for col in ["Reporting_Airline", "Month", "dep_hour"]:
                segment_table(df, y.values, curves[best_key], thresholds[best_key], col).to_csv(
                    REPORT / f"segments_{best_key}_{col}_test_2021.csv", index=False)
        del X, y, df, curves

    vdf = pd.DataFrame(valid_metrics).T
    vdf.insert(0, "modelo", [NAMES[k] for k in vdf.index])
    vdf.to_csv(REPORT / "metrics_valid_2019.csv", index_label="id")

    experiment = {
        "fecha_utc": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
        "python": platform.python_version(), "sklearn": sklearn.__version__, "pandas": pd.__version__,
        "seed": SEED, "datos": META, "umbrales": thresholds, "mejor_en_validacion": best_key,
        "hiperparametros_elegidos": {k: v[1] for k, v in fitted.items()},
        "metricas": {s: {k: {m: (None if isinstance(v, float) and np.isnan(v) else v) for m, v in d.items()}
                         for k, d in res.items()} for s, res in all_metrics.items()},
        "duracion_s": round(time.time() - t_all),
    }
    (REPORT / "experiment.json").write_text(json.dumps(experiment, indent=2, ensure_ascii=False, default=float), encoding="utf8")
    print(f"Listo en {time.time() - t_all:.0f}s", flush=True)


if __name__ == "__main__":
    main()
