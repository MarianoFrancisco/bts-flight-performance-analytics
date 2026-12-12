-- Parte fija de la capa de consumo (se concatena en 09_publica.sql generado).

-- Aeropuerto como dimensión de rol múltiple: dos vistas con alias (BI §5 regla 4).
CREATE OR REPLACE VIEW publica.v_aeropuerto_origen AS
SELECT aeropuerto_key AS aeropuerto_origen_key, airport_seq_id AS origen_airport_seq_id, airport_id AS origen_airport_id,
       codigo_aeropuerto AS origen_codigo, nombre_aeropuerto AS origen_nombre, ciudad AS origen_ciudad,
       estado_codigo AS origen_estado, estado_iso AS origen_estado_iso, city_market_id AS origen_city_market_id,
       nombre_mercado AS origen_mercado, lat_long AS origen_lat_long, nombre_actual AS origen_nombre_actual,
       etiqueta_aeropuerto AS origen_etiqueta, zona_iana AS origen_zona_iana,
       fecha_inicio_vigencia AS origen_inicio_vigencia, fecha_fin_vigencia AS origen_fin_vigencia
FROM dw.dim_aeropuerto;
CREATE OR REPLACE VIEW publica.v_aeropuerto_destino AS
SELECT aeropuerto_key AS aeropuerto_destino_key, airport_seq_id AS destino_airport_seq_id, airport_id AS destino_airport_id,
       codigo_aeropuerto AS destino_codigo, nombre_aeropuerto AS destino_nombre, ciudad AS destino_ciudad,
       estado_codigo AS destino_estado, estado_iso AS destino_estado_iso, city_market_id AS destino_city_market_id,
       nombre_mercado AS destino_mercado, lat_long AS destino_lat_long, nombre_actual AS destino_nombre_actual,
       etiqueta_aeropuerto AS destino_etiqueta, zona_iana AS destino_zona_iana,
       fecha_inicio_vigencia AS destino_inicio_vigencia, fecha_fin_vigencia AS destino_fin_vigencia
FROM dw.dim_aeropuerto;

-- Base de publicación para Looker Studio: agregado mes x aerolínea x ruta con atributos legibles (sin tasas).
CREATE OR REPLACE VIEW publica.v_bi_ruta_mensual AS
SELECT d.anio, d.trimestre, d.mes, d.anio_mes, d.periodo_comparacion,
       a.codigo_aerolinea, a.nombre_actual AS aerolinea, a.nombre_aerolinea AS aerolinea_historica, a.tipo_operador,
       a.grupo_corporativo_actual,
       o.origen_airport_id, o.origen_codigo, o.origen_etiqueta, o.origen_estado, o.origen_estado_iso, o.origen_lat_long,
       de.destino_airport_id, de.destino_codigo, de.destino_etiqueta, de.destino_estado, de.destino_estado_iso, de.destino_lat_long,
       g.*
FROM dw.agg_ruta_mensual g
JOIN dw.dim_fecha d ON d.fecha_key = g.mes_key
JOIN dw.dim_aerolinea a ON a.aerolinea_key = g.aerolinea_key
JOIN publica.v_aeropuerto_origen o ON o.aeropuerto_origen_key = g.aeropuerto_origen_key
JOIN publica.v_aeropuerto_destino de ON de.aeropuerto_destino_key = g.aeropuerto_destino_key;

-- K16: cuota de minutos por causa (denominador = minutos de las cinco causas del mismo filtro).
CREATE OR REPLACE VIEW publica.v_kpi_causas_anual AS
SELECT d.anio, c.causa, sum(c.minutos) AS minutos,
       100 * sum(c.minutos)::numeric / nullif(sum(sum(c.minutos)) OVER (PARTITION BY d.anio), 0) AS k16_cuota_pct
FROM dw.agg_causas_mensual c JOIN dw.dim_fecha d ON d.fecha_key = c.mes_key
GROUP BY d.anio, c.causa;

-- K11 publicado únicamente en los niveles precalculados.
CREATE OR REPLACE VIEW publica.v_kpi_mediana AS
SELECT nivel, clave_nivel, periodo, mediana_retraso_retrasados AS k11_mediana_min, n_t FROM dw.agg_mediana;

-- KPIs globales recalculados desde el DETALLE (validación cruzada contra los agregados; CG16).
CREATE OR REPLACE VIEW publica.v_kpi_global_detalle AS
SELECT count(*) FILTER (WHERE elegible_b) AS k01, count(*) FILTER (WHERE elegible_r) AS k02,
       100 * count(*) FILTER (WHERE elegible_r AND retraso_llegada < 15)::numeric / nullif(count(*) FILTER (WHERE elegible_r), 0) AS k03,
       100 * count(*) FILTER (WHERE elegible_r AND retraso_llegada >= 15)::numeric / nullif(count(*) FILTER (WHERE elegible_r), 0) AS k04,
       100 * count(*) FILTER (WHERE elegible_b AND cancelado = 1)::numeric / nullif(count(*) FILTER (WHERE elegible_b), 0) AS k05,
       100 * count(*) FILTER (WHERE elegible_b AND desviado = 1)::numeric / nullif(count(*) FILTER (WHERE elegible_b), 0) AS k06,
       100 * count(*) FILTER (WHERE elegible_r AND retraso_llegada < 15)::numeric / nullif(count(*) FILTER (WHERE elegible_b), 0) AS k07,
       sum(retraso_llegada_min) FILTER (WHERE elegible_r)::numeric / nullif(count(*) FILTER (WHERE elegible_r), 0) AS k08,
       sum(retraso_llegada) FILTER (WHERE elegible_r)::numeric / nullif(count(*) FILTER (WHERE elegible_r), 0) AS k09,
       sum(retraso_llegada) FILTER (WHERE elegible_r AND retraso_llegada >= 15)::numeric
           / nullif(count(*) FILTER (WHERE elegible_r AND retraso_llegada >= 15), 0) AS k10,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY retraso_llegada) FILTER (WHERE elegible_r AND retraso_llegada >= 15) AS k11,
       100 * count(*) FILTER (WHERE elegible_s AND retraso_salida < 15)::numeric / nullif(count(*) FILTER (WHERE elegible_s), 0) AS k12,
       sum(retraso_salida_min) FILTER (WHERE elegible_s)::numeric / nullif(count(*) FILTER (WHERE elegible_s), 0) AS k13,
       100 * count(*) FILTER (WHERE elegible_r AND retraso_llegada < 0)::numeric / nullif(count(*) FILTER (WHERE elegible_r), 0) AS k14,
       100 * count(*) FILTER (WHERE elegible_r AND retraso_llegada >= 180)::numeric / nullif(count(*) FILTER (WHERE elegible_r), 0) AS k15,
       sum(taxi_out) FILTER (WHERE elegible_s AND taxi_out > 0)::numeric / nullif(count(*) FILTER (WHERE elegible_s AND taxi_out > 0), 0) AS k17,
       sum(diferencia_duracion)::numeric / nullif(count(diferencia_duracion), 0) AS k18,
       sum(recuperacion_en_vuelo)::numeric / nullif(count(recuperacion_en_vuelo), 0) AS k19,
       100 * count(*) FILTER (WHERE elegible_b AND es_retorno_puerta = 1)::numeric / nullif(count(*) FILTER (WHERE elegible_b), 0) AS k21,
       sum(retraso_llegada_min) FILTER (WHERE elegible_r) AS k22
FROM dw.fact_vuelos;
