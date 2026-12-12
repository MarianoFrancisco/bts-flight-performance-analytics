# Modelo dimensional

El diseño sigue a Kimball y Ross (2013) y al [contrato de consumo BI](../../3.3-data-preparation/contratos/09_contratos_analiticos.md#consumo-bi). Las poblaciones B/R y las variables derivadas se toman sin cambios de [08_poblaciones_kpis_variables.md](../../3.3-data-preparation/contratos/08_poblaciones_kpis_variables.md).

## 1. Diagrama del modelo

El modelo es una **constelación**:

- **`fact_vuelos`** es la tabla de detalle.
- **`fact_desvio_aterrizaje`** guarda el detalle de los aterrizajes de desvío.
- **Tres agregados** alimentan Looker Studio.

Todas las tablas de hechos comparten las mismas dimensiones conformadas. La fuente editable es [modelo_estrella.mmd](modelo/modelo_estrella.mmd). El diagrama de abajo muestra solo las relaciones. Los campos completos de cada tabla están en el [diccionario del modelo](modelo/diccionario_modelo.csv).

```mermaid
erDiagram
    dim_fecha ||--o{ fact_vuelos : "fecha_key"
    dim_aerolinea ||--o{ fact_vuelos : "aerolinea_key"
    dim_aeropuerto ||--o{ fact_vuelos : "aeropuerto_origen_key"
    dim_aeropuerto ||--o{ fact_vuelos : "aeropuerto_destino_key"
    dim_ruta ||--o{ fact_vuelos : "ruta_key"
    dim_bloque_horario ||--o{ fact_vuelos : "bloque_salida_key / bloque_llegada_key"
    dim_estado_vuelo ||--o{ fact_vuelos : "estado_vuelo_key"
    dim_grupo_retraso ||--o{ fact_vuelos : "grupo_retraso_llegada_key / salida"
    dim_grupo_distancia ||--o{ fact_vuelos : "grupo_distancia_key"
    dim_lote_carga ||--o{ fact_vuelos : "lote_key"
    fact_vuelos ||--o{ fact_desvio_aterrizaje : "vuelo_id"
    dim_aeropuerto ||--o{ fact_desvio_aterrizaje : "aeropuerto_key"
    dim_fecha ||--o{ agg_ruta_mensual : "mes_key"
    dim_aerolinea ||--o{ agg_ruta_mensual : "aerolinea_key"
    dim_aeropuerto ||--o{ agg_ruta_mensual : "origen / destino"
    dim_grupo_retraso ||--o{ agg_distribucion_mensual : "grupo_retraso_key"
```

`agg_distribucion_mensual`, `agg_causas_mensual` y `agg_mediana` comparten las claves de `agg_ruta_mensual`. Se omiten del gráfico para que se pueda leer.

## 2. Granularidad de la tabla de hechos

**`fact_vuelos`: una fila por operación reportada en los archivos mensuales de BTS.** La clave candidata de negocio es:

> FlightDate + Reporting_Airline + Flight_Number_Reporting_Airline + OriginAirportID + DestAirportID + CRSDepTime

Es la misma clave del contrato del Data Administrator.

- **Se cargan las 66.794.677 filas, incluidas las excluidas de B/R.** Cada fila lleva `elegible_b`, `elegible_r` y `motivos_exclusion`. Así las exclusiones se pueden contar en el dashboard y la carga se concilia fila a fila con la fuente.
- **La clave técnica es `vuelo_id`.** No se impone unicidad sobre la clave de negocio, porque hay cuatro claves repetidas con contenido distinto (P02).
- **Origen y destino no multiplican filas.** Un vuelo es una sola fila con dos claves de aeropuerto.

| Tabla de hechos | Grano | Tipo |
| --- | --- | --- |
| `fact_vuelos` | Operación reportada | Transaccional |
| `fact_desvio_aterrizaje` | Aterrizaje de desvío (vuelo × secuencia 1–3) | Transaccional dependiente |
| `agg_ruta_mensual` | Mes × aerolínea × aeropuerto origen × aeropuerto destino | Agregado periódico |
| `agg_distribucion_mensual` | Lo anterior × grupo de retraso de llegada (solo R) | Agregado periódico |
| `agg_causas_mensual` | Lo anterior × causa (solo causas_evaluables) | Agregado periódico |
| `agg_mediana` | Nivel de agregación × clave × período | Agregado no aditivo |

## 3. Tablas de hechos y dimensiones

| Tabla | Clase | Filas esperadas | Fuente principal |
| --- | --- | --- | --- |
| `fact_vuelos` | Hechos | 66,79 M | CSV mensuales BTS |
| `fact_desvio_aterrizaje` | Hechos | ≈ 155 k (155.466 desviados en el diagnóstico; hasta 3 filas por vuelo) | Div1–Div3 |
| `agg_ruta_mensual` | Agregado | ≈ 1 M (estimado) | `fact_vuelos` |
| `agg_distribucion_mensual` | Agregado | ≈ 8–10 M, disperso | `fact_vuelos` |
| `agg_causas_mensual` | Agregado | ≈ 4–5 M | `fact_vuelos` |
| `agg_mediana` | Agregado | ≈ 10 k | `fact_vuelos` |
| `dim_fecha` | Dimensión | 4.018 días (2011-01-01 a 2021-12-31) | Calendario + festivos federales |
| `dim_aerolinea` | Dimensión SCD2 | 30 tramos (23 códigos) | L_AIRLINE_ID, L_UNIQUE_CARRIERS, L_CARRIER_HISTORY |
| `dim_aeropuerto` | Dimensión SCD2 de rol múltiple | 1.243 versiones (397 aeropuertos) | Master Coordinate, L_AIRPORT_SEQ_ID, L_AIRPORT_ID |
| `dim_ruta` | Dimensión | ≈ 7–8 k rutas dirigidas (estimado) | OriginAirportID / DestAirportID |
| `dim_bloque_horario` | Dimensión de rol múltiple | 19 | L_DEPARRBLK |
| `dim_estado_vuelo` | Dimensión basura | 9 (regular, 4 motivos de cancelación + sin código, desviado, contradictorio, no_determinado) | Cancelled, Diverted, L_CANCELLATION |
| `dim_grupo_retraso` | Dimensión de rol múltiple | 16 (−2…12, más −99 no_evaluable) | L_ONTIME_DELAY_GROUPS |
| `dim_grupo_distancia` | Dimensión | 11 | L_DISTANCE_GROUP_250 |
| `dim_lote_carga` | Dimensión de auditoría | 132 por versión | Manifiesto de carga |

Las filas de agregados son estimaciones de diseño. Data Engineering las confirma en la carga. Las cifras de dimensiones salen de los [catálogos Grupo 3](catalogos/grupo3/informe_filtrado.json).

Las dimensiones que vienen de las Get Lookup Table de BTS son **`dim_aerolinea`, `dim_aeropuerto`, `dim_bloque_horario`, `dim_estado_vuelo`, `dim_grupo_retraso` y `dim_grupo_distancia`**. Su origen campo a campo está en [02_mapeo_y_catalogos.md](02_mapeo_y_catalogos.md).

## 4. Campos, atributos y medidas

El detalle completo (tipo SQL, rol, nulabilidad, origen y descripción) está en [diccionario_modelo.csv](modelo/diccionario_modelo.csv). Este es el resumen por tabla.

### `fact_vuelos`

| Grupo | Campos |
| --- | --- |
| Claves foráneas | fecha_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key, ruta_key, bloque_salida_key, bloque_llegada_key, estado_vuelo_key, grupo_retraso_llegada_key, grupo_retraso_salida_key, grupo_distancia_key, lote_key |
| Degeneradas | numero_vuelo, matricula, horas HHMM programadas y reales, causa_principal |
| Banderas de población | elegible_b, elegible_r, elegible_s, motivos_exclusion, clave_duplicada, sin_dato_llegada, causas_evaluables |
| Medidas aditivas | vuelos, cancelado, desviado, llegada_retrasada_15, salida_retrasada_15, indicador_puntualidad, retraso_salida(_min), retraso_llegada(_min), retraso_total, taxi_out, taxi_in, duracion_programada, duracion_real, tiempo_aire, diferencia_duracion, recuperacion_en_vuelo, distancia, cinco causas, retraso_total_causas, es_retorno_puerta, tiempo_retorno_puerta_total, medidas de desvío |
| Medidas no aditivas | velocidad_implicita, tiempo_retorno_puerta_max (solo promedios ponderados o máximos) |

Correspondencia de los campos del modelo:

| Campo analítico | Campo físico |
| --- | --- |
| flight_id | vuelo_id |
| airline_id | aerolinea_key |
| origin_airport_id | aeropuerto_origen_key |
| destination_airport_id | aeropuerto_destino_key |
| fecha_id | fecha_key |
| retraso_salida | retraso_salida |
| retraso_llegada | retraso_llegada |
| distancia | distancia |
| estado_vuelo | estado_vuelo_key → dim_estado_vuelo |

### Dimensiones principales

- **`dim_fecha`:** anio, trimestre, mes, nombre_mes, anio_mes, dia_mes, dia_semana, nombre_dia, semana_iso, anio_iso, es_fin_de_semana, es_festivo_nominal, es_festivo_observado, es_dia_festivo, nombre_festivo, periodo_comparacion.
- **`dim_aerolinea`:** dot_id_aerolinea, codigo_aerolinea, codigo_iata, nombre_aerolinea (del tramo), nombre_actual, tipo_operador, grupo_corporativo_actual y vigencias.
- **`dim_aeropuerto`:**
  - Claves: airport_seq_id, airport_id, codigo_aeropuerto.
  - Descriptivos: nombre_aeropuerto, ciudad, city_market_id, nombre_mercado.
  - Geografía: estado_codigo, estado_nombre, estado_fips, estado_iso, wac, latitud, longitud, lat_long.
  - Etiquetas: nombre_actual, etiqueta_aeropuerto.
  - Control: variacion_utc, vigencias, es_vigente, esta_cerrado.
- **`dim_grupo_retraso`:** los grupos BTS de 15 minutos coinciden exactamente con las categorías del contrato. Los grupos −2 y −1 son `anticipado`. El grupo 0 es `puntual_sin_anticipacion`. Del 1 al 3 son `leve_15_59`, del 4 al 11 `moderado_60_179` y el 12 es `severo_180_mas`. Por eso la dimensión resuelve `categoria_retraso` y `severidad_retraso` sin recalcularlas en el tablero.

### Agregados

Los cuatro agregados mensuales guardan **solo numeradores y denominadores aditivos**; `agg_mediana` guarda medianas precalculadas, que no son aditivas. No guardan tasas, que se recalculan en Looker Studio como cociente de sumas, según la regla del contrato. La lista de columnas está en [04_requerimientos_dashboard.md §5](../../3.6-deployment/diseno/04_requerimientos_dashboard.md#5-requerimientos-de-datos-agregados).

## 5. Claves, relaciones y cardinalidades

| Relación | Cardinalidad | Clave | Regla de carga |
| --- | --- | --- | --- |
| dim_fecha → fact_vuelos | 1:N | fecha_key = AAAAMMDD(FlightDate) | Siempre resuelve; fecha inválida queda fuera de B por contrato |
| dim_aerolinea → fact_vuelos | 1:N | aerolinea_key | Unión por dot_id + codigo y FlightDate dentro de la vigencia |
| dim_aeropuerto → fact_vuelos (origen) | 1:N | aeropuerto_origen_key | Unión exacta por OriginAirportSeqID = airport_seq_id |
| dim_aeropuerto → fact_vuelos (destino) | 1:N | aeropuerto_destino_key | Unión exacta por DestAirportSeqID = airport_seq_id |
| dim_ruta → fact_vuelos | 1:N | ruta_key | Par ordenado de airport_id estables |
| dim_bloque_horario → fact_vuelos | 1:N (dos roles) | bloque_salida_key, bloque_llegada_key | Código de bloque |
| dim_estado_vuelo → fact_vuelos | 1:N | estado_vuelo_key | Combinación Cancelled/Diverted/CancellationCode |
| dim_grupo_retraso → fact_vuelos | 1:N (dos roles) | grupo_retraso_llegada_key, grupo_retraso_salida_key | Código BTS; −99 si la medida no es evaluable |
| dim_grupo_distancia → fact_vuelos | 1:N | grupo_distancia_key | Código BTS |
| dim_lote_carga → fact_vuelos | 1:N | lote_key | Archivo mensual y versión |
| fact_vuelos → fact_desvio_aterrizaje | 1:0..3 | vuelo_id | Una fila por DivN no vacío (N = 1…3) |
| dims → agregados | 1:N | mismas claves sustitutas | Los agregados se construyen desde fact_vuelos, no desde los CSV |

Reglas generales:

1. **Las claves sustitutas son enteras y conservan su clave natural.** Ninguna dimensión se une por nombre ni por código reutilizable, porque Reporting_Airline y Origin se reutilizan.
2. **Cada dimensión tiene un miembro `-1 desconocido`.** Así una clave que no resuelve no pierde la fila. Su conteo forma parte de la aceptación (TC14 en [05](../../3.5-evaluation/validacion_bi/05_criterios_aceptacion.md)).
3. **Unir el hecho con cualquier dimensión no cambia `COUNT(fact_vuelos)`.** Cada dimensión es única en su clave sustituta, y las versiones SCD2 no se solapan para la misma clave natural.
4. **El aeropuerto es una dimensión de rol múltiple.** En SQL se expone con las vistas `v_aeropuerto_origen` y `v_aeropuerto_destino`, y en Looker Studio con dos fuentes o dos uniones con alias. Nunca se cuenta un vuelo dos veces al pasar de origen a destino.
