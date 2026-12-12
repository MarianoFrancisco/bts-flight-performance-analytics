# Instalación y operación

La [guía de regeneración](../3.3-data-preparation/REGENERAR_DATOS.md) describe la preparación del entorno, la carga de CSV en PostgreSQL y la exportación Parquet. El [manual de ingeniería](../3.3-data-preparation/data-engineer/docs/manual_tecnico.md) detalla los escenarios de reconstrucción y restauración.

La imagen PostgreSQL se publica en [Docker Hub: marianocamposeco/postgres](https://hub.docker.com/r/marianocamposeco/postgres). Los datos y recursos de ejecución se mantienen en la [carpeta del proyecto en Google Drive](https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing).

## Componentes

| Componente | Uso |
| --- | --- |
| Python y psql | Lectura de archivos, carga COPY y ejecución del ETL |
| PostgreSQL en Docker | Persistencia, curado y modelo dimensional |
| SQL | Esquemas, reglas, dimensiones, hechos y agregados |
| Exportador Python | Datasets descriptivo, predictivo y BI en Parquet |
| BigQuery | Tablas y vistas de consumo del dashboard |
| Looker Studio | Visualización y filtros |

## Dashboard

1. Generar los agregados de BI con el exportador del proyecto.
2. Cargar las tablas en BigQuery siguiendo [la guía de carga](looker/01_carga_bigquery.md).
3. Crear las [vistas de consumo](looker/sql/vistas_looker.sql).
4. Ejecutar los [controles de conciliación](looker/sql/conciliacion.sql).
5. Conectar las fuentes y configurar las páginas según [campos](looker/02_fuentes_y_campos.md) y [diseño](looker/03_paginas.md).

## Operación

Comprobar cobertura de 132 meses, B/R/S, KPIs y conciliación entre tablas y vistas. El [procedimiento operativo](looker/04_operacion.md) describe la recarga, las comprobaciones de acceso y la recuperación de la publicación.
