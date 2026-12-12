# Data Preparation

El pipeline procesa los archivos mensuales de BTS mediante Python y PostgreSQL. Conserva los registros originales y construye banderas de población, variables derivadas, dimensiones y agregados.

| Recurso | Contenido |
| --- | --- |
| [Resumen de transformaciones](resumen_transformaciones_etl.md) | Selección, tipificación, limpieza, calendario, zonas horarias y publicación |
| [Código ETL](data-engineer/src/bts_etl/) | Extracción, controles, carga, transformación y exportación |
| [Scripts SQL](data-engineer/sql/) | DDL, carga COPY, transformaciones y consultas |
| [Regeneración de datos](REGENERAR_DATOS.md) | Configuración y comandos para construir la base y exportar Parquet |
| [Contratos analíticos](contratos/) | Poblaciones, indicadores, reglas y linaje |
| [Instalación y operación](data-engineer/docs/manual_tecnico.md) | PostgreSQL, Docker, reconstrucción y restauración |

Las poblaciones de consumo son B=66.794.655, R=65.347.021 y S=65.502.198. La población predictiva con horario programado completo contiene 65.347.019 vuelos.
