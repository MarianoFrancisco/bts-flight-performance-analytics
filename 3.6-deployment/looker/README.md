# Dashboard Looker Studio

[Consultar el tablero](https://datastudio.google.com/reporting/cbbd36d6-857a-4ca6-b3c1-1fbeaeed915d)

El dashboard consulta vistas de BigQuery construidas sobre los agregados del modelo dimensional. Las tasas se calculan como cociente de sumas.

| Documento | Contenido |
| --- | --- |
| [Carga BigQuery](01_carga_bigquery.md) | Tablas, vistas y conciliación |
| [Fuentes y campos](02_fuentes_y_campos.md) | Tipos, fórmulas y campos calculados |
| [Páginas](03_paginas.md) | Construcción de las siete páginas |
| [Operación](04_operacion.md) | Recarga, controles y recuperación |
| [Vistas SQL](sql/vistas_looker.sql) | Consultas de consumo del tablero |
| [Conciliación SQL](sql/conciliacion.sql) | Controles contra indicadores de ingeniería |

K11 utiliza medianas precalculadas. Los rankings y el mapa aplican los umbrales de volumen definidos en las fuentes del tablero.
