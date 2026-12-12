# Puntualidad de los vuelos comerciales en Estados Unidos, 2011–2021

## Comprensión del negocio

El producto compara el desempeño operacional de aerolíneas, aeropuertos y rutas para identificar segmentos con mayor incidencia y severidad de demora. Los cuatro objetivos son comparar puntualidad entre aerolíneas, analizar aeropuertos y rutas, describir variaciones temporales y examinar cancelaciones y desvíos.

La salida combina un dashboard histórico con una evaluación predictiva del riesgo de llegada retrasada antes de la salida del vuelo.

## Comprensión de los datos

BTS Reporting Carrier On-Time Performance proporciona 132 archivos mensuales de enero de 2011 a diciembre de 2021, con 109 campos y 66.794.677 registros. Cada operación conserva su referencia al archivo y al ordinal original.

| Población | Filas | Uso |
| --- | --- | --- |
| B | 66.794.655 | Volumen, cancelaciones y desvíos |
| R | 65.347.021 | Llegadas y puntualidad |
| S | 65.502.198 | Desempeño de salida |
| R con horario completo | 65.347.019 | Modelado predictivo |

La exploración utiliza estadística descriptiva, percentiles, correlaciones y comparaciones temporales. El retraso presenta una distribución asimétrica, por lo que se emplean medianas y percentiles junto a las medias.

## Preparación

Python lee y tipifica los archivos, evalúa los controles de calidad y genera el staging. PostgreSQL carga los datos mediante COPY y aplica las reglas de identidad, elegibilidad y transformación.

```mermaid
flowchart LR
    A[CSV mensuales BTS] --> B[Extracción y controles Python]
    B --> C[Staging PostgreSQL]
    C --> D[Curado y variables derivadas]
    D --> E[Dimensiones y hechos]
    E --> F[Agregados y vistas]
    F --> G[Exportaciones Parquet]
    F --> H[BigQuery y Looker Studio]
```

Se conservan todas las filas. Las banderas separan poblaciones y motivos de exclusión. Se construyen calendario ISO, festivos, categorías de retraso, ruta dirigida y normalización UTC. Los campos originales se mantienen para trazabilidad.

## Modelo dimensional

La constelación contiene dos tablas de hechos, nueve dimensiones y cinco agregados. `dw.fact_vuelos` representa una operación reportada; las dimensiones de aerolínea y aeropuerto conservan atributos históricos mediante SCD2. Los agregados almacenan numeradores y denominadores para calcular tasas como cociente de sumas.

El [diagrama Mermaid](../3.4-modeling/diseno_bi/modelo/modelo_estrella.mmd), el [diccionario](../3.4-modeling/diseno_bi/modelo/diccionario_modelo.csv) y el [DDL](../3.4-modeling/sql/ddl/) describen la estructura física y sus relaciones.

## Resultados

| Indicador | Resultado histórico |
| --- | --- |
| Puntualidad K03 sobre R | 81,83 % |
| Cumplimiento puntual K07 sobre B | 80,05 % |
| Cancelaciones K05 sobre B | 1,93 % |
| Desvíos K06 sobre B | 0,23 % |
| Demora media no negativa K08 | 12,19 minutos |
| Mediana entre retrasados K11 | 38 minutos |

La exploración identifica picos de demora en junio, julio y diciembre y una participación próxima al 40 % de los minutos atribuida a la llegada tardía de la aeronave anterior. Los rankings permiten comparar compañías y aeropuertos por periodo, con volumen y población explícitos.

## Predicción y evaluación

Se comparan regresión logística, Random Forest y Gradient Boosting con las referencias de llegada siempre puntual y tasa histórica por origen/hora. El entrenamiento utiliza muestras de 2011–2018; la validación, 2019; la prueba principal, 2021; y la evaluación de robustez, 2020.

M3 Gradient Boosting se selecciona por su rendimiento de validación. En 2021 alcanza ROC-AUC=0,656 y PR-AUC=0,290. Con umbral operativo P14 fijado en 2019 registra recall=52,14 %, precisión=26,35 % y costo ponderado=0,49723. La referencia de negocio es recall de 60 % y costo FN:FP=3:1.

La validación del procesamiento registra conservación de filas y conciliación de poblaciones e indicadores. El registro BI documenta 38 controles SQL con diferencia cero y 18 casos de prueba aprobados.

## Despliegue y operación

El [dashboard de Looker Studio](https://datastudio.google.com/reporting/cbbd36d6-857a-4ca6-b3c1-1fbeaeed915d) presenta resumen, aerolíneas, mapa, distribución, programado/real, rankings y causas. Las tablas y vistas de BigQuery utilizan los agregados del modelo dimensional.

El código SQL y Python permite reconstruir la base y generar las exportaciones. Los datasets y la imagen Docker se distribuyen en [Google Drive](https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing). Los procedimientos operativos incluyen recarga, comprobación de indicadores, acceso y recuperación.

La imagen PostgreSQL también está publicada en [Docker Hub: marianocamposeco/postgres](https://hub.docker.com/r/marianocamposeco/postgres).

## Conclusiones

El producto establece una base trazable para comparar desempeño operacional con poblaciones y denominadores definidos. El análisis distingue comportamiento temporal, diferencias entre segmentos y atribuciones de causa. La predicción previa a la salida ofrece una capacidad moderada para ordenar riesgo; la evaluación temporal y el seguimiento de calibración permiten valorar su evolución.

Las líneas de desarrollo incluyen observaciones meteorológicas por aeropuerto/hora, variables móviles de desempeño, propagación desde el vuelo anterior y automatización de la operación.
