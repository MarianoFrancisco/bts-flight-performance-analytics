# Requerimientos analíticos

| ID | Requerimiento | Datos y medición |
| --- | --- | --- |
| RA01 | Representar el histórico 2011–2021 | 132 meses, archivos identificados con SHA-256 y 66.794.677 filas de origen |
| RA02 | Separar poblaciones analíticas | B, R y S con banderas, motivos y conteos mensuales |
| RA03 | Comparar aerolíneas | Puntualidad sobre R; cancelación y desvío sobre B; volumen por periodo |
| RA04 | Analizar aeropuertos y rutas | Origen y destino separados, rutas dirigidas y umbral de volumen |
| RA05 | Describir patrones temporales | Series mensuales y anuales, periodos 2011–2019 y 2020–2021 |
| RA06 | Examinar distribuciones y asociaciones | Estadística descriptiva, percentiles, extremos y correlaciones |
| RA07 | Publicar indicadores y filtros | Dashboard con siete páginas, fecha/mes, aerolínea y aeropuerto |
| RA08 | Comparar clasificadores | Regresión logística, Random Forest, Gradient Boosting y dos referencias |
| RA09 | Aplicar validación temporal | Entrenamiento 2011–2018, validación 2019, prueba 2021 y robustez 2020 |
| RA10 | Medir el criterio P14 | Recall objetivo ≥60 %, costo (3·FN+FP)/N y umbral congelado desde 2019 |
| RA11 | Relacionar vuelos y clima | Estación por aeropuerto, observaciones anteriores a la salida y antigüedad del dato |
| RA12 | Reproducir las salidas | SQL, pipeline Python, Docker, diccionarios y procedimientos de exportación |
