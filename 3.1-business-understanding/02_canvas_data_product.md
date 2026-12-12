# Canvas Data Product

| Componente | Contenido |
| --- | --- |
| Producto | Análisis histórico de puntualidad de los vuelos comerciales de Estados Unidos |
| Problema | Comparar desempeño operacional con poblaciones y denominadores equivalentes |
| Usuarios | Planificación, desempeño de aerolíneas y aeropuertos, analistas de operaciones |
| Decisión | Priorizar aerolíneas, aeropuertos, rutas y periodos para investigar retrasos y continuidad operacional |
| Valor | Indicadores comparables y trazables con segmentación temporal y geográfica |
| Objetivos | Puntualidad por aerolínea, retrasos por aeropuerto/ruta, patrones temporales y cancelaciones/desvíos |
| Datos | BTS Reporting Carrier On-Time Performance; 132 meses de 2011–2021; 66.794.677 filas |
| Unidad | Operación reportada, identificada mediante archivo y ordinal de origen |
| Preparación | Tipificación, calidad, carga COPY, curado, calendario, catálogos y normalización temporal |
| Poblaciones | B: programados evaluables; R: llegadas evaluables; S: salidas evaluables |
| Salidas | Dashboard Looker Studio, vistas SQL, datasets analíticos y documentación |
| Funciones | Puntualidad, mapa, distribución de retrasos, programado/real, rankings y filtros |
| Indicadores | K01–K22 con numerador, denominador, unidad y agregación explícitos |
| Predicción | Clasificación de llegada retrasada antes de la salida; validación temporal y umbral P14 |
| Evaluación | Conservación de filas, conciliación de KPIs, cardinalidad y comparación de modelos |
| Gobierno | Control de cambios de reglas, trazabilidad, manifiestos e identificadores de origen |
| Publicación | Código y documentos de texto en GitHub; archivos de datos e imagen Docker en Google Drive |
| Operación | Recarga, controles de volumen/calidad, comprobación de acceso y procedimientos de recuperación |

Las comparaciones temporales distinguen 2011–2019 de 2020–2021 y consideran el cambio de cobertura de aerolíneas desde 2018. Los indicadores describen asociaciones y desempeño observado.
