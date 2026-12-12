"""
01 - Extracción BTS On-Time Performance (2011-2021) -> Parquet.

Lee cada zip mensual de <datos>/bts_on_time_2011_2021/ sin descomprimirlo a disco,
conserva solo las columnas seleccionadas, fija tipos y escribe un Parquet por mes en
<datos>/parquet/on_time/year=YYYY/YYYY_MM.parquet. Genera un manifiesto con conteos
y hash SHA-256 de cada zip (linaje / control de calidad). Es idempotente: salta meses
ya convertidos salvo que se pase --force. La carpeta <datos> se define en config.py.

Uso:
    python scripts/01_extract_to_parquet.py [--force]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from config import DATOS, MANIFEST, RAW_DIR, YEARS
from config import PARQUET as OUT_DIR

# Columnas seleccionadas (de 110) y su tipo destino.
# Las horas hhmm (CRSDepTime, DepTime, ...) se guardan como int16: 0910 -> 910.
S, I8, I16, I32, F32 = pa.string(), pa.int8(), pa.int16(), pa.int32(), pa.float32()
COLUMNS: dict[str, pa.DataType] = {
    # Time Period
    "Year": I16, "Quarter": I8, "Month": I8, "DayofMonth": I8, "DayOfWeek": I8,
    "FlightDate": pa.date32(),
    # Airline
    "Reporting_Airline": S, "DOT_ID_Reporting_Airline": I32,
    "Tail_Number": S, "Flight_Number_Reporting_Airline": I16,
    # Origin and Destination
    "OriginAirportID": I32, "Origin": S, "OriginCityName": S, "OriginState": S,
    "DestAirportID": I32, "Dest": S, "DestCityName": S, "DestState": S,
    # Departure Performance
    "CRSDepTime": I16, "DepTime": I16, "DepDelay": F32, "DepDelayMinutes": F32,
    "DepDel15": F32, "DepTimeBlk": S, "TaxiOut": F32,
    # Arrival Performance
    "TaxiIn": F32, "CRSArrTime": I16, "ArrTime": I16, "ArrDelay": F32,
    "ArrDelayMinutes": F32, "ArrDel15": F32, "ArrTimeBlk": S,
    # Cancellations and Diversions
    "Cancelled": F32, "CancellationCode": S, "Diverted": F32,
    # Flight Summaries
    "CRSElapsedTime": F32, "ActualElapsedTime": F32, "AirTime": F32,
    "Distance": F32, "DistanceGroup": I8,
    # Cause of Delay
    "CarrierDelay": F32, "WeatherDelay": F32, "NASDelay": F32,
    "SecurityDelay": F32, "LateAircraftDelay": F32,
    # Gate Return Information at Origin Airport
    "FirstDepTime": I16, "TotalAddGTime": F32, "LongestAddGTime": F32,
}
FLAG_COLS = ["DepDel15", "ArrDel15", "Cancelled", "Diverted"]  # 0/1 -> int8 (nulos se mantienen)


def zip_path(year: int, month: int) -> Path:
    return RAW_DIR / f"On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{year}_{month}.zip"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_month(zpath: Path) -> tuple[pa.Table, int]:
    with zipfile.ZipFile(zpath) as zf:
        member = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
        with zf.open(member) as fh:
            table = pacsv.read_csv(
                fh,
                read_options=pacsv.ReadOptions(encoding="latin1", block_size=1 << 26),
                convert_options=pacsv.ConvertOptions(
                    include_columns=list(COLUMNS),
                    column_types=COLUMNS,
                    strings_can_be_null=True,
                ),
            )
    for col in FLAG_COLS:
        idx = table.schema.get_field_index(col)
        table = table.set_column(idx, col, table[col].cast(pa.int8()))
    return table, table.num_rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="reconvertir meses ya existentes")
    args = ap.parse_args()

    rows_out = []
    if MANIFEST.exists() and not args.force:
        with MANIFEST.open(newline="", encoding="utf8") as fh:
            rows_out = list(csv.DictReader(fh))
    done = {(r["year"], r["month"]) for r in rows_out}

    t0 = time.time()
    for year in YEARS:
        for month in range(1, 13):
            src = zip_path(year, month)
            dst = OUT_DIR / f"year={year}" / f"{year}_{month:02d}.parquet"
            if (str(year), str(month)) in done and dst.exists():
                continue
            if not src.exists():
                print(f"FALTA {src.name}", file=sys.stderr)
                return 1
            t = time.time()
            table, n = read_month(src)
            in_period = pc.and_(pc.equal(table["Year"], year), pc.equal(table["Month"], month))
            bad_period = n - (pc.sum(in_period.cast(pa.int64())).as_py() or 0)
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_suffix(".parquet.tmp")
            pq.write_table(table, tmp, compression="zstd")
            tmp.replace(dst)
            rows_out = [r for r in rows_out if (r["year"], r["month"]) != (str(year), str(month))]
            rows_out.append({
                "year": str(year), "month": str(month), "rows": n,
                "rows_wrong_period": bad_period,
                "source_zip": src.name, "source_sha256": sha256(src),
                "parquet": str(dst.relative_to(DATOS)).replace("\\", "/"),
                "parquet_mb": round(dst.stat().st_size / 1e6, 1),
                "converted_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })
            print(f"{year}-{month:02d}: {n:>7,} filas  {time.time() - t:5.1f}s", flush=True)

    rows_out.sort(key=lambda r: (int(r["year"]), int(r["month"])))
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("w", newline="", encoding="utf8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_out[0]))
        w.writeheader()
        w.writerows(rows_out)
    total = sum(int(r["rows"]) for r in rows_out)
    print(f"Listo: {len(rows_out)} meses, {total:,} filas, {time.time() - t0:.0f}s. Manifiesto: {MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
