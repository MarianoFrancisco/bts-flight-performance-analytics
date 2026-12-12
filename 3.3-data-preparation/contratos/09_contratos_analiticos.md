# Contratos de consumo analítico

## Contrato común

Las salidas se identifican por versión de datos, versión de reglas, período y esquema. Cada fila conserva su referencia de fuente; las transformaciones mantienen las unidades originales de minutos y millas. Las operaciones de conteo distinguen filas reportadas de operaciones cuya identidad ha sido conciliada. La [definición de B/R](08_poblaciones_kpis_variables.md) gobierna la elegibilidad; no se sustituye por un filtro informal de valores presentes.

Los formatos documentales de consumo son Parquet particionado por año/mes y vistas SQL equivalentes cuando la plataforma esté disponible. Su definición no acredita que ya exista una publicación. Los tipos físicos, ruta, orden de campos, precisión numérica y permisos se cerrarán con el esquema efectivo y sus pruebas de lectura.

## Análisis descriptivo

El [mapeo](../../3.2-data-understanding/diccionario/mapeo_descriptivo.csv) contiene los 50 campos de consumo descriptivo conocidos y `ArrDelayMinutes` como campo adicional de coherencia. Los nombres canónicos de origen permanecen disponibles para conciliación. Los derivados comunes conservan una definición única aunque la salida utilice alias documentados.

El análisis de volumen, cancelaciones y desvíos utiliza B; el de puntualidad de llegada utiliza R. Las distribuciones declaran su población y tratamiento de faltantes. La comparación temporal conserva todo 2011–2021, separa 2011–2019 de 2020–2021 cuando sea pertinente y muestra la cobertura y el tamaño de cada grupo. Las causas atribuidas no se interpretan como evidencia causal de observaciones meteorológicas.

Los resultados de consumo deben aportar conteos mensuales, numeradores, denominadores y excluidos, además de ejemplos verificables. Medias con signo, medias no negativas y severidad entre retrasados se identifican por separado. La sensibilidad a extremos puede presentarse como análisis complementario sin modificar por defecto la población principal. La suma de causas exige las cinco medidas válidas, pertenencia a R retrasada y diferencia máxima de 0,5 minutos respecto a ArrDelayMinutes; las condiciones completas se fijan en el contrato común. Los conteos y las salidas analíticas conservan la definición de población utilizada en cada cálculo.

## Análisis predictivo

La tarea es anticipar, vuelo a vuelo, un retraso de llegada de al menos 15 minutos. La etiqueta positiva es `ArrDel15 = 1`, validada en R. La población de modelado requiere `elegible_R = TRUE` y `CRSDepTime`, `CRSArrTime` y `CRSElapsedTime` presentes. Los faltantes y las operaciones no evaluables quedan fuera de la evaluación.

| Función | Contenido y condición |
| --- | --- |
| Predictores candidatos | Calendario, aerolínea, ruta dirigida, programación y distancia, sujetos a prueba de disponibilidad anterior al instante de predicción. |
| Etiqueta | ArrDel15 validada en R; los 15 minutos pertenecen a la definición del evento. |
| Validación de población | Cancelled, Diverted, medidas de llegada y banderas; se utilizan para elegibilidad, sin incorporarse como información futura a los predictores. |
| Procedencia | Identificador técnico, período, ordinal, hashes y versiones para conciliar predicciones. |
| Información posterior | Horas reales, demoras reales, rodaje, tiempos de vuelo, causas, resultados de desvíos y derivados de llegada quedan fuera de predictores anteriores a la salida. |

La entrega predictiva identifica los [48 campos seleccionados](../../3.2-data-understanding/diccionario/columnas_predictivo.csv) y los [18 predictores](../../3.5-evaluation/predictivo/docs/especificacion_datos_modelado.md#2-variables-del-modelo). El modelo predice el día del vuelo antes de la salida programada, con la programación del día ya cerrada. Los predictores de rotación requieren la matrícula asignada y conocida al emitir la alerta. Para un escenario sin esa información, el [checklist predictivo](../../3.5-evaluation/predictivo/docs/especificacion_datos_modelado.md) documenta la evaluación sin esos predictores.

Las variables de congestión y rotación se calculan sobre la programación disponible en ese momento, incluidas las operaciones programadas que después se cancelen o desvíen. Las agregaciones históricas deben excluir información futura y respetar el corte temporal de cada predicción.

El [informe predictivo](../../3.5-evaluation/predictivo/resultados/README.md) documenta entrenamiento en 2011–2018, validación en 2019, prueba principal en 2021 y robustez en 2020 por el cambio de régimen de operación. La preparación de variables filtra `elegible_R` y horario programado completo antes de construir las particiones.

La imputación, codificación, escalamiento, selección y balanceo se ajustan exclusivamente con entrenamiento. Validación y prueba conservan su distribución, sin rebalanceo. Se registran semillas, categorías nuevas, filtros, versiones y parámetros aprendidos. Las operaciones relacionadas no pueden quedar repartidas de forma que introduzcan fuga de información.

### Criterio operativo P14

**Desempeño mínimo.** Detectar al menos el **60 %** de las llegadas realmente retrasadas en la población de modelado. Se mide con `recall = VP / (VP + FN)` para `ArrDel15 = 1` en la prueba principal de 2021, sobre el resultado sin redondear.

**Costo relativo.** Omitir un retraso real (falso negativo, FN) tiene **tres veces el costo** de emitir una alerta que finalmente no se cumple (falso positivo, FP). El Data Administrator fija los pesos en 3 y 1 por vuelo como supuesto para evaluar la priorización de revisiones antes de la salida. Un retraso omitido puede quedar fuera de esa revisión anticipada, mientras que una falsa alerta genera una comprobación adicional.

**Selección y prueba.** En la validación de 2019 se elige el umbral de alerta que minimice `(3 × FN + FP) / N` entre los que logren `recall ≥ 0,60`, donde `N` es el total evaluado en la partición. La alerta se emite cuando el puntaje del modelo alcanza el umbral seleccionado. Los 15 minutos definen la etiqueta. Se congela el umbral antes de aplicarlo a 2021 y a la prueba de robustez de 2020. Si el resultado de 2021 queda por debajo del mínimo, se registra como incumplimiento de P14.

**Evidencia de cierre.** El analista predictivo documenta el umbral, el tamaño de cada partición, las matrices de confusión, el recall, la precisión, la proporción de vuelos alertados y el costo ponderado. La comparación conserva las referencias R0 y R1, los tres candidatos, las métricas F1, ROC-AUC y PR-AUC cuando apliquen, y los cortes por segmento. Las [métricas publicadas de 2021](../../3.5-evaluation/predictivo/resultados/metrics_test_2021.csv) corresponden a los umbrales elegidos por F1. Con ese umbral M3 detectó el 57,06 % de los retrasos, por debajo del 60 % requerido.

## Consumo BI

La tabla de hechos debe mantener una granularidad verificable, distinguir los dos roles de aeropuerto y evitar multiplicaciones por catálogos. Las vistas de indicadores deben exponer filtros, período, volumen, numerador, denominador y versión. El dashboard se acepta contra consultas SQL sobre la misma versión y población, incluidos casos de denominador cero, faltantes y estados no evaluables.

El [checklist de BI](../../../2-bi-analyst/docs/respuesta_checklist_bi.md) documenta el modelo estrella, los catálogos, los requisitos de Looker Studio y los mínimos de ranking. Se aceptan las definiciones de [S](08_poblaciones_kpis_variables.md#definición-de-s) y [K12–K22](../../3.6-deployment/diseno/03_kpis_y_variables.md#2-kpis-adicionales) para preparar y probar los agregados, con los ajustes registrados en la [bitácora de validación](../../3.5-evaluation/validacion_bi/06_registro_validacion.md). La aceptación requiere DDL, carga, consultas de referencia y las pruebas del dashboard. Los agregados deben conservar el detalle necesario para recalcular medianas o validar exclusiones.
