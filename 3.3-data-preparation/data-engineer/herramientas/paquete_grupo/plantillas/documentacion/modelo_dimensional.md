# Modelo dimensional

El modelo sigue el diseño del BI Analyst: una constelación con dos tablas de hechos que comparten dimensiones, más cinco agregados para el tablero: cuatro mensuales con medidas aditivas y `agg_mediana`, con las medianas de K11. El diagrama (`modelo_dimensional.png` y su fuente `modelo_dimensional.svg`) se generó a partir de las claves foráneas reales de la base.

| Tabla | Tipo | Grano | Clave | Filas |
|---|---|---|---|---|
| `fact_vuelos` | Hechos | Operación reportada (incluye las excluidas de B/R) | `vuelo_id` | 66.794.677 |
| `fact_desvio_aterrizaje` | Hechos | Vuelo × aterrizaje de desvío (secuencia 1–3) | `vuelo_id`, `secuencia` | 165.854 |
| `dim_fecha` | Dimensión | Día 2011–2021 | `fecha_key` (AAAAMMDD) | 4.019 |
| `dim_aerolinea` | Dimensión SCD2 | Versión por DOT_ID, código y tramo de L_CARRIER_HISTORY | `aerolinea_key` | 32 |
| `dim_aeropuerto` | Dimensión SCD2, rol múltiple | Versión por AirportSeqID | `aeropuerto_key` = AirportSeqID | 1.813 |
| `dim_ruta` | Dimensión | Par dirigido de AirportID | `ruta_key` | 9.023 |
| `dim_bloque_horario` | Dimensión, rol múltiple | Bloque horario de L_DEPARRBLK | `bloque_horario_key` (hora 0–23) | 20 |
| `dim_estado_vuelo` | Dimensión | Estado y motivo de cancelación | `estado_vuelo_key` | 10 |
| `dim_grupo_retraso` | Dimensión, rol múltiple | Grupo BTS de 15 min | `grupo_retraso_key` (−2…12; −99 no evaluable; −98 desconocido) | 17 |
| `dim_grupo_distancia` | Dimensión | Grupo de 250 millas | `grupo_distancia_key` | 12 |
| `dim_lote_carga` | Dimensión de auditoría | Archivo mensual | `lote_key` = periodo | 132 |
| `agg_ruta_mensual` | Agregado | Mes × aerolínea × origen × destino | compuesta | 972.177 |
| `agg_distribucion_mensual` | Agregado | Lo anterior × grupo de retraso (solo R) | compuesta | 6.857.712 |
| `agg_causas_mensual` | Agregado | Lo anterior × causa (solo causas evaluables) | compuesta | 4.421.230 |
| `agg_mediana` | Agregado no aditivo | Nivel × clave × periodo (K11) | compuesta | 7.616 |
| `agg_segmentos_mensual` | Agregado | Mes × aerolínea × origen × día de semana × festivo × franja × distancia | compuesta | 4.659.261 |

`fact_vuelos` se relaciona con las dimensiones mediante claves foráneas N:1: `fecha_key`, `aerolinea_key`, `aeropuerto_origen_key` y `aeropuerto_destino_key` (la misma dimensión con dos roles), `ruta_key`, `bloque_salida_key` y `bloque_llegada_key`, `estado_vuelo_key`, `grupo_retraso_llegada_key` y `grupo_retraso_salida_key`, `grupo_distancia_key` y `lote_key`. `fact_desvio_aterrizaje` cuelga de `fact_vuelos` por `vuelo_id` (1:0..3) y usa `dim_aeropuerto` para el aeropuerto del desvío. Unir los hechos con todas sus dimensiones devuelve exactamente las 66.794.677 filas, porque cada dimensión es única en su clave y las versiones SCD2 no se superponen.

Todas las dimensiones de catálogo tienen un miembro desconocido (−1; en `dim_grupo_retraso` es −98, porque −1 es un código BTS válido) para que una clave sin resolver no haga perder la fila. `dim_lote_carga` no lo tiene ni lo necesita: cada hecho apunta al archivo mensual del que salió y las 132 referencias están resueltas. En el histórico no hay claves de fecha, aerolínea, aeropuerto, ruta, estado, distancia ni lote sin resolver; solo 1 bloque horario de salida y 2 de llegada apuntan al desconocido, porque esos vuelos no traen el bloque en el CSV original.

## SCD2

En aerolíneas, un mismo código pasó por varias empresas dentro del periodo (EV: Atlantic Southeast, luego ExpressJet Inc., luego ExpressJet LLC; 9E: Pinnacle y luego Endeavor; MQ: American Eagle y luego Envoy). Cada tramo de L_CARRIER_HISTORY es una versión con su vigencia. Como ese catálogo solo publica años, el año en que se superponen dos tramos se representa con una versión explícita de transición, en lugar de inventar la fecha exacta del cambio. Para mantener series continuas se usa `nombre_actual`; para el detalle histórico, `nombre_aerolinea`. En aeropuertos, BTS crea un AirportSeqID nuevo cuando cambia algún atributo: el hecho guarda la versión del día del vuelo, y los mapas deben agrupar por `airport_id`, usando `lat_long` y `etiqueta_aeropuerto` de la versión vigente (`es_vigente`). 443 de los 453 aeropuertos tienen más de una versión, pero todas las versiones de un mismo `airport_id` comparten las coordenadas. Las vigencias de aerolíneas tienen huecos en los años en que un código no aparece en el archivo (9E en 2011–2012 y 2014–2017, MQ en 2016–2017); no se rellenan, y ningún vuelo queda sin aerolínea.

## Medidas y uso de los agregados

Las medidas de los hechos están en minutos y millas (enteros verificados). Las duraciones usan los valores analíticos (nulos si no eran positivos) y `llegada_retrasada_15` solo tiene valor en R. Los cuatro agregados mensuales guardan numeradores y denominadores (`n_b`, `n_r`, `n_p`, `n_t`, `sum_retraso_llegada_min`…): las tasas se recalculan como cociente de sumas, con `NULLIF` en el denominador, en cualquier corte. Las medianas de `agg_mediana` no se suman ni se promedian; solo valen en sus niveles precalculados. Los filtros por día de la semana, festivo, franja horaria o distancia solo pueden aplicarse sobre `agg_segmentos_mensual`, que es el único agregado que guarda esos atributos. Las medianas no se derivan de agregados: se usan las de `agg_mediana`. En `agg_causas_mensual` el denominador de la cuota por causa es la suma de las cinco causas del mismo filtro.
