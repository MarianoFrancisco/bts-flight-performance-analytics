#!/usr/bin/env python3
"""
ETL BTS On-Time Performance — Grupo 3 (2011–2021)
Proyecto Integrador CRISP-DM, Análisis de Datos (USAC)

Descarga (o lee de una carpeta local) los archivos mensuales "Reporting Carrier
On-Time Performance" de BTS, los limpia con las mismas reglas aplicadas a 2016 y
los publica como Parquet particionado por año/mes, más un agregado mensual
aerolínea × aeropuerto (equivalente a la tabla OT_DelayCause1 de TranStats).

Requisitos:  pip install duckdb requests

Uso:
  # 1) Descargar de BTS (cuando TranStats esté en línea) y limpiar
  python etl_bts_2011_2021.py --desde 2011 --hasta 2021 --out ./datos

  # 2) Usar CSV/ZIP que ya tengan (Drive del curso, Kaggle, Hugging Face, etc.)
  python etl_bts_2011_2021.py --local-dir ./mis_csv --out ./datos

  # 3) Solo descargar, sin limpiar
  python etl_bts_2011_2021.py --solo-descarga --out ./datos

Salidas en --out:
  raw/                               ZIP originales de BTS (modo descarga)
  clean/year=YYYY/month=M/*.parquet  vuelos limpios (1 fila = 1 vuelo)
  delay_cause_monthly.csv            agregado mensual aerolínea × aeropuerto de llegada (como BTS)
  bitacora_calidad.csv               filas leídas, corruptas, con clave duplicada y finales por archivo
"""
import argparse, csv, re, sys, tempfile, time, zipfile
from pathlib import Path

import duckdb

BTS_URL = ("https://transtats.bts.gov/PREZIP/"
           "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{y}_{m}.zip")

# nombre canónico -> alias normalizados (minúsculas, sin _ ni espacios)
# Cubre: encabezados actuales de BTS PREZIP, formato antiguo (final_data.csv 2016)
# y formato snake_case de espejos tipo Kaggle (flight_data_2024.csv).
ALIASES = {
    "fl_date": ["fldate", "flightdate"],
    "year": ["year"], "quarter": ["quarter"], "month": ["month"],
    "day_of_month": ["dayofmonth"], "day_of_week": ["dayofweek"],
    "carrier_code": ["uniquecarrier", "reportingairline", "opuniquecarrier", "opcarrier"],
    "airline_id": ["airlineid", "dotidreportingairline", "opcarrierairlineid"],
    "tail_num": ["tailnum", "tailnumber"],
    "flight_number": ["flnum", "flightnumberreportingairline", "opcarrierflnum"],
    "origin_airport_id": ["originairportid"], "origin": ["origin"],
    "origin_city_name": ["origincityname"], "origin_state": ["originstateabr", "originstate"],
    "origin_state_name": ["originstatenm", "originstatename"],
    "dest_airport_id": ["destairportid"], "dest": ["dest"],
    "dest_city_name": ["destcityname"], "dest_state": ["deststateabr", "deststate"],
    "dest_state_name": ["deststatenm", "deststatename"],
    "crs_dep_time": ["crsdeptime"], "dep_time": ["deptime"], "dep_delay": ["depdelay"],
    "dep_del15": ["depdel15"], "dep_time_blk": ["deptimeblk"], "taxi_out": ["taxiout"],
    "wheels_off": ["wheelsoff"], "wheels_on": ["wheelson"], "taxi_in": ["taxiin"],
    "crs_arr_time": ["crsarrtime"], "arr_time": ["arrtime"], "arr_delay": ["arrdelay"],
    "arr_del15": ["arrdel15"], "arr_time_blk": ["arrtimeblk"],
    "cancelled": ["cancelled"], "cancellation_code": ["cancellationcode"], "diverted": ["diverted"],
    "crs_elapsed_time": ["crselapsedtime"], "actual_elapsed_time": ["actualelapsedtime"],
    "air_time": ["airtime"], "distance": ["distance"], "distance_group": ["distancegroup"],
    "carrier_delay": ["carrierdelay"], "weather_delay": ["weatherdelay"], "nas_delay": ["nasdelay"],
    "security_delay": ["securitydelay"], "late_aircraft_delay": ["lateaircraftdelay"],
    "first_dep_time": ["firstdeptime"], "total_add_gtime": ["totaladdgtime"],
    "longest_add_gtime": ["longestaddgtime"],
}
TEXT = {"carrier_code", "tail_num", "origin", "origin_city_name", "origin_state", "origin_state_name",
        "dest", "dest_city_name", "dest_state", "dest_state_name", "dep_time_blk", "arr_time_blk",
        "cancellation_code"}


def norm(c): return re.sub(r"[^a-z0-9]", "", c.lower())


def feriados(y):
    """Feriados federales de EE. UU. (fecha observada) para el año y."""
    import datetime as dt
    def nth(month, weekday, n):  # n-ésimo weekday (0=lun) del mes; n=-1 último
        if n > 0:
            d = dt.date(y, month, 1); d += dt.timedelta((weekday - d.weekday()) % 7)
            return d + dt.timedelta(weeks=n - 1)
        d = dt.date(y, month + 1, 1) - dt.timedelta(1) if month < 12 else dt.date(y, 12, 31)
        return d - dt.timedelta((d.weekday() - weekday) % 7)
    def obs(d):
        return d - dt.timedelta(1) if d.weekday() == 5 else d + dt.timedelta(1) if d.weekday() == 6 else d
    fs = [obs(dt.date(y, 1, 1)), nth(1, 0, 3), nth(2, 0, 3), nth(5, 0, -1), obs(dt.date(y, 7, 4)),
          nth(9, 0, 1), nth(10, 0, 2), obs(dt.date(y, 11, 11)), nth(11, 3, 4), obs(dt.date(y, 12, 25))]
    if y >= 2021: fs.append(obs(dt.date(y, 6, 19)))  # Juneteenth
    return [f.isoformat() for f in fs]


def descargar(desde, hasta, raw_dir):
    import requests
    raw_dir.mkdir(parents=True, exist_ok=True)
    s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (proyecto academico CRISP-DM)"
    for y in range(desde, hasta + 1):
        for m in range(1, 13):
            dst = raw_dir / f"bts_{y}_{m:02d}.zip"
            if dst.exists() and zipfile.is_zipfile(dst):
                continue
            url = BTS_URL.format(y=y, m=m)
            for intento in range(1, 6):
                try:
                    r = s.get(url, stream=True, timeout=120, verify=True)
                    r.raise_for_status()
                    tmp = dst.with_suffix(".part")
                    with open(tmp, "wb") as f:
                        for chunk in r.iter_content(1 << 20): f.write(chunk)
                    if not zipfile.is_zipfile(tmp): raise IOError("respuesta no es ZIP (¿sitio caído?)")
                    tmp.rename(dst); print(f"  ✓ {dst.name}"); break
                except Exception as e:
                    print(f"  ✗ {y}-{m:02d} intento {intento}: {e}"); time.sleep(10 * intento)
            else:
                print(f"  ! No se pudo bajar {y}-{m:02d}. Vuelve a correr el script más tarde.")


def iterar_csv(fuentes, tmpdir):
    """Devuelve rutas CSV listas para leer (extrae los ZIP a un temporal)."""
    for p in fuentes:
        if p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    if n.lower().endswith(".csv") and "dictionary" not in n.lower() and "sample" not in n.lower():
                        out = Path(tmpdir) / Path(n).name
                        z.extract(n, tmpdir); (Path(tmpdir) / n).rename(out)
                        yield p.name + ":" + n, out
                        out.unlink(missing_ok=True)
        elif p.suffix.lower() == ".csv":
            yield p.name, p


def limpiar(con, etiqueta, csv_path, clean_dir, desde, hasta):
    cols = con.execute(f"SELECT * FROM read_csv('{csv_path}', all_varchar=true, header=true) LIMIT 0").description
    nombres = [c[0] for c in cols]
    mapa = {}
    for canon, alias in ALIASES.items():
        for n in nombres:
            if norm(n) in alias and canon not in mapa:
                mapa[canon] = n
    faltan = [c for c in ("fl_date", "carrier_code", "flight_number", "origin", "dest", "crs_dep_time") if c not in mapa]
    if faltan:
        print(f"  ! {etiqueta}: no encontré columnas {faltan}; se omite."); return None

    def col(canon, tipo):
        if canon not in mapa: return f"NULL::{tipo} AS {canon}"
        src = f'"{mapa[canon]}"'
        if tipo == "VARCHAR": return f"nullif(trim({src}),'') AS {canon}"
        if tipo == "DATE": return f"try_cast(left(trim({src}),10) AS DATE) AS {canon}"
        return f"try_cast(try_cast({src} AS DOUBLE) AS {tipo}) AS {canon}"

    sel = ",\n  ".join(col(c, "VARCHAR" if c in TEXT else "DATE" if c == "fl_date" else "INTEGER") for c in ALIASES)
    con.execute(f"CREATE OR REPLACE TEMP TABLE stg AS SELECT {sel} FROM read_csv('{csv_path}', all_varchar=true, header=true, null_padding=true, ignore_errors=true)")
    n0 = con.execute("SELECT count(*) FROM stg").fetchone()[0]
    con.execute(f"""CREATE OR REPLACE TEMP TABLE val AS SELECT * REPLACE (coalesce(year, year(fl_date)) AS year,
         coalesce(month, month(fl_date)) AS month) FROM stg
      WHERE fl_date IS NOT NULL AND year(fl_date) BETWEEN {desde} AND {hasta}
        AND flight_number IS NOT NULL AND distance IS NOT NULL
        AND regexp_full_match(origin,'[A-Z0-9]{{3}}') AND regexp_full_match(dest,'[A-Z0-9]{{3}}')
        AND (cancellation_code IS NULL OR cancellation_code IN ('A','B','C','D'))""")
    n1 = con.execute("SELECT count(*) FROM val").fetchone()[0]
    fer = ",".join(f"DATE '{d}'" for y in range(desde, hasta + 1) for d in feriados(y))
    con.execute(f"""CREATE OR REPLACE TEMP TABLE fin AS
      SELECT *,
        coalesce(carrier_delay,0)+coalesce(weather_delay,0)+coalesce(nas_delay,0)
          +coalesce(security_delay,0)+coalesce(late_aircraft_delay,0) AS retraso_total_causas,
        CASE WHEN cancelled=1 THEN 'Cancelado' WHEN diverted=1 THEN 'Desviado'
             WHEN arr_delay IS NULL THEN 'Sin dato' WHEN arr_delay < 15 THEN 'A tiempo'
             WHEN arr_delay < 60 THEN 'Retraso leve (15-59)' WHEN arr_delay < 180 THEN 'Retraso moderado (60-179)'
             ELSE 'Retraso severo (180+)' END AS categoria_retraso,
        CASE WHEN cancelled=1 THEN 'Cancelado' WHEN diverted=1 THEN 'Desviado'
             WHEN arr_del15 IS NULL THEN 'Sin dato' WHEN arr_del15=1 THEN 'Retrasado' ELSE 'A tiempo' END AS estado_vuelo,
        CASE WHEN arr_del15=1 AND carrier_delay IS NOT NULL THEN
          CASE greatest(carrier_delay,weather_delay,nas_delay,security_delay,late_aircraft_delay)
            WHEN late_aircraft_delay THEN 'Avion tardio' WHEN carrier_delay THEN 'Aerolinea'
            WHEN nas_delay THEN 'NAS' WHEN weather_delay THEN 'Clima' ELSE 'Seguridad' END END AS causa_principal,
        weekofyear(fl_date) AS semana,
        CASE WHEN dayofweek(fl_date) IN (0,6) THEN 1 ELSE 0 END AS es_fin_de_semana,
        CASE WHEN fl_date IN ({fer}) THEN 1 ELSE 0 END AS es_feriado_us
      -- Regla de duplicados (acordada con el equipo): NO se eliminan. BTS cuenta ambos registros como vuelos
      -- distintos (desvío + reposición, cambio de avión); se marcan con clave_duplicada = 1 para documentarlos.
      FROM (SELECT *, (count(*) OVER (PARTITION BY fl_date, carrier_code, flight_number, origin, dest, crs_dep_time) > 1)::INT
                      AS clave_duplicada,
                   (arr_delay IS NULL AND cancelled = 0 AND diverted = 0)::INT AS sin_dato_llegada
            FROM val)""")
    n2 = con.execute("SELECT count(*) FROM fin").fetchone()[0]
    ndup = con.execute("SELECT count(*) FROM fin WHERE clave_duplicada = 1").fetchone()[0]
    con.execute(f"""COPY fin TO '{clean_dir}' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (year, month),
                   OVERWRITE_OR_IGNORE, FILENAME_PATTERN '{re.sub(r"[^A-Za-z0-9]", "_", etiqueta)}_{{i}}')""")
    print(f"  {etiqueta}: leídas={n0:,} corruptas/fuera_rango={n0-n1:,} filas_con_clave_duplicada={ndup:,} finales={n2:,}")
    return dict(archivo=etiqueta, leidas=n0, corruptas_o_fuera_de_rango=n0 - n1, filas_con_clave_duplicada=ndup, finales=n2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--desde", type=int, default=2011)
    ap.add_argument("--hasta", type=int, default=2021)
    ap.add_argument("--out", type=Path, default=Path("datos"))
    ap.add_argument("--local-dir", type=Path, help="carpeta con CSV/ZIP ya descargados (no descarga nada)")
    ap.add_argument("--solo-descarga", action="store_true")
    a = ap.parse_args()

    if a.local_dir:
        fuentes = sorted([*a.local_dir.glob("*.zip"), *a.local_dir.glob("*.csv")])
    else:
        print("Descargando de BTS…"); descargar(a.desde, a.hasta, a.out / "raw")
        fuentes = sorted((a.out / "raw").glob("*.zip"))
        if a.solo_descarga: return
    if not fuentes: sys.exit("No hay archivos para procesar.")

    clean = a.out / "clean"; clean.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(); con.execute("SET memory_limit='4GB'")
    bitacora = []
    with tempfile.TemporaryDirectory() as tmp:
        for etiqueta, path in iterar_csv(fuentes, tmp):
            r = limpiar(con, etiqueta, path, clean, a.desde, a.hasta)
            if r: bitacora.append(r)

    with open(a.out / "bitacora_calidad.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(bitacora[0])); w.writeheader(); w.writerows(bitacora)

    # deduplicado global (por si dos archivos traen el mismo mes) + agregado mensual
    glob = f"{clean}/**/*.parquet"
    dup = con.execute(f"""SELECT count(*) - count(DISTINCT (fl_date, carrier_code, flight_number, origin, dest, crs_dep_time))
                          FROM read_parquet('{glob}', hive_partitioning=true)""").fetchone()[0]
    if dup: print(f"  ! {dup:,} registros comparten clave de vuelo (marcados con clave_duplicada = 1; se conservan)")
    con.execute(f"""COPY (
      SELECT year, month, carrier_code AS carrier, dest AS airport, any_value(dest_city_name) AS airport_city,
        count(*) AS arr_flights, sum(arr_del15) AS arr_del15,
        sum(cancelled) AS arr_cancelled, sum(diverted) AS arr_diverted,
        sum(arr_delay) FILTER (WHERE arr_del15=1) AS arr_delay,
        sum(carrier_delay) AS carrier_delay, sum(weather_delay) AS weather_delay, sum(nas_delay) AS nas_delay,
        sum(security_delay) AS security_delay, sum(late_aircraft_delay) AS late_aircraft_delay,
        round(100.0*(count(*) - sum(cancelled) - sum(diverted) - coalesce(sum(arr_del15),0))/count(*),2) AS pct_puntualidad
      FROM read_parquet('{glob}', hive_partitioning=true) GROUP BY ALL ORDER BY ALL
    ) TO '{a.out / "delay_cause_monthly.csv"}' (HEADER)""")
    print("Cobertura (vuelos por año):")
    for y, n in con.execute(f"SELECT year, count(*) FROM read_parquet('{glob}', hive_partitioning=true) GROUP BY 1 ORDER BY 1").fetchall():
        print(f"  {y}: {n:,}")
    print(f"Listo → {a.out.resolve()}")


if __name__ == "__main__":
    main()
