"""
Rutas comunes de los scripts del Data Analyst predictivo.

Los datos no se versionan. Por defecto se buscan en `4-data-analyst-predictivo/datos/`
(ignorada por git). Para usar otra carpeta, definir la variable de entorno PRED_DATOS:

    PowerShell:  $env:PRED_DATOS = "D:\\ruta\\a\\datos"
    bash:        export PRED_DATOS=/ruta/a/datos

Estructura esperada dentro de esa carpeta (la crean los scripts 00, 01 y 03):

    bts_on_time_2011_2021/   zips mensuales de BTS (00_download_bts.py)
    parquet/on_time/         Parquet por año (01_extract_to_parquet.py)
    etl_mariano/consumo/     paquete de consumo de Data Engineering (Data_Engineering_Datos_Consumo.zip);
                             03_build_features.py lee datos/predictivo/ con las banderas del contrato v1.1
    model/                   variables y particiones del modelo (03_build_features.py)
    Airline_Delay_Cause.csv  opcional: resumen BTS para la conciliación del script 02

Para leer el paquete de Data Engineering desde otra ruta, definir PRED_ETL con la carpeta
`datos/predictivo` del paquete.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATOS = Path(os.environ.get("PRED_DATOS", ROOT / "datos")).resolve()

RAW_DIR = DATOS / "bts_on_time_2011_2021"
PARQUET = DATOS / "parquet" / "on_time"
MANIFEST = DATOS / "parquet" / "manifest_on_time.csv"
VALIDATION = DATOS / "parquet" / "validation_by_year.csv"
DELAY_CAUSE = DATOS / "Airline_Delay_Cause.csv"
MODEL_DATA = DATOS / "model"
ETL_PREDICTIVO = Path(os.environ.get("PRED_ETL", DATOS / "etl_mariano" / "consumo" / "datos" / "predictivo")).resolve()

SMOKE = os.environ.get("SMOKE") == "1"  # prueba rápida con muestras pequeñas
MODELOS = ROOT / ("modelos_smoke" if SMOKE else "modelos")
RESULTADOS = ROOT / ("resultados_smoke" if SMOKE else "resultados")

YEARS = range(2011, 2022)
