# Entrega del Data Analyst descriptivo

**Proyecto:** análisis de vuelos BTS, Grupo 3.
**Responsable:** Arturo Monterroso, Data Analyst descriptivo.
**Fase CRISP-DM:** Data Understanding (*Explorar los datos*); sus resultados alimentan Modeling, Evaluation y Deployment.
**Fecha:** 10 de diciembre de 2026.

El análisis exploratorio cubre enero de 2011 a diciembre de 2021 con una fuente única: BTS *Reporting Carrier On-Time Performance*, 132 archivos mensuales y **66 794 677 registros**. Los datos no se versionan en este repositorio; el script ETL los descarga y prepara.

## Contenido

| Ruta | Contenido |
| --- | --- |
| [docs/seccion_2.3_exploracion_datos.md](docs/seccion_2.3_exploracion_datos.md) | Sección 2.3 del documento CRISP-DM: preguntas, fuente, métodos, estadística descriptiva, tendencias, aeropuertos, aerolíneas, causas, correlaciones, hallazgos, limitaciones y referencias APA 7. También en `.pdf` y `.docx`. |
| [notebooks/EDA_descriptivo_Grupo3.ipynb](notebooks/EDA_descriptivo_Grupo3.ipynb) | Notebook ejecutado con todo el análisis. |
| [reportes/](reportes/) | El notebook en HTML, sin código (`_reporte`) y con código (`_con_codigo`). |
| [graficas/](graficas/) | Las 14 figuras en PNG. |
| [scripts/etl_bts_2011_2021.py](scripts/etl_bts_2011_2021.py) | Descarga de TranStats (PREZIP) y limpieza a Parquet particionado por año y mes. |
| [scripts/generar_notebook.py](scripts/generar_notebook.py) | Genera el notebook a partir de su código y de `hallazgos.json`. |
| [resultados/indicadores_contrato_K.csv](resultados/indicadores_contrato_K.csv) | K03–K11 del contrato del Data Administrator, calculados sobre 2011–2021. |
| [resultados/validacion_vs_resumen_oficial.csv](resultados/validacion_vs_resumen_oficial.csv) | Conciliación anual contra el resumen oficial de BTS (*Airline On-Time Statistics and Delay Causes*). |
| [resultados/bitacora_calidad_por_mes.csv](resultados/bitacora_calidad_por_mes.csv) | Registros leídos, descartados, con clave duplicada y finales por archivo mensual. |
| `resultados/agregado_mensual_aerolinea_aeropuerto.csv.gz` | Agregado mes × aerolínea × aeropuerto de llegada, para conciliar KPIs con BI. |

## Correspondencia con el contrato del Data Administrator

Las definiciones siguen [08_poblaciones_kpis_variables.md](../1-data-administrator/docs/08_poblaciones_kpis_variables.md):

- **B:** 66 794 677 registros. Incluye las 8 filas de las 4 claves repetidas, marcadas con `clave_duplicada = 1` y pendientes de conciliación de identidad según el contrato.
- **R:** 65 347 026 registros (`Cancelled = 0`, `Diverted = 0`, `ArrDelay` y `ArrDel15` presentes). No hay incoherencias entre `ArrDel15` y `ArrDelay >= 15`. Los 353 registros sin medida de llegada que no están cancelados ni desviados quedan fuera de R (`sin_dato_llegada = 1`).
- **La puntualidad del EDA (80.05 %) corresponde a K07**, el cumplimiento puntual sobre B y la misma definición que publica BTS. **K03, la puntualidad sobre R, es 81.83 %.** Ver [indicadores_contrato_K.csv](resultados/indicadores_contrato_K.csv).
- La severidad usada en el EDA (61.1 minutos por vuelo retrasado) corresponde a **K10**; la mediana (**K11**) es 38 minutos.
- La distribución del retraso, la hora del día, el día de la semana y las correlaciones operativas se calculan sobre R. Los minutos por causa se calculan sobre los retrasados de R con causa informada.
- Las cuotas por causa usan como denominador la suma de minutos atribuidos a las cinco causas, como pide el contrato.
- Los 51 campos de [mapeo_descriptivo.csv](../1-data-administrator/metadatos/mapeo_descriptivo.csv) cubren todo lo que usa el EDA, que emplea 24 de ellos; no se requieren columnas adicionales.

## Reproducción

```bash
pip install -r requirements.txt
python scripts/etl_bts_2011_2021.py --desde 2011 --hasta 2021 --out ./datos   # descarga ~3.2 GB y limpia
# copiar notebooks/ dentro de ./datos/EDA y ejecutar:
jupyter nbconvert --to notebook --execute --inplace datos/EDA/EDA_descriptivo_Grupo3.ipynb
```

El notebook lee `../clean/**/*.parquet`; si la base común usa otra ruta, se ajusta la variable `DATOS` en la segunda celda. DuckDB consulta los 66.8 millones de registros sin cargarlos en memoria, y la ejecución completa toma alrededor de un minuto en una laptop.

## Hallazgos principales

1. **K07 = 80.1 %** (K03 = 81.8 %), sin tendencia significativa entre 2011 y 2019 (Spearman ρ = −0.10, p = 0.80). La severidad media de los retrasados subió 24 % entre 2011 y 2019.
2. **Junio, julio y diciembre** concentran los retrasos; **enero y febrero**, las cancelaciones (3.6 veces más que en noviembre). Kruskal-Wallis entre meses: p < 0.001.
3. **Newark (25.5 %), San Francisco, LaGuardia, JFK y Boston** tienen la mayor proporción de llegadas retrasadas, con 30–48 % de los minutos atribuidos a NAS. El tamaño del aeropuerto casi no se relaciona con el retraso (ρ = 0.15).
4. **16 puntos** separan a la aerolínea más puntual de la menos puntual (Hawaiian 90.4 %, JetBlue 74.5 %); Delta fue la más puntual de las cinco grandes los 11 años.
5. **El 40 % de los minutos de retraso** se atribuye al avión que llegó tarde de su vuelo anterior. La proporción de retrasados pasa del 9 % en la madrugada al 25 % entre las 18:00 y las 19:00. El clima extremo explica el 5 %.

## Limitaciones

Desde 2018 la fuente no incluye entre 5 y 10 aerolíneas regionales que sí aparecen en el resumen oficial; 2011–2017 concilia exactamente. 2020 y 2021 son años atípicos por COVID-19. Las causas son autoreportadas y prorrateadas por BTS. Las horas están en hora local. Las relaciones descritas son asociaciones, no causalidad.
