# 1. Carga en BigQuery (sandbox)

El tablero lee de BigQuery. Se usa el **sandbox**, que es gratuito y no pide tarjeta. Tiene dos límites que importan aquí:

- las tablas **vencen a los 60 días** de creadas, así que hay que recargarlas (ver el manual de operación);
- se pueden consultar 1 TB al mes, de sobra para este tablero.

## 1.1 Verificar los archivos

Desde `data-analysis-project/data`:

```bash
grep "datos/bi/" manifiestos/SHA256SUMS | shasum -a 256 -c -   # 23 líneas "OK"
```

## 1.2 Crear el proyecto y el dataset

1. Entrar en https://console.cloud.google.com/bigquery con la cuenta de Google del grupo.
2. Crear un proyecto nuevo, por ejemplo `bts-grupo3`. Si no hay facturación, queda en modo sandbox.
3. En el explorador, sobre el proyecto: **Create dataset**.
   - Dataset ID: `bts_grupo3`
   - Location type: **Region** o **Multi-region**, con **US**

## 1.3 Subir las tablas

Para cada fila de la tabla: **Create table**, Source = **Upload**, elegir el archivo, File format = **Parquet** y Table = el nombre indicado. El esquema viene en el Parquet. Todos los archivos pesan menos de 100 MB, el límite de subida de la consola.

| Tabla | Archivo (desde `data/datos/bi/`) | MB | Uso |
| --- | --- | --- | --- |
| `v_bi_ruta_mensual` | `indicadores/v_bi_ruta_mensual.parquet` | 48 | Fuente principal (páginas 1, 2, 3, 5, 6 y 7) |
| `agg_distribucion_mensual` | `agregados/agg_distribucion_mensual.parquet` | 33 | Histograma (página 4) |
| `agg_causas_mensual` | `agregados/agg_causas_mensual.parquet` | 26 | K16 (página 7) |
| `agg_segmentos_mensual` | `agregados/agg_segmentos_mensual.parquet` | 73 | Franja, día, festivo y distancia (página 4) |
| `agg_mediana` | `agregados/agg_mediana.parquet` | < 1 | K11 |
| `dim_fecha` | `dimensiones/dim_fecha.parquet` | < 1 | Etiquetas de fecha |
| `dim_aerolinea` | `dimensiones/dim_aerolinea.parquet` | < 1 | Etiquetas de aerolínea |
| `dim_aeropuerto` | `dimensiones/dim_aeropuerto.parquet` | < 1 | Etiquetas de aeropuerto |
| `dim_grupo_retraso` | `dimensiones/dim_grupo_retraso.parquet` | < 1 | Grupos del histograma |
| `v_kpi_global` | `indicadores/v_kpi_global.parquet` | < 1 | Referencia para la conciliación |
| `v_kpi_anual` | `indicadores/v_kpi_anual.parquet` | < 1 | Referencia |
| `v_kpi_anual_aerolinea` | `indicadores/v_kpi_anual_aerolinea.parquet` | < 1 | Referencia |
| `v_kpi_causas_anual` | `indicadores/v_kpi_causas_anual.parquet` | < 1 | Referencia |

Además, `excluidos_b` desde [datos/excluidos_b.csv](datos/excluidos_b.csv). Es la tabla de las 22 filas fuera de B. Se sube con File format = **CSV**, **Auto detect** y Header rows to skip = **1**.

## 1.4 Crear las vistas y conciliar

1. Abrir un editor de consultas, pegar [sql/vistas_looker.sql](sql/vistas_looker.sql) y ejecutarlo. Se crean `lk_ruta`, `lk_aeropuerto_rol`, `lk_contexto`, `lk_distribucion`, `lk_causas`, `lk_segmentos`, `lk_mediana` y `lk_excluidos`.
2. Ejecutar [sql/conciliacion.sql](sql/conciliacion.sql). Las 38 filas deben dar `dif = 0`.

Esa conciliación ya se probó en DuckDB sobre los mismos Parquet, con todas las diferencias en 0. En BigQuery se repite para confirmar la carga.

## 1.5 Regenerar `excluidos_b.csv`

Solo hace falta si cambia el paquete de datos. Desde `data-analysis-project/data`, con DuckDB:

```bash
duckdb -c ".read ../2-bi-analyst/looker/sql/excluidos_b_duckdb.sql"
```
