"""
06 - Umbral operativo P14 (Data Analyst 2 - Predictivo).

Criterio del Data Administrator (1-data-administrator/docs/09_contratos_analiticos.md,
"Criterio operativo P14", revisión 1.2):
  - Desempeño mínimo: recall >= 0,60 para ArrDel15 = 1 en la prueba de 2021.
  - Costo relativo: un falso negativo (FN) cuesta 3 y un falso positivo (FP) cuesta 1.
  - En validación 2019 se elige el umbral que minimiza (3*FN + FP) / N entre los que
    logran recall >= 0,60. La alerta se emite si el puntaje del modelo >= umbral.
  - El umbral se congela y se aplica sin cambios a 2021 (prueba) y 2020 (robustez).

Usa los modelos ya entrenados por 04_train_models.py (M1, M2, M3) y vuelve a ajustar
la referencia R1 (tabla de entrenamiento, determinista). R0 ("siempre a tiempo") no
emite alertas: su recall es 0 con cualquier umbral y se reporta como referencia.

Uso:
    python scripts/06_umbral_p14.py
"""
from __future__ import annotations

import importlib
import json
import time

import joblib
import numpy as np
import pandas as pd

m04 = importlib.import_module("04_train_models")  # reutiliza carga, métricas, estilo y R1
from config import RESULTADOS as REPORT  # noqa: E402

plt = m04.plt
COSTO_FN, COSTO_FP, RECALL_MIN = 3, 1, 0.60
CANDIDATOS = ["M1", "M2", "M3"]
SPLITS = [("valid", "valid_2019", "Validación 2019 (muestra)"),
          ("test", "test_2021", "Prueba 2021 (año completo)"),
          ("covid", "covid_2020", "Robustez 2020 (COVID, año completo)")]


def umbral_p14(y: np.ndarray, p: np.ndarray) -> tuple[float, pd.DataFrame]:
    """Umbral de mínimo costo (3*FN + FP)/N con recall >= RECALL_MIN; devuelve también la curva."""
    order = np.argsort(-p, kind="stable")
    ps, ys = p[order], y[order]
    tp = np.cumsum(ys)
    fp = np.cumsum(1 - ys)
    last = np.r_[np.flatnonzero(ps[1:] != ps[:-1]), len(ps) - 1]  # último índice de cada valor distinto
    pos, n = int(y.sum()), len(y)
    curva = pd.DataFrame({"umbral": ps[last], "tp": tp[last], "fp": fp[last]})
    curva["fn"] = pos - curva.tp
    curva["recall"] = curva.tp / pos
    curva["costo"] = (COSTO_FN * curva.fn + COSTO_FP * curva.fp) / n
    ok = curva[curva.recall >= RECALL_MIN]
    return float(ok.loc[ok.costo.idxmin(), "umbral"]), curva


def evaluar(y: np.ndarray, p: np.ndarray, thr: float) -> dict:
    m = m04.metrics(y, p, thr)
    m["tasa_alertados"] = (m["tp"] + m["fp"]) / m["n"]
    m["costo_ponderado"] = (COSTO_FN * m["fn"] + COSTO_FP * m["fp"]) / m["n"]
    m["cumple_recall_min"] = bool(m["recall"] >= RECALL_MIN)
    return m


def plot_confusiones(res: dict, label: str, path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 4.0), sharey=True, gridspec_kw={"wspace": 0.08})
    for ax, k in zip(axes, CANDIDATOS):
        m = res[k]
        cm = np.array([[m["tn"], m["fp"]], [m["fn"], m["tp"]]])
        row = cm / cm.sum(axis=1, keepdims=True)
        ax.imshow(row, cmap=m04.SEQ, vmin=0, vmax=1)
        ax.grid(False)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{cm[i, j]:,}\n{row[i, j]:.1%} de la fila", ha="center", va="center",
                        color="#ffffff" if row[i, j] > 0.55 else m04.INK, fontsize=9.5)
        ax.set_xticks([0, 1], ["Sin alerta", "Alerta"])
        ax.set_yticks([0, 1], ["Real a tiempo", "Real retraso"])
        ax.tick_params(length=0)
        estado = "cumple" if m["cumple_recall_min"] else "no cumple"
        ax.set_title(f"{m04.NAMES[k]}\nUmbral {m['umbral']:.3f} · Recall {m['recall']:.1%} ({estado}) · "
                     f"Costo {m['costo_ponderado']:.3f}", fontsize=9.5, color=m04.INK, loc="left")
        for s in ax.spines.values():
            s.set_visible(False)
    fig.subplots_adjust(top=0.78)
    fig.suptitle(f"Matrices de confusión con el umbral P14 — {label}", x=0.01, y=0.99, ha="left",
                 fontsize=12, fontweight="bold")
    fig.text(0.01, -0.03, "Umbral elegido en validación 2019: mínimo (3·FN + FP)/N con recall ≥ 60 %, "
             "congelado para 2021 y 2020. Color = % de cada fila real.", color=m04.INK2, fontsize=8.5)
    fig.savefig(path)
    plt.close(fig)


def plot_costo(curvas: dict, umbrales: dict, path) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    for k in CANDIDATOS:
        c = curvas[k]
        c = c.iloc[np.linspace(0, len(c) - 1, min(len(c), 2000)).astype(int)]
        ax.plot(c.recall, c.costo, color=m04.COLORS[k], lw=2, label=m04.NAMES[k])
        sel = curvas[k].loc[curvas[k].umbral == umbrales[k]].iloc[0]
        ax.plot(sel.recall, sel.costo, "o", ms=8, color=m04.COLORS[k], mec="#ffffff", mew=2)
    ax.axvline(RECALL_MIN, color=m04.INK2, lw=1, ls="--")
    ax.text(RECALL_MIN + 0.01, ax.get_ylim()[1] * 0.97, "recall mínimo 60 %", color=m04.INK2, fontsize=8.5, va="top")
    ax.set(xlabel="Recall (retrasos detectados)", ylabel="Costo ponderado (3·FN + FP) / N")
    ax.set_title("Costo ponderado según el recall — validación 2019", loc="left", fontsize=12, fontweight="bold")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    fig.text(0.01, -0.03, "Cada punto marca el umbral elegido: el de menor costo con recall ≥ 60 %.",
             color=m04.INK2, fontsize=8.5)
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    t0 = time.time()
    modelos = {k: joblib.load(next(m04.MODELS.glob(f"{k}_*.joblib"))) for k in CANDIDATOS}
    Xtr, ytr, _ = m04.load("train")
    modelos["R1"] = m04.HistoricalRule().fit(Xtr, ytr)
    del Xtr, ytr
    claves = ["R1"] + CANDIDATOS

    umbrales, curvas, filas, salida = {}, {}, [], {}
    for split, tag, label in SPLITS:
        X, y, df = m04.load(split)
        yv = y.values
        res = {}
        for k in claves:
            p, _ = m04.proba(modelos[k], X)
            if split == "valid":
                umbrales[k], curvas[k] = umbral_p14(yv, p)
            res[k] = evaluar(yv, p, umbrales[k])
            if split == "test" and k == "M3":
                for col in ["Reporting_Airline", "Month", "dep_hour"]:
                    m04.segment_table(df, yv, p, umbrales[k], col).to_csv(
                        REPORT / f"p14_segments_M3_{col}_test_2021.csv", index=False)
            print(f"{tag} {k}: umbral {umbrales[k]:.4f} recall {res[k]['recall']:.4f} "
                  f"precision {res[k]['precision']:.4f} alertados {res[k]['tasa_alertados']:.4f} "
                  f"costo {res[k]['costo_ponderado']:.4f}", flush=True)
        n0 = len(yv)
        res["R0"] = {"umbral": None, "n": n0, "tp": 0, "fp": 0, "fn": int(yv.sum()), "tn": int(n0 - yv.sum()),
                     "recall": 0.0, "precision": 0.0, "tasa_alertados": 0.0,
                     "costo_ponderado": COSTO_FN * float(yv.sum()) / n0, "cumple_recall_min": False}
        for k in ["R0"] + claves:
            filas.append({"particion": tag, "id": k, "modelo": m04.NAMES[k], **res[k]})
        salida[tag] = res
        if split != "valid":
            plot_confusiones(res, label, REPORT / f"p14_confusion_matrices_{tag}.png")
        del X, y, df

    plot_costo(curvas, umbrales, REPORT / "p14_costo_vs_recall_valid_2019.png")
    cols = ["particion", "id", "modelo", "umbral", "n", "tp", "fp", "fn", "tn", "recall", "precision",
            "tasa_alertados", "costo_ponderado", "cumple_recall_min", "f1", "roc_auc", "pr_auc"]
    pd.DataFrame(filas).reindex(columns=cols).to_csv(REPORT / "p14_umbral_metricas.csv", index=False)
    resumen = {
        "criterio": {"costo_fn": COSTO_FN, "costo_fp": COSTO_FP, "recall_min": RECALL_MIN,
                     "seleccion": "validación 2019; mínimo (3*FN+FP)/N con recall >= 0,60; umbral congelado",
                     "fuente": "1-data-administrator/docs/09_contratos_analiticos.md (revisión 1.2)"},
        "umbrales": umbrales,
        "veredicto_2021": {k: salida["test_2021"][k]["cumple_recall_min"] for k in claves},
        "fecha_utc": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
        "duracion_s": round(time.time() - t0),
    }
    (REPORT / "p14_umbral.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False, default=float),
                                            encoding="utf8")
    print(json.dumps(resumen, indent=2, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
