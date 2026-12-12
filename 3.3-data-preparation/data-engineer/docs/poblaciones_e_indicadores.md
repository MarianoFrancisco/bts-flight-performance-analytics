# Poblaciones analíticas e indicadores

Las poblaciones vienen del contrato del Data Administrator (`1-data-administrator/docs/08_poblaciones_kpis_variables.md`: B y R en la versión 1.1; S incorporada en la revisión documental 1.2) y están materializadas como banderas en cada fila. Un registro puede tener varios motivos de exclusión a la vez; por eso los conteos de exclusión no se suman entre sí.

| Población | Bandera | Filas | Qué representa |
|---|---|---|---|
| Todas | — | 66.794.677 | Cada operación reportada en los CSV de BTS |
| **B** | `elegible_b` (`elegible_B` en el predictivo) | 66.794.655 | Operaciones con identidad conciliada: dentro del periodo, fecha y calendario válidos, clave candidata completa, estados Cancelled/Diverted válidos y distintos de 1/1, y una sola copia si hubiera duplicados exactos |
| **R** | `elegible_r` (`elegible_R` en el predictivo) | 65.347.021 | La parte de B que voló normalmente (ni cancelada ni desviada) y tiene la terna de llegada (ArrDelay, ArrDelayMinutes, ArrDel15) presente y coherente |
| S | `elegible_s` (`elegible_s_propuesta_bi` en el descriptivo; no está en el predictivo) | 65.502.198 | Salidas evaluables: B, no cancelada, con `DepDelay`, `DepDelayMinutes` y `DepDel15` presentes y coherentes (`DepDelayMinutes = max(DepDelay, 0)` y `DepDel15 = 1` si y solo si `DepDelay ≥ 15`); incluye los desviados que la cumplen. Definida por el BI y aceptada por el Data Administrator para validación técnica (revisión 1.2) |

B queda 22 filas por debajo del total: 8 con clave repetida y contenido distinto (`identidad_no_conciliada`), 1 sin `CRSDepTime` (`clave_incompleta`) y 13 marcadas a la vez como canceladas y desviadas (`estado_compuesto`). R es B menos 1.291.817 cancelados, 155.464 desviados y 353 vuelos regulares sin dato de llegada. Ninguna fila se eliminó: todas siguen en los datasets con su motivo.

Qué filtro usar depende de la pregunta. Volumen, cancelaciones y desvíos se miden sobre B. Puntualidad, retrasos y causas se miden sobre R (las causas, además, solo donde `causas_evaluables` es verdadero). La etiqueta del modelo predictivo se usa sobre R con horario programado completo.

## Cómo usar las poblaciones en la carga y en el tablero

Las tres poblaciones ya están materializadas como banderas en cada fila, así que no hace falta recalcularlas ni separar los datos en tablas por población: se filtra con la bandera (B con `elegible_b`, R con `elegible_r`, S con `elegible_s`; los nombres en cada dataset están en `datasets.md`). B se obtiene siempre con su bandera y nunca restando conteos de motivos, porque una fila puede acumular varios: hay 1.447.656 filas fuera de R, pero sus motivos suman 1.447.660 menciones, porque 4 de las 22 filas fuera de B (claves repetidas) también están canceladas o desviadas. Los agregados de BI traen las tres poblaciones listas para sumar por mes (`n_b`, `n_r`, `n_s` en `agg_ruta_mensual`), y son idénticos al detalle.

| Indicador | Numerador | Denominador |
|---|---|---|
| K01, K02 | — | N_B, N_R |
| K03, K04 | R con ArrDelay < 15 / ≥ 15 | N_R |
| K05, K06 | Cancelados / desviados dentro de B | N_B |
| K07 | R con ArrDelay < 15 | N_B |
| K08, K09 | Suma de ArrDelayMinutes / ArrDelay en R | N_R |
| K10 | Suma de ArrDelay en R retrasada | N_T |
| K12, K13 | S con DepDelay < 15 / suma de DepDelayMinutes en S | N_S |

| Conteo de control 2011–2021 | Valor |
|---|---|
| Total / B / R / S | 66.794.677 / 66.794.655 / 65.347.021 / 65.502.198 |
| Fuera de B / B fuera de R | 22 / 1.447.634 (1.291.817 cancelados, 155.464 desviados y 353 sin llegada evaluable) |
| R con horario programado completo (modelo predictivo) | 65.347.019 |

Los conteos por periodo están en `resultados/evidencias/conteos_control_poblaciones_por_periodo.csv` y concilian en los 132 meses entre el dataset descriptivo, el predictivo, el agregado de BI y PostgreSQL (`herramientas/paquete_grupo/conciliar_consumo.py`, que termina con error si falta un periodo o difiere un conteo); las mismas tres poblaciones también coinciden mes a mes entre `fact_vuelos` y `agg_ruta_mensual` (`resultados/evidencias/conciliacion_poblaciones_hechos_agregados.txt`).

El SQL de referencia, que se pidió para la carga y las pruebas del tablero, está en dos versiones con las mismas consultas:

| Archivo | Se ejecuta sobre | Contenido |
|---|---|---|
| `sql/consultas/poblaciones_y_kpis.sql` | PostgreSQL (`curado.vuelo`, `dw.fact_vuelos`, `dw.agg_ruta_mensual`) | Poblaciones globales y por periodo, motivos de exclusión y su superposición, K01–K22 como cociente de sumas con `NULLIF` (las mismas fórmulas de las vistas `publica.v_kpi_*`), K11 desde `agg_mediana` o como mediana real del detalle, K16 desde `agg_causas_mensual`, y la conciliación con la vista publicada y con el detalle |
| `sql/consultas/poblaciones_y_kpis_duckdb.sql` | Archivos Parquet del paquete de consumo (`datos/descriptivo`, `datos/predictivo`, `datos/bi`), con DuckDB y sin PostgreSQL | Las mismas consultas adaptadas a los nombres de columnas de cada dataset, con K01–K22 calculados desde el detalle y desde el agregado para comparar |

Las dos versiones se ejecutaron y concilian: K01–K22 desde los agregados son iguales a `v_kpi_global`, y en 2019 el detalle del dataset descriptivo da exactamente los mismos valores que el agregado, incluidas la mediana K11 (41 minutos) y las cuotas K16 (`resultados/evidencias/kpis_K01_K22_referencia.txt`). Usar S como población no equivale a la aceptación final de los indicadores que dependen de ella, que requiere las pruebas del tablero que registra el BI.

## Indicadores

N_B = filas de B, N_R = filas de R, N_P = R con ArrDelay < 15 y N_T = R con ArrDelay ≥ 15. Las tasas se calculan siempre como cociente de sumas y, si el denominador es cero, el resultado es nulo.

| ID | Indicador | Fórmula | 2011–2021 | Estado |
|---|---|---|---|---|
| K01 | Volumen evaluable | N_B | 66.794.655 (el total del histórico fuente, 66.794.677, es solo referencia) | Aprobado |
| K02 | Llegadas evaluables | N_R | 65.347.021 | Aprobado |
| K03 | Puntualidad de llegada | 100 × N_P / N_R | 81,83 % | Aprobado |
| K04 | Llegadas retrasadas | 100 × N_T / N_R | 18,17 % | Aprobado |
| K05 | Cancelaciones | 100 × cancelados B / N_B | 1,93 % | Aprobado |
| K06 | Desvíos | 100 × desviados B / N_B | 0,23 % | Aprobado |
| K07 | Cumplimiento sobre programados | 100 × N_P / N_B | 80,05 % | Aprobado |
| K08 | Demora media no negativa | Σ ArrDelayMinutes en R / N_R | 12,19 min | Aprobado |
| K09 | Diferencia media con signo | Σ ArrDelay en R / N_R | 4,07 min | Aprobado |
| K10 | Severidad media de retrasados | Σ ArrDelay en R retrasada / N_T | 61,14 min | Aprobado |
| K11 | Severidad mediana de retrasados | Mediana de ArrDelay en R retrasada | 38 min | Aprobado (solo en los niveles de `agg_mediana`) |
| K12 | Puntualidad de salida | S con DepDelay < 15 / N_S | 82,34 % | Aceptado para validación técnica (rev. 1.2) |
| K13 | Demora media de salida | Σ DepDelayMinutes en S / N_S | 12,04 min | Aceptado para validación técnica (rev. 1.2) |
| K14 | Llegadas anticipadas | R con ArrDelay < 0 / N_R | 62,49 % | Aceptado para validación técnica (rev. 1.2) |
| K15 | Retrasos ≥ 180 min | R con ArrDelay ≥ 180 / N_R | 0,89 % | Aceptado para validación técnica (rev. 1.2) |
| K16 | Cuota de minutos por causa | minutos de la causa / minutos de las 5 causas | Avión tardío 39,52 %, aerolínea 32,15 %, NAS 23,22 %, clima 4,96 %, seguridad 0,16 % | Aceptado para validación técnica (rev. 1.2) |
| K17 | Rodaje de salida medio | Σ TaxiOut / S con TaxiOut > 0 | 16,12 min | Aceptado para validación técnica (rev. 1.2) |
| K18 | Duración real − programada | Media en R con ambas duraciones > 0 | −4,89 min | Aceptado para validación técnica (rev. 1.2) |
| K19 | Recuperación en vuelo | Media de DepDelay − ArrDelay en R | 4,89 min | Aceptado para validación técnica (rev. 1.2) |
| K20 | Cancelaciones por motivo | Cancelados con código c / cancelados B | A 25,97 %, B 40,95 %, C 14,61 %, D 18,48 % | Aceptado para validación técnica (rev. 1.2) |
| K21 | Retornos a puerta | B con FirstDepTime / N_B | 0,60 % | Aceptado para validación técnica (rev. 1.2) |
| K22 | Minutos totales de retraso | Σ ArrDelayMinutes en R | 796.882.557 | Aceptado para validación técnica (rev. 1.2) |

K12–K22 representan salidas, causas, duración y retornos. Los nombres físicos de algunas vistas conservan el sufijo `_propuesto`. `retraso_total_causas` solo tiene valor cuando la fila está en R, ArrDelay ≥ 15, las cinco causas están presentes y no son negativas, y su suma difiere de ArrDelayMinutes en 0,5 minutos o menos; si falla cualquiera de esas condiciones queda nulo, sin completar causas con cero.
