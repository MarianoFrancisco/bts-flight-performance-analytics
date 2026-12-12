"""
05 - Análisis de sensibilidad y regeneración de gráficos.

1) Ablación: reentrena el mejor modelo (M3, mismos hiperparámetros) SIN las variables de
   rotación de aeronave (tail_leg, tail_legs_day). Esas variables suponen que la matrícula
   asignada se conoce el día de operación; si no fuera así, este es el desempeño esperado.
2) Regenera las matrices de confusión desde los CSV de métricas (sin reentrenar).

Uso:
    python scripts/05_ablation_and_plots.py
"""
import importlib.util
import json
import time

import pandas as pd

from config import ROOT

spec = importlib.util.spec_from_file_location("tm", ROOT / "scripts" / "04_train_models.py")
tm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tm)

REPORT = tm.REPORT
DROP = ["tail_leg", "tail_legs_day"]

# 2) Gráficos desde CSV
for tag, label in [("test_2021", "Prueba 2021 (año completo)"), ("covid_2020", "Robustez 2020 (COVID, año completo)")]:
    m = pd.read_csv(REPORT / f"metrics_{tag}.csv", index_col="id")
    res = {k: m.loc[k].to_dict() for k in m.index}
    tm.plot_confusions(res, ["M1", "M2", "M3"], label, REPORT / f"confusion_matrices_{tag}.png")
print("Matrices regeneradas", flush=True)

# 1) Ablación
tm.NUM = [c for c in tm.NUM if c not in DROP]
exp = json.loads((REPORT / "experiment.json").read_text(encoding="utf8"))
leaves = int(exp["hiperparametros_elegidos"]["M3"].split("=")[1])

Xtr, ytr, _ = tm.load("train")
Xva, yva, _ = tm.load("valid")
Xtr, Xva = Xtr.drop(columns=DROP, errors="ignore"), Xva.drop(columns=DROP, errors="ignore")
model = tm.hgb_pipeline(leaves)
t = time.time()
model.fit(Xtr, ytr)
fit_s = time.time() - t
pva, _ = tm.proba(model, Xva)
thr = tm.best_threshold(yva.values, pva)

rows = []
full = pd.read_csv(REPORT / "metrics_valid_2019.csv", index_col="id").loc["M3"]
rows.append({"variante": "M3 con rotación de aeronave", "split": "valid_2019", "roc_auc": full.roc_auc,
             "pr_auc": full.pr_auc, "f1": full.f1, "recall": full.recall, "precision": full.precision})
mv = tm.metrics(yva.values, pva, thr)
rows.append({"variante": "M3 sin rotación de aeronave", "split": "valid_2019", **{k: mv[k] for k in ["roc_auc", "pr_auc", "f1", "recall", "precision"]}})
del Xtr, ytr

for split, tag in [("test", "test_2021"), ("covid", "covid_2020")]:
    X, y, _ = tm.load(split)
    p, _ = tm.proba(model, X.drop(columns=DROP, errors="ignore"))
    mt = tm.metrics(y.values, p, thr)
    full = pd.read_csv(REPORT / f"metrics_{tag}.csv", index_col="id").loc["M3"]
    rows.append({"variante": "M3 con rotación de aeronave", "split": tag, "roc_auc": full.roc_auc,
                 "pr_auc": full.pr_auc, "f1": full.f1, "recall": full.recall, "precision": full.precision})
    rows.append({"variante": "M3 sin rotación de aeronave", "split": tag, **{k: mt[k] for k in ["roc_auc", "pr_auc", "f1", "recall", "precision"]}})
    del X, y

out = pd.DataFrame(rows)
num_cols = ["roc_auc", "pr_auc", "f1", "recall", "precision"]
out[num_cols] = out[num_cols].astype(float).round(4)
out.to_csv(REPORT / "ablation_tail_features.csv", index=False)
print(out.to_string(index=False))
print(f"fit {fit_s:.0f}s, umbral {thr:.3f}")
