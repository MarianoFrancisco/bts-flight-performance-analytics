# Requerimientos del dashboard

## 1. Filtros, agrupaciones y niveles de detalle

### Filtros globales

Están en todas las páginas y se aplican a todos los gráficos:

| Filtro | Campo | Tipo de control | Valor por defecto |
| --- | --- | --- | --- |
| Fecha | dim_fecha.fecha (mes_key en agregados) | Rango de fechas | 2011-01 a 2021-12 |
| Período de comparación | dim_fecha.periodo_comparacion | Lista | Todos |
| Aerolínea | dim_aerolinea.codigo_aerolinea + nombre_actual | Lista desplegable múltiple con búsqueda | Todas |
| Aeropuerto de origen | v_aeropuerto_origen.etiqueta_aeropuerto | Lista múltiple con búsqueda | Todos |
| Aeropuerto de destino | v_aeropuerto_destino.etiqueta_aeropuerto | Lista múltiple con búsqueda | Todos |

### Filtros de página

- Estado del aeropuerto (`estado_codigo`).
- Tipo de operador.
- Franja horaria.
- Rango de distancia.
- Día festivo / fin de semana.
- Rol del aeropuerto en el mapa (origen o destino).

### Agrupaciones y niveles de detalle

| Eje | Niveles (de mayor a menor) |
| --- | --- |
| Tiempo | período de comparación → año → trimestre → mes (anio_mes). El día de la semana y la franja son ejes de estacionalidad, no niveles de la jerarquía |
| Aerolínea | grupo_corporativo_actual → tipo_operador → aerolínea |
| Geografía | estado → mercado de ciudad → aeropuerto (airport_id) |
| Ruta | aeropuerto origen → ruta dirigida |
| Retraso | categoria_retraso → severidad_retraso → grupo de 15 min |

El nivel mínimo publicado en Looker Studio es **mes × aerolínea × ruta**, que es el grano de `agg_ruta_mensual`.

El detalle por vuelo queda en PostgreSQL, para auditoría y validación. No se publica en el tablero, por volumen y porque no lo necesitan los objetivos O1–O4.

## 2. Criterios de volumen mínimo para rankings

La regla se calcula sobre el **promedio mensual de llegadas evaluables (N_R) en el período seleccionado**. Así el umbral escala solo con el rango de fechas:

```
apto_ranking = SUM(n_r) / COUNT_DISTINCT(anio_mes) >= umbral
```

| Ranking | Umbral (N_R promedio por mes) | Evidencia en 2011–2021 |
| --- | --- | --- |
| Aerolíneas | ≥ 3.000 | 99,1 % de los pares aerolínea-mes lo cumplen (99,9 % del volumen); solo excluye meses de arranque o cierre de un operador |
| Aeropuertos (origen o destino) | ≥ 1.000 | 24,9 % de los pares aeropuerto-mes lo cumplen y concentran el 88,6 % del volumen (≈ 33 vuelos diarios). La mediana de aeropuerto-mes es 263 llegadas |
| Rutas dirigidas | ≥ 150 | ≈ 5 vuelos diarios. Umbral provisional, se confirma con la distribución de `agg_ruta_mensual` cuando esté cargado |

La evidencia sale del agregado mensual del Data Analyst descriptivo. Ese agregado cuenta llegadas programadas por aeropuerto de destino, que es una aproximación algo mayor que N_R (K02 ≈ 97,8 % de K01).

| Percentil de llegadas | p10 | p25 | p50 | p75 | p90 |
| --- | --- | --- | --- | --- | --- |
| Aeropuerto-mes | 54 | 85 | 263 | 992 | 4.421 |
| Aerolínea-mes | 6.363 | 11.605 | 23.303 | 48.550 | 75.505 |

Reglas de presentación:

1. **El denominador siempre es visible.** Todo ranking muestra N_R junto a la tasa y el umbral vigente en el subtítulo.
2. **Lo que no cumple el umbral no se ordena, pero tampoco desaparece.** Va a una tabla aparte, "volumen insuficiente", y sigue visible en el mapa.
3. **Los rankings se muestran en dos sentidos**: por proporción (K04) y por cantidad (N_T o K22). Esto atiende a O2.
4. **Los rankings de 2020–2021 llevan una nota de contexto COVID-19.** No se excluyen.

## 3. Información geográfica y mapas

| Requerimiento | Implementación |
| --- | --- |
| Coordenadas | `latitud` y `longitud` de la tabla BTS Master Coordinate por versión. `lat_long` se toma de la versión vigente para que haya una sola burbuja por `airport_id` |
| Mapa de burbujas por aeropuerto | Google Maps de Looker Studio. Campo de ubicación `lat_long` (tipo *Latitud, longitud*). Tamaño = N_B, color = K04 (secuencial) o K03 |
| Rol del aeropuerto | Control "origen / destino" que cambia la fuente o la dimensión de aeropuerto. Un vuelo nunca suma en los dos roles al mismo tiempo |
| Mapa por estado | Mapa coroplético con `estado_iso` (tipo *Subdivisión de país, 1.er nivel*) |
| Cobertura | Los 397 aeropuertos del período, todos con código de país US, incluidos los territorios PR (BQN, PSE, SJU), VI (STT, STX) y TT (GUM, SPN, PPG). Ninguna coordenada vacía en las 1.243 versiones |
| Excepción de estado | BTS agrupa Guam, Saipán y Pago Pago bajo `TT` (Trust Territories), que no es un código ISO. Para `estado_iso` se asigna por aeropuerto: GUM → US-GU, SPN → US-MP, PPG → US-AS |
| Rutas | Tabla o ranking de rutas. Looker Studio no dibuja líneas origen-destino de forma nativa, así que el mapa de rutas queda fuera de alcance |
| Tooltip | Etiqueta del aeropuerto, N_B, N_R, K03, K04, K08 y umbral de ranking |

## 4. Requerimientos de datos agregados

El tablero consume agregados, no el detalle. Todos se construyen en SQL desde `fact_vuelos`, con las mismas banderas de población.

### `agg_ruta_mensual`

Grano: mes × aerolínea × origen × destino. Columnas aditivas:

| Grupo | Columnas |
| --- | --- |
| Poblaciones | n_b, n_r, n_p, n_t, n_s, n_s_puntual, n_cancelados, n_desviados, n_excluidos |
| Retraso de llegada | sum_retraso_llegada, sum_retraso_llegada_min, sum_retraso_retrasados, n_anticipados, n_severos |
| Salida y rodaje | sum_retraso_salida_min, n_taxi_out, sum_taxi_out |
| Programado vs real | n_duracion_eval, sum_diferencia_duracion, n_recuperacion_eval, sum_recuperacion |
| Cancelación por motivo | n_cancel_a, n_cancel_b, n_cancel_c, n_cancel_d |
| Otros | n_causas_eval, sum_retraso_total_causas, n_retorno_puerta, sum_distancia |

### Los demás agregados

| Agregado | Para qué sirve |
| --- | --- |
| `agg_distribucion_mensual` | Histograma de la distribución de retrasos. Grano: lo anterior × grupo de retraso de llegada, con n_r |
| `agg_causas_mensual` | Gráficos por causa (K16). Grano: lo anterior × causa, con minutos y el total de la celda |
| `agg_mediana` | K11 precalculado en los niveles total, año, año × aerolínea, año × aeropuerto origen, año × aeropuerto destino y mes |

Reglas:

- **No se guardan tasas ni promedios.** Todo indicador se recalcula como cociente de sumas.
- **Cada agregado lleva `version_datos` y `version_reglas`.** Además, cumple esta conciliación: `SUM(n_b)` del agregado = `COUNT(*)` de `fact_vuelos` con `elegible_b`, en total y por mes.
- **Las medianas no se derivan de agregados.** Si un nivel no está en `agg_mediana`, el gráfico muestra K10 (media) y una nota.

## 5. Herramienta de visualización

Looker Studio presenta el dashboard conectado a las vistas de consumo de BigQuery.

- Es gratuita con una cuenta de Google.
- Permite compartir el tablero en modo público con un enlace, como pide el despliegue.
- Tiene mapas de burbujas y coropléticos nativos.
- Se conecta con BigQuery, Google Sheets, CSV y PostgreSQL.

No hacen falta Looker Studio Pro ni conectores de pago.

La carga, las vistas de consumo y la guía de construcción están en [looker/](../looker/README.md).

## 6. Requerimientos de consumo y actualización

| Aspecto | Requerimiento |
| --- | --- |
| Fuente de verdad | PostgreSQL 17 en Docker (Data Engineering): `fact_vuelos`, dimensiones y agregados, con las mismas vistas usadas en la aceptación |
| Publicación para Looker Studio | Looker Studio corre en la nube y no alcanza un PostgreSQL local en Docker. **Decidido: BigQuery sandbox.** Se suben los Parquet de `data/datos/bi` del paquete de Data Engineering y se crean las vistas `lk_*` ([looker/01](../looker/01_carga_bigquery.md)). Google Sheets y la subida CSV de Looker no alcanzan para `v_bi_ruta_mensual` (972.177 filas × 58 columnas) |
| Precaución del sandbox | Las tablas del sandbox de BigQuery expiran a los 60 días de creadas. Hay que recargarlas antes de la presentación. Los archivos pesan menos de 100 MB cada uno (límite de subida de la consola) y el total, unos 185 MB, queda dentro de los 10 GB del sandbox |
| Formato de intercambio | CSV UTF-8 o Parquet desde las vistas de publicación, con nombres en snake_case y el mismo esquema del [diccionario del modelo](../../3.4-modeling/diseno_bi/modelo/diccionario_modelo.csv) |
| Frecuencia de actualización | Por versión: los datos 2011–2021 son históricos y no cambian. Se republica solo si cambia la versión de datos, de reglas (contrato 1.x) o de catálogos |
| Frescura en Looker Studio | Caché de 12 horas (valor por defecto). Se fuerza la actualización tras cada republicación |
| Trazabilidad visible | El pie de cada página muestra version_datos, version_reglas, fecha de publicación y "Fuente: BTS TranStats, Reporting Carrier On-Time Performance" |
| Monitoreo mínimo por publicación | 132 meses presentes. `SUM(n_b)` igual a SQL. Claves -1 desconocidas = 0 o reportadas. K03 total igual al valor aceptado. Procedimiento en [looker/04](../looker/04_operacion.md) |
| Acceso | Lectura pública del tablero. La edición queda en el equipo. Las credenciales de BigQuery no se embeben en el repositorio |
