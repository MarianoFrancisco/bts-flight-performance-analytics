# Resultados del modelado predictivo

Se clasifica la llegada con al menos quince minutos de retraso usando información disponible antes de la salida programada. La población contiene 65.347.019 vuelos con llegada evaluable y horario completo.

## Predictores

Las dieciocho variables representan calendario, horarios programados, ruta, distancia, congestión programada y rotación de la aeronave. Las categorías de aerolínea, origen, destino y ruta utilizan codificación ajustada con validación cruzada dentro del entrenamiento.

| Grupo | Variables |
| --- | --- |
| Calendario | Month, DayofMonth, DayOfWeek, week, dias_a_feriado |
| Programación | dep_hour, arr_hour, CRSElapsedTime |
| Ruta | Reporting_Airline, Origin, Dest, route, Distance |
| Congestión | origin_dep_hour_n, dest_arr_hour_n, origin_day_n |
| Rotación | tail_leg, tail_legs_day |

Los predictores de rotación suponen que la matrícula asignada se conoce al emitir la predicción. La ablación sin estas variables registra ROC-AUC de M3=0,651, frente a 0,656 con ellas.

## Particiones

| Partición | Periodo | Observaciones |
| --- | --- | --- |
| Entrenamiento | 2011–2018 | 3.200.000 |
| Validación | 2019 | 600.000 |
| Prueba | 2021 | 5.878.219 |
| Robustez | 2020 | 4.399.575 |

## Métricas 2021

Se comparan M1 (regresión logística), M2 (Random Forest) y M3 (Gradient Boosting). Los umbrales de esta tabla se eligen por máximo F1 en 2019.

| Modelo | ROC-AUC | PR-AUC | F1 | Recall |
| --- | --- | --- | --- | --- |
| M1 | 0.637 | 0.259 | 0.339 | 58.01 % |
| M2 | 0.653 | 0.292 | 0.347 | 57.56 % |
| M3 | 0.656 | 0.290 | 0.351 | 53.82 % |

El modelo seleccionado es M3, por su PR-AUC de validación de 0,312. En la prueba 2021 alcanza ROC-AUC=0,656 y PR-AUC=0,290.

## Criterio P14

La referencia es recall ≥60 % y costo relativo FN:FP=3:1. El umbral se selecciona en 2019 y se aplica sin cambios en las pruebas.

| Modelo | Recall 2021 | Precisión 2021 | Costo ponderado |
| --- | --- | --- | --- |
| R0 | 0.00 % | 0.00 % | 0.516 |
| R1 | 57.67 % | 22.52 % | 0.559 |
| M1 | 57.31 % | 24.06 % | 0.531 |
| M2 | 54.48 % | 25.40 % | 0.510 |
| M3 | 52.14 % | 26.35 % | 0.497 |

M3 registra recall=52,14 %, precisión=26,35 % y costo=0,49723. Su matriz operativa contiene 3.395.721 verdaderos negativos, 1.472.166 falsos positivos, 483.554 falsos negativos y 526.778 verdaderos positivos.

## Archivos de resultados

| Archivo | Contenido |
| --- | --- |
| [metrics_test_2021.csv](metrics_test_2021.csv) | Métricas y matrices con umbral F1 |
| [metrics_valid_2019.csv](metrics_valid_2019.csv) | Evaluación de validación |
| [metrics_covid_2020.csv](metrics_covid_2020.csv) | Prueba de robustez |
| [p14_umbral_metricas.csv](p14_umbral_metricas.csv) | Métricas por partición con el umbral operativo |
| [p14_umbral.json](p14_umbral.json) | Criterio y umbrales congelados |
| [experiment.json](experiment.json) | Configuración, hiperparámetros y métricas del experimento |
| [features_meta.json](features_meta.json) | Variables y conteos de población |
| [ablation_tail_features.csv](ablation_tail_features.csv) | Sensibilidad a variables de rotación |

Los scripts de [entrenamiento y evaluación](../scripts/) generan los modelos serializados, las curvas y las figuras a partir de los datos externos.
