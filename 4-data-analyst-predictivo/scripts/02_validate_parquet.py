"""
02 - Validación del Parquet On-Time (2011-2021).

Procesa un año a la vez (no cabe todo en memoria con holgura). Comprueba conteos, nulos
de columnas clave, duplicados y tasas por año, y cruza los vuelos por año contra el
resumen BTS "Airline Delay Cause" (<datos>/Airline_Delay_Cause.csv), una agregación
independiente de la misma fuente. Si ese archivo no está, omite el cruce.

Uso:
    python scripts/02_validate_parquet.py
"""
import pandas as pd
import pyarrow.dataset as ds

from config import DELAY_CAUSE, PARQUET
from config import VALIDATION as OUT

COLS = ["Month", "Reporting_Airline", "Origin", "Dest", "FlightDate", "CRSDepTime",
        "Flight_Number_Reporting_Airline", "ArrDel15", "DepDel15", "Cancelled", "Diverted",
        "ArrDelay", "Distance", "CRSElapsedTime"]
KEY = ["FlightDate", "Reporting_Airline", "Flight_Number_Reporting_Airline", "Origin", "Dest", "CRSDepTime"]

dset = ds.dataset(PARQUET, format="parquet", partitioning="hive")
rows, airlines, origins = [], set(), set()
null_counts, total = None, 0

for year in range(2011, 2022):
    df = dset.to_table(columns=COLS, filter=ds.field("year") == year).to_pandas()
    n = len(df)
    total += n
    airlines |= set(df.Reporting_Airline.unique())
    origins |= set(df.Origin.unique())
    nulls = df.isna().sum()
    null_counts = nulls if null_counts is None else null_counts + nulls
    rows.append({
        "year": year,
        "meses": df.Month.nunique(),
        "vuelos": n,
        "duplicados_clave": int(df.duplicated(KEY).sum()),
        "arrdel15_nulo_sin_cancel_ni_desvio": int((df.ArrDel15.isna() & (df.Cancelled == 0) & (df.Diverted == 0)).sum()),
        "distancia_no_positiva": int((df.Distance <= 0).sum()),
        "arr_del15_pct": round(df.ArrDel15.mean() * 100, 2),
        "dep_del15_pct": round(df.DepDel15.mean() * 100, 2),
        "cancel_pct": round(df.Cancelled.mean() * 100, 2),
        "divert_pct": round(df.Diverted.mean() * 100, 2),
        "aerolineas": df.Reporting_Airline.nunique(),
    })
    print(f"{year}: {n:,} vuelos", flush=True)
    del df

res = pd.DataFrame(rows).set_index("year")
if DELAY_CAUSE.exists():
    dc = pd.read_csv(DELAY_CAUSE, usecols=["year", "arr_flights"]).groupby("year").arr_flights.sum()
    res["delay_cause_arr_flights"] = dc.round(0).astype("Int64")
    res["dif_vs_delay_cause_pct"] = ((res.vuelos - dc) / dc * 100).round(2)

print(f"\nFilas totales: {total:,} | aerolíneas: {len(airlines)} | aeropuertos origen: {len(origins)}")
print("\nNulos (% sobre el total):")
print((null_counts / total * 100).round(3).to_string())
print("\nPor año:")
pd.set_option("display.width", 250)
print(res.to_string())
res.to_csv(OUT)
print(f"\nGuardado: {OUT}")
