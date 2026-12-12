"""
03 - Construcción de variables para el modelo predictivo (Data Analyst 2).

Tarea: clasificar si un vuelo llegará con 15 minutos o más de retraso (ArrDel15 = 1),
usando SOLO información disponible antes de la salida (programación del vuelo).

Fuente: paquete de consumo de Data Engineering (`datos/predictivo/`, 132 Parquet con las
banderas del contrato v1.1 del Data Administrator). Ruta en config.ETL_PREDICTIVO.

Unidad de análisis: población R del contrato v1.1 con horario programado completo
(elegible_R AND horario_programado_completo = 65.347.019 vuelos en 2011-2021).
R ya excluye cancelados, desviados, claves repetidas, clave incompleta y llegadas sin dato.

Variables (todas conocidas antes del vuelo):
  - Calendario: Month, DayofMonth, DayOfWeek, week, dias_a_feriado (feriados federales EE. UU.)
  - Horario programado: dep_hour, arr_hour, CRSElapsedTime
  - Ruta: Reporting_Airline, Origin, Dest, route, Distance
  - Congestión programada (calculada sobre todos los vuelos programados de la población B
    con horario completo, incluso cancelados, porque la programación se conoce de antemano):
      origin_dep_hour_n  vuelos programados saliendo de Origin en esa fecha y hora
      dest_arr_hour_n    vuelos programados llegando a Dest en esa fecha y hora
      origin_day_n       vuelos programados saliendo de Origin ese día
  - Rotación de la aeronave: tail_leg (n.º de tramo del avión en el día según horario
    programado) y tail_legs_day (tramos programados del avión ese día).
    Supuesto: la matrícula asignada se conoce el día de operación.

Excluidas por fuga de información (se conocen después de la salida o la llegada):
  DepTime, DepDelay*, DepDel15, TaxiOut/In, WheelsOff/On, ArrTime, ArrDelay*, AirTime,
  ActualElapsedTime, causas de retraso (*Delay), CancellationCode, gate return.

Particiones temporales:
  train  2011-2018  muestra aleatoria de TRAIN_PER_YEAR vuelos por año
  valid  2019       muestra de VALID_N vuelos (ajuste de hiperparámetros y umbral)
  test   2021       año completo (prueba final reservada)
  covid  2020       año completo (prueba de robustez ante choque de demanda)

Uso:
    python scripts/03_build_features.py
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
import pyarrow.dataset as ds
from pandas.tseries.holiday import USFederalHolidayCalendar

from config import ETL_PREDICTIVO as SOURCE
from config import MODEL_DATA as OUT
SEED = 42
TRAIN_YEARS = range(2011, 2019)
TRAIN_PER_YEAR = 400_000
VALID_N = 600_000
SPLITS = {"train": list(TRAIN_YEARS), "valid": [2019], "covid": [2020], "test": [2021]}

READ_COLS = ["Year", "Month", "DayofMonth", "DayOfWeek", "FlightDate", "Reporting_Airline",
             "Tail_Number", "Origin", "Dest", "CRSDepTime", "CRSArrTime", "CRSElapsedTime",
             "Distance", "Cancelled", "Diverted", "ArrDel15",
             "elegible_B", "elegible_R", "horario_programado_completo"]

FEATURES_NUM = ["Month", "DayofMonth", "DayOfWeek", "week", "dep_hour", "arr_hour",
                "CRSElapsedTime", "Distance", "dias_a_feriado", "origin_dep_hour_n",
                "dest_arr_hour_n", "origin_day_n", "tail_leg", "tail_legs_day"]
FEATURES_CAT = ["Reporting_Airline", "Origin", "Dest", "route"]
TARGET = "ArrDel15"

HOLIDAYS = USFederalHolidayCalendar().holidays(start="2010-12-01", end="2022-01-31").values.astype("datetime64[D]")


def days_to_holiday(dates: pd.Series) -> np.ndarray:
    """Distancia absoluta en días al feriado federal más cercano, truncada a 15."""
    d = dates.values.astype("datetime64[D]")
    idx = np.searchsorted(HOLIDAYS, d)
    prev = HOLIDAYS[np.clip(idx - 1, 0, len(HOLIDAYS) - 1)]
    nxt = HOLIDAYS[np.clip(idx, 0, len(HOLIDAYS) - 1)]
    dist = np.minimum(np.abs((d - prev).astype(int)), np.abs((nxt - d).astype(int)))
    return np.minimum(dist, 15).astype(np.int8)


def build_year(dset: ds.Dataset, year: int) -> pd.DataFrame:
    df = dset.to_table(columns=READ_COLS, filter=ds.field("anio") == year).to_pandas()
    df["FlightDate"] = pd.to_datetime(df["FlightDate"])
    # Base de la congestión programada: población B con horario completo (incluye cancelados)
    df = df[df.elegible_B & df.horario_programado_completo]

    df["dep_hour"] = (df.CRSDepTime // 100 % 24).astype(np.int8)
    df["arr_hour"] = (df.CRSArrTime // 100 % 24).astype(np.int8)
    df["week"] = df.FlightDate.dt.isocalendar().week.astype(np.int8)
    df["dias_a_feriado"] = days_to_holiday(df.FlightDate)
    df["route"] = df.Origin.astype(str) + "-" + df.Dest.astype(str)

    # Congestión programada (todos los vuelos programados, incluidos cancelados)
    df["origin_dep_hour_n"] = df.groupby(["FlightDate", "Origin", "dep_hour"]).Origin.transform("size").astype(np.int16)
    df["dest_arr_hour_n"] = df.groupby(["FlightDate", "Dest", "arr_hour"]).Dest.transform("size").astype(np.int16)
    df["origin_day_n"] = df.groupby(["FlightDate", "Origin"]).Origin.transform("size").astype(np.int16)

    # Rotación de la aeronave según horario programado
    df = df.sort_values(["FlightDate", "Tail_Number", "CRSDepTime"], kind="stable")
    has_tail = df.Tail_Number.notna() & (df.Tail_Number.astype(str).str.len() > 0)
    grp = df[has_tail].groupby(["FlightDate", "Tail_Number"])
    df["tail_leg"] = np.int8(0)
    df["tail_legs_day"] = np.int8(0)
    df.loc[has_tail, "tail_leg"] = (grp.cumcount() + 1).clip(upper=20).astype(np.int8)
    df.loc[has_tail, "tail_legs_day"] = grp.Origin.transform("size").clip(upper=20).astype(np.int8)

    # Población del modelo: R del contrato v1.1 (ya con horario completo por el filtro anterior)
    df = df[df.elegible_R]
    df = df[["Year", "FlightDate"] + FEATURES_NUM + FEATURES_CAT + [TARGET]].copy()
    df[TARGET] = df[TARGET].astype(np.int8)
    for c in ["CRSElapsedTime", "Distance"]:
        df[c] = df[c].astype(np.float32)
    return df.reset_index(drop=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    dset = ds.dataset(SOURCE, format="parquet", partitioning="hive")
    rng = np.random.default_rng(SEED)
    summary = {}
    t0 = time.time()
    poblacion = {}
    for split, years in SPLITS.items():
        parts = []
        for y in years:
            t = time.time()
            df = build_year(dset, y)
            n_full = len(df)
            poblacion[y] = n_full
            if split == "train":
                df = df.iloc[np.sort(rng.choice(n_full, TRAIN_PER_YEAR, replace=False))]
            elif split == "valid":
                df = df.iloc[np.sort(rng.choice(n_full, VALID_N, replace=False))]
            parts.append(df)
            print(f"{split} {y}: {n_full:,} vuelos operados -> {len(df):,} ({time.time() - t:.0f}s)", flush=True)
        out = pd.concat(parts, ignore_index=True)
        for c in FEATURES_CAT:
            out[c] = out[c].astype("string")
        out.to_parquet(OUT / f"{split}.parquet", index=False, compression="zstd")
        summary[split] = {
            "years": years, "rows": len(out),
            "positive_rate": round(float(out[TARGET].mean()), 4),
        }
    meta = {
        "fuente": "Data Engineering, paquete de consumo, datos/predictivo (contrato DA v1.1)",
        "poblacion": "elegible_R AND horario_programado_completo",
        "poblacion_por_anio": {str(k): v for k, v in sorted(poblacion.items())},
        "poblacion_total": sum(poblacion.values()),
        "target": TARGET, "features_num": FEATURES_NUM, "features_cat": FEATURES_CAT,
        "seed": SEED, "train_per_year": TRAIN_PER_YEAR, "valid_n": VALID_N, "splits": summary,
        "built_seconds": round(time.time() - t0),
    }
    (OUT / "features_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
