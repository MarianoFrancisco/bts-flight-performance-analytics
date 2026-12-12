# Modelado predictivo — Data Analyst 2

**Pregunta:** ¿se puede anticipar, con la programación del vuelo, si llegará con 15 minutos o más de retraso?
**Tarea:** clasificación binaria de `ArrDel15` (1 = retraso ≥ 15 min).
**Unidad de análisis:** vuelo doméstico operado en EE. UU. de la población **R del contrato v1.1** con horario programado completo (`elegible_R` y `horario_programado_completo`): 65.347.019 vuelos. R ya excluye cancelados, desviados, claves repetidas, la clave incompleta y llegadas sin dato.
**Fuente:** paquete de consumo de Data Engineering (`datos/predictivo/`, 132 Parquet verificados con su SHA-256), construido sobre BTS On-Time Reporting Carrier 2011–2021 (66,8 M de registros).

## 1. Preparación de variables (`scripts/03_build_features.py`)

Solo se usan variables **conocidas antes de la salida**:

| Grupo | Variables |
|---|---|
| Calendario | `Month`, `DayofMonth`, `DayOfWeek`, `week`, `dias_a_feriado` (distancia al feriado federal más cercano, tope 15) |
| Horario programado | `dep_hour`, `arr_hour`, `CRSElapsedTime` |
| Ruta | `Reporting_Airline`, `Origin`, `Dest`, `route`, `Distance` |
| Congestión programada | `origin_dep_hour_n`, `dest_arr_hour_n`, `origin_day_n` (vuelos programados en el aeropuerto ese día y hora) |
| Rotación de la aeronave | `tail_leg` (n.º de tramo del avión en el día), `tail_legs_day` |

Se **excluyeron por fuga de información** las variables que solo se conocen después de la salida o la llegada: `DepDelay`, `DepDel15`, `TaxiOut`, `TaxiIn`, `WheelsOff`, `WheelsOn`, `ArrTime`, `AirTime`, `ActualElapsedTime`, las causas de retraso y la información de *gate return*. Con ellas el modelo parecería casi perfecto, pero no serviría para anticipar nada.

Las aerolíneas, los aeropuertos y las rutas tienen demasiadas categorías para codificarlas una por una. Se usa **target encoding con validación cruzada interna**, ajustado solo con los datos de entrenamiento.

La congestión programada y la rotación del avión se calculan sobre la población B con horario completo, incluidos los cancelados, porque la programación se conoce de antemano. Después se filtra la población del modelo con las banderas del contrato.

## 2. Diseño de la prueba (partición temporal)

| Partición | Años | Vuelos | % con retraso | Uso |
|---|---|---|---|---|
| Entrenamiento | 2011–2018 | 3.200.000 (400 mil por año, muestra aleatoria) | 18,9 % | Ajuste de los modelos |
| Validación | 2019 | 600.000 (muestra) | 19,1 % | Elección de hiperparámetros (máx. PR-AUC) y de los umbrales (máx. F1 y criterio P14) |
| **Prueba** | **2021** | **5.878.219 (año completo)** | **17,2 %** | Evaluación final, no se usó para ninguna decisión |
| Robustez | 2020 | 4.399.575 (año completo) | 9,8 % | Comportamiento ante el choque COVID |

Las clases están desbalanceadas, así que se usó `class_weight="balanced"`. La métrica principal es la **PR-AUC**, porque la exactitud (*accuracy*) engaña con clases desbalanceadas: decir siempre "a tiempo" acierta el 83 %.

## 3. Modelos

| Id | Modelo | Hiperparámetros evaluados (elegido en **negrita**) | Entrenamiento |
|---|---|---|---|
| R0 | Referencia: siempre "a tiempo" | — | — |
| R1 | Referencia: regla histórica (tasa de retraso por aeropuerto de origen × hora) | suavizado k=50 | 0,5 s |
| M1 | Regresión logística | **alpha=1**, alpha=10 (sin diferencia) | 22 s |
| M2 | Random Forest (150 árboles, 1 M de muestras por árbol) | max_depth 14, **20** | 137 s |
| M3 | Gradient Boosting (HistGradientBoosting) | **max_leaf_nodes=31**, 127 | 120 s |

## 4. Resultados en prueba (2021, año completo), umbral de máximo F1

| Modelo | ROC-AUC | PR-AUC | F1 | Precisión | Recall | Especificidad | Accuracy |
|---|---|---|---|---|---|---|---|
| R0 Siempre a tiempo | — | 0,172 | 0,000 | — | 0,000 | 1,000 | 0,828 |
| R1 Regla histórica | 0,612 | 0,237 | 0,325 | 0,213 | **0,685** | 0,475 | 0,511 |
| M1 Regresión logística | 0,637 | 0,259 | 0,339 | 0,240 | 0,580 | 0,618 | 0,611 |
| M2 Random Forest | 0,653 | **0,292** | 0,347 | 0,248 | 0,576 | 0,638 | 0,627 |
| **M3 Gradient Boosting** | **0,656** | 0,290 | **0,351** | **0,260** | 0,538 | **0,682** | **0,657** |

Archivos de detalle:

- Métricas: `metrics_test_2021.csv`, `metrics_valid_2019.csv`, `metrics_covid_2020.csv`
- Gráficos: `metrics_comparison_test_2021.png`, `roc_pr_test_2021.png`
- Registro de ajuste: `tuning_log.csv`

### Matrices de confusión (2021)

Están en `confusion_matrices_test_2021.png`. Para el modelo elegido (M3), con el umbral de máximo F1:

|  | Pred. a tiempo | Pred. retraso |
|---|---|---|
| **Real a tiempo** | 3.320.058 (VN) | 1.547.829 (FP) |
| **Real retraso** | 466.564 (FN) | 543.768 (VP) |

- Detecta el **54 % de los vuelos que se retrasan** (recall).
- De los vuelos que marca como riesgosos, el **26,0 % se retrasa**. Al azar sería el 17,2 %, así que es **1,5 veces mejor**.
- Marca como riesgo al 36 % de los vuelos.

## 5. Umbral operativo P14 (`scripts/06_umbral_p14.py`)

El criterio lo fijó el Data Administrator en [09_contratos_analiticos.md](../../1-data-administrator/docs/09_contratos_analiticos.md#criterio-operativo-p14) (revisión 1.2):

- detectar al menos el **60 %** de los retrasos (recall ≥ 0,60) en la prueba de 2021;
- un retraso omitido (FN) cuesta **3** y una falsa alerta (FP) cuesta **1**;
- en validación 2019 se elige el umbral que minimiza `(3·FN + FP) / N` entre los que logran recall ≥ 0,60;
- el umbral se congela y se aplica sin cambios a 2021 y 2020.

| Modelo | Umbral | Recall 2021 | Precisión | Vuelos alertados | Costo `(3·FN+FP)/N` | Recall ≥ 60 % |
|---|---|---|---|---|---|---|
| R0 Siempre a tiempo | — | 0,0 % | — | 0,0 % | 0,516 | No |
| R1 Regla histórica | 0,194 | 57,7 % | 22,5 % | 44,0 % | 0,559 | No |
| M1 Regresión logística | 0,515 | 57,3 % | 24,1 % | 41,0 % | 0,531 | No |
| M2 Random Forest | 0,499 | 54,5 % | 25,4 % | 36,9 % | 0,510 | No |
| **M3 Gradient Boosting** | 0,513 | 52,1 % | **26,4 %** | 34,0 % | **0,497** | No |

**Veredicto: ningún modelo cumple el mínimo de P14 en 2021**, y así se registra según el contrato. El umbral no se reajustó mirando la prueba.

- **En validación el umbral queda justo en el 60 %.** Con la regla 3:1, el costo mínimo sin restricción está cerca de un recall del 40 % (`p14_costo_vs_recall_valid_2019.png`). Por eso la condición del 60 % es la que fija el umbral, sin margen.
- **En 2021 el recall cae** porque ese año tuvo menos retrasos (17,2 % frente a 19,1 % en 2019) y la distribución de los puntajes se desplazó.
- **M3 tiene el menor costo ponderado en 2021.** Sigue siendo el mejor según el criterio de negocio, aunque no alcance el mínimo.
- En 2020, con el mismo umbral, el recall de M3 es 53,5 % y su costo 0,485; ahí Random Forest tiene un costo algo menor (0,478) porque alerta menos, con un recall de 48,8 %.

Detalle: `p14_umbral_metricas.csv`, `p14_umbral.json`, `p14_confusion_matrices_test_2021.png`, `p14_confusion_matrices_covid_2020.png` y `p14_segments_M3_*.csv`.

## 6. Modelo elegido: **M3 — Gradient Boosting (HistGB)**

- Es el mejor en validación 2019 (PR-AUC 0,312 frente a 0,305 de Random Forest), que es donde se decide.
- En la prueba de 2021 empata con Random Forest en PR-AUC (0,290 frente a 0,292) y es mejor en ROC-AUC, F1, precisión, especificidad y costo P14.
- Supera a la regla histórica en +0,044 de ROC-AUC y +0,054 de PR-AUC, y a la regresión logística en +0,019 y +0,031.
- Es el que mejor resiste 2020: ROC-AUC 0,607 frente a 0,592 de RF y 0,581 de la regresión logística.
- Es liviano (0,8 MB) y predice un millón de vuelos en unos 7 s. Random Forest pesa 49 MB, aun comprimido.
- Si el negocio necesita explicar cada predicción, la **regresión logística** es la alternativa interpretable, a costa de unos 0,03 puntos de PR-AUC.

**Variables más influyentes** (importancia por permutación, `feature_importance_M3.png`):

1. `tail_leg`: cuantos más tramos lleva el avión en el día, más retraso acumula. Es el efecto de propagación (*late aircraft*).
2. Hora de salida.
3. Distancia y duración programada.
4. Semana del año.
5. Aerolínea.
6. Congestión de llegadas en el destino.

**Sensibilidad** (`ablation_tail_features.csv`): `tail_leg` supone que la matrícula asignada al vuelo se conoce de antemano. Sin las dos variables de rotación, M3 baja a ROC-AUC 0,651 y PR-AUC 0,284 en 2021. La pérdida es pequeña y la conclusión (predictibilidad moderada) no depende de ese supuesto.

## 7. Errores por segmento (M3, 2021)

Las tablas están en `segments_M3_*.csv` (umbral de máximo F1) y `p14_segments_M3_*.csv` (umbral P14).

- **Por aerolínea:** el modelo rinde mejor en Southwest (WN), con ROC-AUC 0,70, y peor en Alaska (AS), con 0,58, y Endeavor (9E), con 0,60.
- **Por mes:** rinde mejor en verano (jun–ago, ROC-AUC 0,67–0,69) y peor en enero (0,58).
- **Problema de calibración:** el modelo se entrenó con una tasa de retraso de 19 %. En meses de baja demora de 2021 predice demasiados retrasos: en enero marca el 38 % de los vuelos cuando solo se retrasó el 10 %. En 2020 la caída de demanda empeora todo: ROC-AUC 0,61 y PR-AUC 0,14.

## 8. Conclusiones y limitaciones

- Con información disponible antes del vuelo, el retraso individual es **predecible solo de forma moderada**: ROC-AUC alrededor de 0,66. La mayor parte del retraso viene de factores del mismo día, como el clima, la congestión real del sistema aéreo (NAS) y los retrasos en cadena, que la programación no contiene.
- El modelo sirve más para **priorizar riesgo** (ordenar vuelos, rutas y franjas horarias) que para predecir con certeza cada vuelo. Según la curva precisión-recall, entre los vuelos de mayor riesgo (los que suman el 10 % de los retrasos) la precisión es 0,42, más del doble de la tasa base de 0,17.
- Con el criterio de negocio P14 (recall ≥ 60 % y costo 3:1), **ningún modelo alcanza el mínimo en 2021**. M3 es el de menor costo, pero detecta el 52 % de los retrasos.
- El desempeño se degrada cuando cambia el régimen de operación (2020). Hace falta monitorear la deriva y reentrenar.
- Cambiar la muestra de entrenamiento mueve las métricas en el tercer decimal: con la población anterior, que tenía 4 filas de más, M3 daba ROC-AUC 0,659 y PR-AUC 0,298.

## 9. Mejoras futuras

1. **Datos climatológicos** (NOAA, METAR) por aeropuerto y hora. El enunciado los menciona y es la mejora con más impacto esperado.
2. **Retraso del vuelo anterior del mismo avión**, disponible minutos antes de la salida. Para un modelo de corto plazo es la señal más fuerte.
3. Variables históricas móviles: tasa de retraso de los últimos 7 y 30 días por ruta y aeropuerto.
4. **Recalibrar las probabilidades** (Platt o isotónica) con datos recientes, para que el umbral P14 no pierda recall cuando cambia la tasa de retrasos.
5. Entrenar con más datos y más iteraciones: HistGB llegó al tope de 600 iteraciones sin detenerse. Probar LightGBM o XGBoost.
6. Reentrenar con 2011–2019 más 2021 para operar, y monitorear la deriva mensualmente.

## 10. Reproducibilidad

Los pasos para reproducir todo están en el [README de la carpeta](../README.md#reproducción).

- Semilla: 42.
- Versiones, hiperparámetros, umbrales y todas las métricas quedan en `experiment.json` y `p14_umbral.json`.
- Población y conteos por año: `features_meta.json` (suma 65.347.019, igual al control de Data Engineering).
- Los modelos entrenados están en [`../modelos/`](../modelos/).
- Linaje de los datos crudos (scripts 00–02, verificación independiente): `manifest_on_time.csv` (filas y SHA-256 de cada zip mensual) y `validation_by_year.csv` (controles por año).
