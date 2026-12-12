# Guía breve de consumo para el tablero de BI

Esta guía le indica al BI Analyst qué archivos del paquete de datos usar para cada página del tablero, cómo unirlos y qué está validado. No reemplaza su diseño (`2-bi-analyst/docs/04_requerimientos_dashboard.md` y los wireframes), y la publicación en Looker Studio, por BigQuery o por CSV, es parte del componente de BI. Data Engineering entrega los mismos archivos en dos paquetes, con rutas distintas:

| Paquete | Carpeta de los archivos de BI | Formatos |
|---|---|---|
| Carpeta `data/` del repositorio (paquete de consumo) | `datos/bi/agregados/`, `datos/bi/dimensiones/`, `datos/bi/indicadores/` | Solo Parquet |
| `Data_Engineering_Grupo_3.zip` (paquete completo, en la [carpeta de Google Drive](https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing)) | `datos/modelo_dimensional/agregados/`, `.../dimensiones/`, `.../indicadores/` | Parquet y CSV.gz |

En esta guía las rutas se escriben relativas a esa carpeta (`indicadores/v_bi_ruta_mensual`, `agregados/agg_ruta_mensual`, etc.). Los archivos son idénticos en los dos paquetes; el CSV.gz del paquete completo sirve si la herramienta de carga no lee Parquet.

## Qué archivos usar

Para el tablero alcanza con los agregados, las dimensiones y las vistas de indicadores (unos 200 MB en Parquet). No hace falta cargar `fact_vuelos` (66,8 millones de filas, 1,9 GB) ni los datasets descriptivo y predictivo, que sirven para auditoría y para los analistas.

| Archivo | Filas | Uso |
|---|---|---|
| `indicadores/v_bi_ruta_mensual` | 972.177 | El más práctico: `agg_ruta_mensual` ya unido con fecha, aerolínea y aeropuertos (códigos, etiquetas, estado ISO y `lat_long` de origen y destino). Alimenta las páginas 1, 2, 3, 5, 6 y 7 |
| `agregados/agg_ruta_mensual` | 972.177 | La misma información con claves, para unirla con las dimensiones |
| `agregados/agg_distribucion_mensual` | 6.857.712 | Histograma por grupo de retraso de 15 minutos (solo R) |
| `agregados/agg_causas_mensual` | 4.421.230 | Minutos por causa (K16) |
| `agregados/agg_mediana` | 7.616 | K11 en los niveles total, año, año × aerolínea, año × origen, año × destino y mes |
| `agregados/agg_segmentos_mensual` | 4.659.261 | Filtros de página: día de la semana, festivo, franja horaria y rango de distancia (por aeropuerto de origen) |
| `dimensiones/dim_fecha`, `dim_aerolinea`, `dim_aeropuerto`, `dim_ruta`, `dim_grupo_retraso`, `dim_grupo_distancia`, `dim_estado_vuelo` | — | Etiquetas y jerarquías |
| `indicadores/v_kpi_*` | 1 a 7.616 | KPIs ya calculados (global, anual, mensual, por aerolínea, por origen, causas y mediana) para contrastar el tablero |

## Página por página

| Página (wireframes) | Requerimiento | Archivo | Columnas principales | Dimensiones | Indicadores | Filtros compatibles | Limitaciones | Presentación |
|---|---|---|---|---|---|---|---|---|
| 1. Resumen | Tarjetas, serie mensual, mapa de calor, excluidos | `v_bi_ruta_mensual`, `agg_mediana` | `n_b`, `n_r`, `n_p`, `n_t`, `n_cancelados`, `n_desviados`, `n_excluidos`, `sum_retraso_llegada_min`, `sum_retraso_retrasados` | Fecha, aerolínea, origen, destino | K01–K10; K11 solo en los niveles de `agg_mediana` | Fecha (mes), periodo de comparación, aerolínea, origen, destino | K11 no se puede recalcular con filtros arbitrarios | Mostrar K10 con nota cuando el filtro no tenga K11 precalculado |
| 2. Puntualidad por aerolínea | KPI por aerolínea | `v_bi_ruta_mensual` | Las anteriores | Aerolínea (`nombre_actual`, `tipo_operador`, `grupo_corporativo_actual`) | K03, K04, K05, K07, K08, K10 | Todos los globales | Códigos reutilizados (EV, 9E, MQ): agrupar por `codigo_aerolinea` con `nombre_actual` para series continuas | Elegir cómo rotular los tramos |
| 3. Mapa | Burbujas por aeropuerto | `v_bi_ruta_mensual` | `origen_airport_id`/`destino_airport_id`, `*_lat_long`, `*_estado_iso`, `n_b`, `n_r`, `n_t` | Aeropuerto en rol de origen o destino | K03, K04, N_B | Todos los globales; rol origen o destino | Agrupar por `airport_id`, no por la versión SCD2. Un vuelo cuenta en origen o en destino según el control, nunca en ambos | Comprobar la burbuja única (TC16) y el control de rol |
| 4. Distribución | Histograma de retrasos | `agg_distribucion_mensual` + `dim_grupo_retraso` | `n_r` por `grupo_retraso_key` | Fecha, aerolínea, origen, destino, grupo | Distribución de R; K14 y K15 (aceptados para validación técnica) | Todos los globales | Solo población R; el grupo −99 no aparece porque es "no evaluable" | — |
| 5. Programado vs real | Duración y recuperación | `v_bi_ruta_mensual` | `n_duracion_eval`, `sum_diferencia_duracion`, `n_recuperacion_eval`, `sum_recuperacion`, `n_s`, `n_s_puntual`, `sum_retraso_salida_min`, `n_taxi_out`, `sum_taxi_out` | Fecha, aerolínea, origen, destino | K09, K12, K13, K17, K18, K19 | Todos los globales | K12, K13 y K17–K19 están aceptados para validación técnica, sin aceptación final; usan sus propios denominadores (`n_s`, `n_duracion_eval`, etc.) | Aceptación de S y K12–K22 por el equipo |
| 6. Rankings | Aerolíneas y aeropuertos con umbral | `v_bi_ruta_mensual` | `n_r`, `n_t`, `anio_mes` | Aerolínea, aeropuerto | K04, N_T o K22 | Todos los globales | Umbral = `SUM(n_r) / COUNT_DISTINCT(anio_mes)`; los que no lo cumplen van a la tabla aparte | Confirmar el umbral de rutas (≥ 150) con `agg_ruta_mensual` |
| 7. Causas y estados | Cuotas por causa, cancelación por motivo, desvíos, retornos | `agg_causas_mensual`, `v_bi_ruta_mensual` | `minutos` por `causa`; `n_cancel_a`…`n_cancel_d`, `n_desviados`, `n_retorno_puerta` | Fecha, aerolínea, origen, destino | K05, K06, K16, K20, K21 | Todos los globales | Denominador de K16 = suma de los minutos de las cinco causas del mismo filtro (no hay "total de la celda") | Nota de contexto para el código D en 2020 |

**Filtros de página.** Franja horaria, rango de distancia, día de la semana y festivo **solo** pueden aplicarse con `agg_segmentos_mensual`. Ese agregado es por aeropuerto de origen, no tiene destino ni ruta y no lleva distribución ni causas, así que un filtro de franja no puede combinarse con el histograma o con K16. El estado del aeropuerto, el tipo de operador y el periodo de comparación sí están en `v_bi_ruta_mensual` y en las dimensiones.

## Cómo unir y calcular

- Todas las tasas se calculan como cociente de sumas: K03 = `SUM(n_p) / SUM(n_r)`. Nunca se promedian porcentajes de filas.
- `mes_key` es el primer día del mes (AAAAMM01) y se une con `dim_fecha.fecha_key`. Los agregados son mensuales, así que el filtro de fecha más fino es el mes.
- `aerolinea_key` y `aeropuerto_*_key` se unen con las PK de sus dimensiones, que son únicas. Para el mapa y los rankings de aeropuertos se agrupa por `airport_id` (443 de los 453 aeropuertos tienen varias versiones SCD2; todas comparten `lat_long`).
- `n_b` cuenta B (volumen, cancelaciones, desvíos) y `n_r` cuenta R (puntualidad y retrasos); `n_excluidos` son las filas fuera de B.

## Qué está validado

| Indicador | Estado |
|---|---|
| K01–K11 | Contrato 1.1 aprobado. La auditoría de Data Engineering recalculó K01–K10 desde el detalle en 7 segmentos y K11 en el total y 2019, con resultados idénticos a los agregados y a las vistas |
| K12–K22 y población S | Definidos por el BI y aceptados por el Data Administrator para validación técnica (revisión 1.2 del contrato); la aceptación final depende de las pruebas del tablero. Las pruebas SQL ya están hechas: el SQL de referencia calcula K01–K22, concilia con `v_kpi_global` y, en 2019, el detalle da los mismos valores que el agregado (`resultados/evidencias/kpis_K01_K22_referencia.txt`) |
| K01 de referencia | N_B = 66.794.655. El catálogo de BI todavía muestra 66.794.677, que es el total del histórico fuente; el Data Administrator pidió identificarlo como referencia y conciliar N_B con `elegible_b` (observación abierta en el registro de validación del BI) |

## Consultas para contrastar el tablero

Con DuckDB sobre los archivos del paquete de consumo (no requiere PostgreSQL; en el paquete completo, cambiar `datos/bi/` por `datos/modelo_dimensional/`):

```sql
-- K03 y K05 de 2019 por aerolínea, para comparar con el tablero
SELECT codigo_aerolinea, sum(n_r) AS n_r, round(100.0 * sum(n_p) / nullif(sum(n_r), 0), 2) AS k03,
       round(100.0 * sum(n_cancelados) / nullif(sum(n_b), 0), 2) AS k05
FROM read_parquet('datos/bi/indicadores/v_bi_ruta_mensual.parquet')
WHERE anio = 2019 GROUP BY 1 ORDER BY k03 DESC;
-- Burbujas del mapa en 2019: una por airport_id de origen
SELECT origen_airport_id, any_value(origen_lat_long) AS lat_long, sum(n_b) AS n_b
FROM read_parquet('datos/bi/indicadores/v_bi_ruta_mensual.parquet')
WHERE anio = 2019 GROUP BY 1;
```

Los mismos resultados salen de `publica.v_kpi_anual_aerolinea` en PostgreSQL. Las validaciones del modelo (TC13–TC17) están en `sql/consultas/validacion_modelo.sql`, y el SQL de referencia de K01–K22 en `sql/consultas/poblaciones_y_kpis.sql` (PostgreSQL) y `poblaciones_y_kpis_duckdb.sql` (DuckDB, que se ejecuta desde la raíz del paquete de consumo).

## Quién valida qué

| Data Engineering | BI Analyst |
|---|---|
| Cardinalidad, claves y SCD2 del modelo (TC13–TC16 en SQL) | Que el tablero calcule cada KPI como cociente de sumas e iguale al SQL (TC01–TC12) |
| Agregados = detalle (TC17) y KPIs desde el detalle | Burbuja única, control de rol, umbrales y notas de contexto |
| Integridad de los archivos (manifiestos y SHA-256) | Carga en BigQuery o Looker Studio y su vigencia (por ejemplo, la expiración del sandbox) |
