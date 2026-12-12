# Análisis predictivo del proyecto de vuelos BTS

**Grupo 3 · Luis Monterroso, Data Analyst 2 (predictivo) · 12 de diciembre de 2026.**

## Alcance y responsabilidad

El rol prepara las variables, entrena y compara tres modelos de clasificación, reporta sus métricas y matrices de confusión y elige el mejor. Trabaja sobre la población R del [contrato v1.1](../1-data-administrator/docs/08_poblaciones_kpis_variables.md) con horario programado completo: **65.347.019 vuelos** de enero de 2011 a diciembre de 2021, tomados del paquete de consumo de Data Engineering (`datos/predictivo/`, 132 Parquet verificados con SHA-256).

## 1. Business Understanding

**Pregunta:** ¿se puede anticipar, solo con la programación del vuelo, si llegará con 15 minutos o más de retraso?

La respuesta apoya una decisión del [Business Understanding](../1-data-administrator/docs/01_business_understanding.md): priorizar qué vuelos revisar el día del vuelo, antes de la salida programada. Por eso el modelo solo puede usar información conocida antes de la salida.

- **Tarea analítica:** clasificación binaria de `ArrDel15` (1 = retraso de llegada ≥ 15 min).
- **Unidad de análisis:** vuelo doméstico de la población R.
- **Referencias de comparación:** R0, que siempre predice "a tiempo", y R1, la tasa histórica de retraso por aeropuerto de origen y hora.
- **Criterio de aceptación (P14, fijado por el Data Administrator):** detectar al menos el 60 % de los retrasos de 2021, con un costo de 3 por retraso omitido y de 1 por falsa alerta ([09](../1-data-administrator/docs/09_contratos_analiticos.md#criterio-operativo-p14)).

## 2. Data Understanding

Los datos son el BTS On-Time Reporting Carrier 2011–2021: 66.794.677 registros en 132 meses. El rol descargó y verificó los 132 zips de forma independiente ([manifest_on_time.csv](resultados/manifest_on_time.csv), [validation_by_year.csv](resultados/validation_by_year.csv)). Los conteos coinciden con los de Data Engineering.

Hallazgos que condicionaron el modelado:
- **Clases desbalanceadas.** El 18,2 % de las llegadas de R se retrasa. Un modelo que siempre dice "a tiempo" acierta el 83 %, así que la exactitud no sirve como métrica.
- **Riesgo de fuga de información.** Muchas columnas solo existen después del vuelo: `DepDelay`, `TaxiOut`, `WheelsOn`, `ArrTime`, `AirTime`, las causas de retraso y los datos de retorno a puerta. Con ellas el modelo parecería casi perfecto, pero no serviría para anticipar nada.
- **Cambio de régimen en 2020.** La tasa de retraso cae al 9,8 % por la pandemia, frente al 19,1 % de 2019 y el 17,2 % de 2021.

## 3. Data Preparation

La población se toma con las banderas del contrato (`elegible_R` y `horario_programado_completo`), sin reconstruir filtros. La especificación completa está en [especificacion_datos_modelado.md](docs/especificacion_datos_modelado.md).

Se construyeron 18 predictores, todos conocidos antes de la salida ([03_build_features.py](scripts/03_build_features.py)):

| Grupo | Variables |
|---|---|
| Calendario | mes, día del mes, día de la semana, semana del año, días al feriado federal más cercano |
| Horario programado | hora de salida, hora de llegada, duración programada |
| Ruta | aerolínea, origen, destino, ruta, distancia |
| Congestión programada | vuelos programados en el origen y en el destino en esa hora, y en el origen ese día |
| Rotación del avión | número de tramo del avión en el día y total de tramos del día |

La congestión y la rotación se calculan sobre la población B con horario completo, incluidos los cancelados, porque la programación se conoce de antemano. Las variables categóricas de alta cardinalidad (aerolínea, aeropuertos, ruta) se codifican con *target encoding* con validación cruzada interna, ajustado solo con datos de entrenamiento.

## 4. Modeling

**Partición temporal.** Se entrena con el pasado y se evalúa con el futuro, como ocurriría en operación:

| Partición | Años | Vuelos | % con retraso |
|---|---|---|---|
| Entrenamiento | 2011–2018 | 3.200.000 (muestra de 400 mil por año) | 18,9 % |
| Validación | 2019 | 600.000 (muestra) | 19,1 % |
| Prueba | 2021 | 5.878.219 (año completo) | 17,2 % |
| Robustez | 2020 | 4.399.575 (año completo) | 9,8 % |

**Modelos.** Se compararon tres candidatos con las dos referencias: M1, regresión logística; M2, Random Forest; M3, Gradient Boosting (HistGradientBoosting). Los hiperparámetros se eligieron en 2019 por máxima PR-AUC. Las clases se balancearon con pesos. La semilla, las versiones y todas las métricas quedan en [experiment.json](resultados/experiment.json).

## 5. Evaluation

**Resultados en la prueba de 2021** (año completo, umbral de máximo F1):

| Modelo | ROC-AUC | PR-AUC | F1 | Precisión | Recall |
|---|---|---|---|---|---|
| R1 Regla histórica | 0,612 | 0,237 | 0,325 | 0,213 | 0,685 |
| M1 Regresión logística | 0,637 | 0,259 | 0,339 | 0,240 | 0,580 |
| M2 Random Forest | 0,653 | 0,292 | 0,347 | 0,248 | 0,576 |
| **M3 Gradient Boosting** | **0,656** | 0,290 | **0,351** | **0,260** | 0,538 |

**Modelo elegido: M3.** Es el mejor en validación (PR-AUC 0,312 frente a 0,305 de Random Forest). En prueba empata con Random Forest en PR-AUC y lo supera en las demás métricas. Es el que mejor resiste 2020 (ROC-AUC 0,607) y pesa 0,8 MB, frente a 49 MB de Random Forest.

**Matriz de confusión de M3 en 2021:**

| | Predice a tiempo | Predice retraso |
|---|---|---|
| Llegó a tiempo | 3.320.058 | 1.547.829 |
| Llegó con retraso | 466.564 | 543.768 |

Detecta el 54 % de los retrasos. De los vuelos que marca, el 26 % se retrasa, frente al 17,2 % de la tasa base.

**Criterio de negocio P14.** El umbral se eligió en 2019 y se aplicó sin cambios a 2021 ([script 06](scripts/06_umbral_p14.py)):

| Modelo | Recall 2021 | Precisión | Vuelos alertados | Costo (3·FN+FP)/N |
|---|---|---|---|---|
| R0 Siempre a tiempo | 0,0 % | — | 0,0 % | 0,516 |
| R1 Regla histórica | 57,7 % | 22,5 % | 44,0 % | 0,559 |
| M1 Regresión logística | 57,3 % | 24,1 % | 41,0 % | 0,531 |
| M2 Random Forest | 54,5 % | 25,4 % | 36,9 % | 0,510 |
| **M3 Gradient Boosting** | 52,1 % | 26,4 % | 34,0 % | **0,497** |

**Ningún modelo cumple el mínimo de 60 % en 2021.** En 2019 el umbral queda justo en el 60 %; en 2021 hubo menos retrasos y el recall cae. M3 sigue siendo el de menor costo. El resultado quedó registrado en el [registro de validación](../2-bi-analyst/docs/06_registro_validacion.md) (OBS-02).

**Variables más influyentes de M3:** el número de tramo del avión en el día (retraso en cadena), la hora de salida, la distancia, la semana del año, la aerolínea y la congestión programada en el destino ([feature_importance_M3.png](resultados/feature_importance_M3.png)).

**Errores por segmento.** M3 rinde mejor en Southwest (ROC-AUC 0,70) y en verano (0,67–0,69), y peor en Alaska (0,58) y en enero (0,58). Está mal calibrado en meses de poca demora: en enero de 2021 marca el 38 % de los vuelos cuando solo se retrasó el 10 %.

**Otra verificación del rol.** Se recalcularon K01–K22 sobre el paquete de Data Engineering y coinciden con el SQL (OBS-05 del registro de validación).

## 6. Deployment

El rol entrega los modelos entrenados ([modelos/](modelos/)), los scripts reproducibles 03–06 y los resultados versionados. Los pasos para reproducirlos están en el [README del rol](README.md#reproducción). El modelo no se integró al tablero: su uso previsto es una lista diaria de vuelos priorizados por riesgo.

**Conclusiones:**
- Con información previa al vuelo, el retraso individual es predecible solo de forma moderada (ROC-AUC ≈ 0,66). La mayor parte del retraso depende de factores del mismo día: clima, congestión real y retrasos en cadena.
- El modelo sirve más para priorizar que para predecir cada vuelo. En el grupo de mayor riesgo, la precisión llega a 0,42, más del doble de la tasa base.

**Monitoreo y mantenimiento:**
- medir cada mes el recall y la tasa de alertas con los retrasos reales;
- recalibrar las probabilidades cuando cambie la tasa de retraso;
- reentrenar con 2011–2019 y 2021 para operar.

**Mejoras futuras:**
- clima por aeropuerto y hora (NOAA/METAR);
- retraso del vuelo anterior del mismo avión;
- tasas móviles de 7 y 30 días por ruta y aeropuerto;
- recalibración isotónica o de Platt;
- más datos e iteraciones, o probar LightGBM o XGBoost.
