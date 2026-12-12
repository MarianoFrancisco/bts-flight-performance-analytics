# Síntesis para la presentación del Data Analyst predictivo

Cuatro láminas, unos 3 minutos dentro de la presentación del grupo (10–15 min).

## Lámina 1. Pregunta y diseño

**Mensaje:** se predice el retraso de llegada solo con lo que se sabe antes de que el vuelo salga.

**Contenido:**
- Clasificación de `ArrDel15` sobre 65.347.019 vuelos de R (contrato v1.1).
- 18 predictores: calendario, horario programado, ruta, congestión programada y rotación del avión.
- Variables excluidas por fuga: retraso de salida, rodaje, horas reales, causas.
- Partición temporal: entrenamiento 2011–2018, validación 2019, prueba 2021 (año completo) y robustez 2020.

## Lámina 2. Comparación de modelos

**Mensaje:** el Gradient Boosting (M3) es el mejor, pero la mejora sobre la regla histórica es moderada.

**Contenido:** tabla de prueba 2021 (ROC-AUC / PR-AUC / F1):
- R1 regla histórica: 0,612 / 0,237 / 0,325
- M1 regresión logística: 0,637 / 0,259 / 0,339
- M2 Random Forest: 0,653 / 0,292 / 0,347
- M3 Gradient Boosting: 0,656 / 0,290 / 0,351

Gráfico: [metrics_comparison_test_2021.png](../../../3.2-data-understanding/eda/notebooks/EDA_descriptivo_Grupo3.ipynb).

## Lámina 3. Matriz de confusión y criterio de negocio

**Mensaje:** M3 detecta poco más de la mitad de los retrasos y no alcanza el mínimo de 60 % que pidió el negocio.

**Contenido:**
- Matriz de M3 en 2021: [p14_confusion_matrices_test_2021.png](../../../3.2-data-understanding/eda/notebooks/EDA_descriptivo_Grupo3.ipynb).
- Con el umbral P14 elegido en 2019: recall 52,1 %, precisión 26,4 %, 34 % de vuelos alertados, menor costo ponderado (0,497).
- Ningún modelo llega al 60 % en 2021; se informa como incumplimiento, sin reajustar el umbral con la prueba.

## Lámina 4. Qué explica el retraso y qué sigue

**Mensaje:** el retraso se propaga a lo largo del día; para predecirlo mejor hacen falta datos del mismo día.

**Contenido:**
- Variables más influyentes: tramo del avión en el día, hora de salida, distancia, semana del año ([feature_importance_M3.png](../../../3.2-data-understanding/eda/notebooks/EDA_descriptivo_Grupo3.ipynb)).
- En 2020 el desempeño cae (ROC-AUC 0,607): hay que monitorear la deriva y recalibrar.
- Mejoras: clima por aeropuerto y hora, retraso del vuelo anterior del mismo avión, recalibración.

## Evidencia para la defensa

| Pregunta probable | Dónde está |
| --- | --- |
| ¿Por qué no usar la exactitud? | Siempre "a tiempo" acierta el 83 %: [resultados §2](../resultados/README.md#2-diseño-de-la-prueba-partición-temporal) |
| ¿Cómo se evitó la fuga? | [especificacion_datos_modelado.md](especificacion_datos_modelado.md) y [resultados §1](../resultados/README.md#1-preparación-de-variables-scripts03_build_featurespy) |
| ¿Por qué M3 y no Random Forest? | Mejor en validación, más liviano y más robusto en 2020: [resultados §6](../resultados/README.md#6-modelo-elegido-m3--gradient-boosting-histgb) |
| ¿Y si no se conoce el avión de antemano? | Sin rotación, ROC-AUC 0,651: [ablation_tail_features.csv](../resultados/ablation_tail_features.csv) |
| ¿Cómo se reproduce? | [README del rol](../README.md#reproducción) |
