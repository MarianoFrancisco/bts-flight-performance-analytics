# Evaluación de resultados

## Integridad e indicadores

El procesamiento conserva 66.794.677 registros en RAW, staging, curado y hechos. La conciliación mensual mantiene B=66.794.655, R=65.347.021 y S=65.502.198. Las uniones dimensionales conservan la cardinalidad y los controles globales de clase error registran resultados conformes.

Los valores históricos son K03=81,83 % sobre R, K05=1,93 % sobre B, K06=0,23 % sobre B, K08=12,19 minutos y K11=38 minutos. El registro BI documenta 38 controles SQL con diferencia cero y 18 casos de prueba aprobados. K11 utiliza medianas precalculadas y el mapa aplica un umbral de volumen.

## Resultados por objetivo

| Objetivo | Resultado |
| --- | --- |
| O1. Aerolíneas | Comparación de puntualidad, volumen y severidad mediante rankings y series por compañía |
| O2. Aeropuertos y rutas | Rankings por origen, destino y ruta dirigida con mínimo de volumen |
| O3. Tiempo | Estacionalidad mensual, perfil horario y comparación de periodos |
| O4. Cancelaciones y desvíos | Tasas sobre B, cantidades por segmento y motivos de cancelación |
| Predicción | Comparación de tres clasificadores y dos referencias mediante prueba temporal |

## Diseño de la prueba predictiva

La población con llegada evaluable y horario programado completo contiene 65.347.019 vuelos. Se entrena con 3,2 millones de observaciones de 2011–2018, se valida con 600.000 de 2019, se prueba sobre 5.878.219 vuelos de 2021 y se contrasta robustez con 2020. El preprocesamiento se ajusta exclusivamente sobre entrenamiento.

## Comparación de modelos

Métricas en 2021 con umbral elegido por máximo F1 en validación:

| Modelo | ROC-AUC | PR-AUC | F1 | Recall |
| --- | --- | --- | --- | --- |
| M1 | 0.637 | 0.259 | 0.339 | 58.01 % |
| M2 | 0.653 | 0.292 | 0.347 | 57.56 % |
| M3 | 0.656 | 0.290 | 0.351 | 53.82 % |

M3 Gradient Boosting se selecciona por su PR-AUC de validación 2019: 0,312, frente a 0,305 de Random Forest. R0 predice siempre llegada puntual; R1 utiliza la tasa histórica por aeropuerto de origen y hora.

## Umbral operativo P14

La referencia de negocio es recall ≥60 %. En validación 2019 se minimiza (3·FN+FP)/N entre umbrales que alcanzan esa referencia y se congela el resultado para aplicarlo a 2021 y 2020.

| Modelo | Recall 2021 | Precisión 2021 | Costo ponderado |
| --- | --- | --- | --- |
| R0 | 0.00 % | 0.00 % | 0.516 |
| R1 | 57.67 % | 22.52 % | 0.559 |
| M1 | 57.31 % | 24.06 % | 0.531 |
| M2 | 54.48 % | 25.40 % | 0.510 |
| M3 | 52.14 % | 26.35 % | 0.497 |

M3 utiliza el umbral 0,5126506232. Su matriz es VN=3.395.721, FP=1.472.166, FN=483.554 y VP=526.778. El recall observado es 52,14 %, la precisión 26,35 % y el costo ponderado 0,49723. El modelo ordena riesgo con una capacidad discriminativa moderada; las probabilidades presentan variaciones por segmento y régimen de operación.

Las [matrices y sus fórmulas](02_matrices_confusion_validadas.md), las [métricas CSV](predictivo/resultados/) y los [casos BI](validacion_bi/07_ejecucion_tc.md) contienen el detalle de los resultados. Las [líneas de evolución](03_mejoras_futuras.md) contemplan calibración, nuevas variables y automatización.
