# Comprensión del negocio

Las diferencias de puntualidad entre aerolíneas, aeropuertos, rutas y periodos necesitan una base de comparación que distinga vuelos programados, cancelados, desviados y llegadas evaluables. El producto analítico apoya la identificación de segmentos con mayor incidencia y severidad de demoras.

## Usuarios y decisiones

Los usuarios funcionales son equipos de planificación y desempeño operacional de aerolíneas y aeropuertos. El dashboard permite comparar indicadores históricos, seleccionar periodos y priorizar segmentos para su análisis. El componente predictivo estima el riesgo de que un vuelo llegue con al menos quince minutos de retraso antes de su salida programada.

## Objetivos

| Objetivo | Pregunta | Resultado analítico |
| --- | --- | --- |
| O1. Comparar aerolíneas | ¿Cómo varía la puntualidad entre compañías en periodos comparables? | Rankings, volúmenes, tasas y severidad |
| O2. Analizar aeropuertos y rutas | ¿Dónde se concentra la proporción y cantidad de retrasos? | Rankings por origen, destino y ruta dirigida |
| O3. Examinar variaciones temporales | ¿Qué patrones aparecen por mes, año y franja horaria? | Series, estacionalidad y comparación 2011–2019 frente a 2020–2021 |
| O4. Comparar cancelaciones y desvíos | ¿Cómo varían por aerolínea, aeropuerto y periodo? | Cantidades, tasas y motivos de cancelación |

## Alcance de los datos

El histórico BTS Reporting Carrier On-Time Performance cubre enero de 2011 a diciembre de 2021: 132 archivos mensuales y 66.794.677 operaciones. Las poblaciones de consumo son B=66.794.655 vuelos programados evaluables, R=65.347.021 llegadas evaluables y S=65.502.198 salidas evaluables. Todas las operaciones se conservan y la elegibilidad se representa mediante banderas.

La población predictiva es R con horario programado completo: 65.347.019 vuelos. Se entrena con muestras de 2011–2018, se valida en 2019, se prueba en 2021 y se utiliza 2020 como prueba de robustez.

## Indicadores y criterios de evaluación

| Indicador | Referencia histórica | Uso |
| --- | --- | --- |
| K03. Puntualidad sobre R | 81,83 % | Comparación de llegadas evaluables |
| K04. Llegadas retrasadas sobre R | 18,17 % | Incidencia de demora de al menos quince minutos |
| K05. Cancelaciones sobre B | 1,93 % | Continuidad operacional |
| K06. Desvíos sobre B | 0,23 % | Operaciones desviadas |
| K08. Media de demora no negativa | 12,19 minutos | Impacto medio por llegada evaluable |
| K11. Mediana entre retrasados | 38 minutos | Severidad del retraso |

Los criterios del producto son cobertura de 132 meses, trazabilidad de archivos y transformaciones, conservación de registros, indicadores con denominadores explícitos y conciliación entre las consultas SQL y el tablero. La meta predictiva P14 es recall de al menos 60 % en 2021; su umbral se elige en 2019 con costo relativo FN:FP=3:1.

Los indicadores describen el desempeño histórico. La medición de una reducción operacional requiere una intervención y observaciones posteriores.

## Arquitectura y recursos

Python procesa los archivos y PostgreSQL 17.4 ejecuta las transformaciones dentro de Docker. El modelo dimensional alimenta los datasets de consumo y los agregados publicados en BigQuery y Looker Studio. Las exportaciones Parquet se generan con el código del proyecto y se distribuyen en Google Drive.

La reconstrucción histórica utiliza archivos de origen verificados con SHA-256 y aproximadamente 130 GB de espacio de trabajo según la configuración técnica. Las credenciales se mantienen en archivos locales de configuración.

## Secuencia de trabajo

| Etapa | Actividades | Salida |
| --- | --- | --- |
| Comprensión | Definir preguntas, poblaciones e indicadores | Canvas, diccionarios y contratos analíticos |
| Preparación | Tipificar, cargar y transformar archivos | Capa curada, banderas y variables derivadas |
| Modelado | Construir dimensiones, hechos y agregados | Modelo dimensional y vistas de consumo |
| Análisis | Explorar patrones y comparar clasificadores | Hallazgos, matrices y métricas |
| Evaluación | Contrastar resultados, KPIs y conteos | Pruebas SQL, validación del dashboard y evaluación predictiva |
| Publicación | Compartir el tablero, código y documentación | Producto analítico y procedimientos operativos |
