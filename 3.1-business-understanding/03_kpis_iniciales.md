# KPIs iniciales y referencia histórica

B = programados evaluables; R = llegadas evaluables; S = salidas evaluables. Nunca sustituir un faltante por puntualidad. Las tasas agregadas se calculan como cociente de sumas.

| KPI | Definición resumida | Unidad | Referencia 2011–2021 | Objetivo |
| --- | --- | --- | --- | --- |
| K01 | COUNT de vuelos con bandera B | vuelos | 66.794.655 | O1–O4 |
| K02 | COUNT de vuelos con bandera R | vuelos | 65.347.021 | O1–O3 |
| K03 | 100 × llegadas con ArrDelay < 15 / R | % | 81,83 | O1–O3 |
| K04 | 100 × llegadas con ArrDelay ≥ 15 / R | % | 18,17 | O1–O3 |
| K05 | 100 × cancelados en B / B | % | 1,93 | O4 |
| K06 | 100 × desviados en B / B | % | 0,23 | O4 |
| K07 | 100 × llegadas puntuales de R / B | % | 80,05 | O1–O3 |
| K08 | SUM(ArrDelayMinutes en R) / R | minutos/vuelo | 12,19 | O1–O3 |
| K09 | SUM(ArrDelay en R) / R | minutos/vuelo con signo | 4,07 | O1–O3 |
| K10 | SUM(ArrDelayMinutes en retrasados de R) / retrasados de R | minutos/retrasado | 61,14 | O1–O3 |
| K11 | Mediana de ArrDelayMinutes entre retrasados de R | minutos | 38 | O1–O3 |

La meta es que los indicadores concilien con SQL y respondan las preguntas con su población visible. P14 añade la meta predictiva de recall ≥60 % en 2021, con costo FN:FP = 3:1; está evaluada y no cumplida.

K12–K22 extienden el tablero a salidas, causas, duración y retornos. El [catálogo íntegro](catalogo_kpis.csv) y el [contrato](../3.3-data-preparation/contratos/08_poblaciones_kpis_variables.md) contienen las condiciones y poblaciones exactas. Valores comprobables en [SQL y resultados](../3.5-evaluation/conciliacion/kpis_K01_K22_referencia.txt).
