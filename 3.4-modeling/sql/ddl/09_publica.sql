-- GENERADO por bts_etl.publicacion (no editar a mano): vistas de consumo.
-- Fuentes: mapeo_descriptivo.csv (51 campos), columnas_seleccionadas.csv (48 columnas).

-- Las vistas de consumo se recrean completas (CREATE OR REPLACE no admite reordenar columnas).
DO $$ DECLARE r record; BEGIN
  FOR r IN SELECT viewname FROM pg_views WHERE schemaname = 'publica' LOOP
    EXECUTE format('DROP VIEW IF EXISTS publica.%I CASCADE', r.viewname);
  END LOOP;
END $$;

CREATE OR REPLACE VIEW publica.v_vuelos_descriptivo AS
SELECT
    v.vuelo_id, v.periodo, v.registro_ordinal,
    v.flight_date AS fl_date,
    v.year AS year,
    v.quarter AS quarter,
    v.month AS month,
    v.day_of_month AS day_of_month,
    v.day_of_week AS day_of_week,
    v.reporting_airline AS carrier_code,
    v.dot_id_reporting_airline AS airline_id,
    v.tail_number AS tail_num,
    v.flight_number_reporting_airline AS flight_number,
    v.origin_airport_id AS origin_airport_id,
    v.origin AS origin,
    v.origin_city_name AS origin_city_name,
    v.origin_state AS origin_state,
    v.origin_state_name AS origin_state_name,
    v.dest_airport_id AS dest_airport_id,
    v.dest AS dest,
    v.dest_city_name AS dest_city_name,
    v.dest_state AS dest_state,
    v.dest_state_name AS dest_state_name,
    v.crs_dep_time AS crs_dep_time,
    v.dep_time AS dep_time,
    v.dep_delay AS dep_delay,
    v.dep_del15 AS dep_del15,
    v.dep_time_blk AS dep_time_blk,
    v.taxi_out AS taxi_out,
    v.wheels_off AS wheels_off,
    v.wheels_on AS wheels_on,
    v.taxi_in AS taxi_in,
    v.crs_arr_time AS crs_arr_time,
    v.arr_time AS arr_time,
    v.arr_delay AS arr_delay,
    v.arr_del15 AS arr_del15,
    v.arr_time_blk AS arr_time_blk,
    v.cancelled AS cancelled,
    v.cancellation_code AS cancellation_code,
    v.diverted AS diverted,
    v.crs_elapsed_time AS crs_elapsed_time,
    v.actual_elapsed_time AS actual_elapsed_time,
    v.air_time AS air_time,
    v.distance AS distance,
    v.distance_group AS distance_group,
    v.carrier_delay AS carrier_delay,
    v.weather_delay AS weather_delay,
    v.nas_delay AS nas_delay,
    v.security_delay AS security_delay,
    v.late_aircraft_delay AS late_aircraft_delay,
    v.first_dep_time AS first_dep_time,
    v.total_add_g_time AS total_add_gtime,
    v.longest_add_g_time AS longest_add_gtime,
    v.arr_delay_minutes AS arr_delay_minutes,
    v.estado_vuelo,
    v.elegible_b,
    v.elegible_r,
    v.motivos_exclusion,
    v.clave_duplicada,
    v.clave_incompleta,
    v.copia_exacta,
    v.sin_dato_llegada,
    v.llegada_incoherente,
    v.demora_extrema,
    v.medidas_inhabilitadas,
    v.categoria_retraso,
    v.severidad_retraso,
    v.retraso_total,
    v.indicador_puntualidad,
    v.causas_evaluables,
    v.retraso_total_causas,
    v.diferencia_causas_llegada,
    v.causa_principal,
    v.semana_iso,
    v.anio_iso,
    v.trimestre,
    v.es_fin_de_semana,
    v.es_festivo_nominal,
    v.es_festivo_observado,
    v.es_dia_festivo,
    v.ruta_dirigida,
    v.velocidad_implicita,
    v.velocidad_elevada,
    v.indicador_retorno_aereo_cancelado,
    v.conteo_aterrizajes_desvio,
    v.hora_salida_programada,
    v.hora_llegada_programada,
    v.periodo_comparacion,
    v.crs_elapsed_time_an,
    v.actual_elapsed_time_an,
    v.air_time_an,
    v.salida_programada_local,
    v.salida_programada_utc,
    v.estado_hora_salida,
    v.llegada_programada_local,
    v.llegada_programada_utc,
    v.estado_hora_llegada,
    v.salida_real_utc,
    v.llegada_real_utc,
    lu.descripcion AS carrier_name,   -- L_UNIQUE_CARRIERS (pedido del Data Analyst descriptivo)
    v.elegible_s AS elegible_s_propuesta_bi
FROM curado.vuelo v
LEFT JOIN ref.lookup lu ON lu.catalogo = 'L_UNIQUE_CARRIERS' AND lu.codigo = v.reporting_airline;
COMMENT ON VIEW publica.v_vuelos_descriptivo IS 'Consumo descriptivo: 51 campos de mapeo_descriptivo.csv (nombres de consumo) + derivadas comunes y banderas del contrato DA v1.1. Una fila por operación reportada.';

CREATE OR REPLACE VIEW publica.v_vuelos_predictivo AS
SELECT
    v.vuelo_id, v.periodo, v.registro_ordinal,
    v.year::smallint AS "Year",
    v.quarter::smallint AS "Quarter",
    v.month::smallint AS "Month",
    v.day_of_month::smallint AS "DayofMonth",
    v.day_of_week::smallint AS "DayOfWeek",
    v.flight_date::date AS "FlightDate",
    v.reporting_airline::text AS "Reporting_Airline",
    v.dot_id_reporting_airline::integer AS "DOT_ID_Reporting_Airline",
    v.tail_number::text AS "Tail_Number",
    v.flight_number_reporting_airline::smallint AS "Flight_Number_Reporting_Airline",
    v.origin_airport_id::integer AS "OriginAirportID",
    v.origin::text AS "Origin",
    v.origin_city_name::text AS "OriginCityName",
    v.origin_state::text AS "OriginState",
    v.dest_airport_id::integer AS "DestAirportID",
    v.dest::text AS "Dest",
    v.dest_city_name::text AS "DestCityName",
    v.dest_state::text AS "DestState",
    CASE WHEN v.crs_dep_time ~ '^[0-9]{4}$' THEN v.crs_dep_time::smallint END AS "CRSDepTime",
    CASE WHEN v.dep_time ~ '^[0-9]{4}$' THEN v.dep_time::smallint END AS "DepTime",
    v.dep_delay AS "DepDelay",
    v.dep_delay_minutes AS "DepDelayMinutes",
    v.dep_del15::smallint AS "DepDel15",
    v.dep_time_blk::text AS "DepTimeBlk",
    v.taxi_out AS "TaxiOut",
    v.taxi_in AS "TaxiIn",
    CASE WHEN v.crs_arr_time ~ '^[0-9]{4}$' THEN v.crs_arr_time::smallint END AS "CRSArrTime",
    CASE WHEN v.arr_time ~ '^[0-9]{4}$' THEN v.arr_time::smallint END AS "ArrTime",
    v.arr_delay AS "ArrDelay",
    v.arr_delay_minutes AS "ArrDelayMinutes",
    v.arr_del15::smallint AS "ArrDel15",
    v.arr_time_blk::text AS "ArrTimeBlk",
    v.cancelled::smallint AS "Cancelled",
    v.cancellation_code::text AS "CancellationCode",
    v.diverted::smallint AS "Diverted",
    v.crs_elapsed_time AS "CRSElapsedTime",
    v.actual_elapsed_time AS "ActualElapsedTime",
    v.air_time AS "AirTime",
    v.distance AS "Distance",
    v.distance_group::smallint AS "DistanceGroup",
    v.carrier_delay AS "CarrierDelay",
    v.weather_delay AS "WeatherDelay",
    v.nas_delay AS "NASDelay",
    v.security_delay AS "SecurityDelay",
    v.late_aircraft_delay AS "LateAircraftDelay",
    CASE WHEN v.first_dep_time ~ '^[0-9]{4}$' THEN v.first_dep_time::smallint END AS "FirstDepTime",
    v.total_add_g_time AS "TotalAddGTime",
    v.longest_add_g_time AS "LongestAddGTime",
    v.elegible_b AS "elegible_B", v.elegible_r AS "elegible_R", v.motivos_exclusion,
    (v.crs_dep_time IS NOT NULL AND v.crs_arr_time IS NOT NULL AND v.crs_elapsed_time IS NOT NULL) AS horario_programado_completo,
    v.clave_duplicada, v.estado_vuelo, v.semana_iso, v.anio_iso, v.trimestre, v.es_fin_de_semana,
    v.es_festivo_nominal, v.es_dia_festivo, v.hora_salida_programada, v.hora_llegada_programada,
    v.crs_elapsed_time_an, v.salida_programada_utc, v.llegada_programada_utc
FROM curado.vuelo v;
COMMENT ON VIEW publica.v_vuelos_predictivo IS 'Consumo predictivo: 48 columnas de columnas_seleccionadas.csv con sus nombres BTS y tipos Parquet, banderas B/R, motivos y derivadas genéricas. Las variables de congestión y rotación las calcula el Data Analyst predictivo (03_build_features.py).';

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

CREATE OR REPLACE VIEW publica.v_kpi_global AS
SELECT sum(g.n_b) AS n_b, sum(g.n_r) AS n_r, sum(g.n_p) AS n_p, sum(g.n_t) AS n_t, sum(g.n_s) AS n_s, sum(g.n_cancelados) AS n_cancelados, sum(g.n_desviados) AS n_desviados, sum(g.n_excluidos) AS n_excluidos, sum(g.n_filas) AS n_filas, sum(g.n_b) AS k01_volumen_b, sum(g.n_r) AS k02_llegadas_r, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_r), 0) AS k03_puntualidad_llegada_pct, 100 * sum(g.n_t)::numeric / nullif(sum(g.n_r), 0) AS k04_llegadas_retrasadas_pct, 100 * sum(g.n_cancelados)::numeric / nullif(sum(g.n_b), 0) AS k05_cancelaciones_pct, 100 * sum(g.n_desviados)::numeric / nullif(sum(g.n_b), 0) AS k06_desvios_pct, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_b), 0) AS k07_cumplimiento_programado_pct, sum(g.sum_retraso_llegada_min)::numeric / nullif(sum(g.n_r), 0) AS k08_demora_media_no_negativa_min, sum(g.sum_retraso_llegada)::numeric / nullif(sum(g.n_r), 0) AS k09_diferencia_media_con_signo_min, sum(g.sum_retraso_retrasados)::numeric / nullif(sum(g.n_t), 0) AS k10_severidad_media_retrasados_min, 100 * sum(g.n_s_puntual)::numeric / nullif(sum(g.n_s), 0) AS k12_puntualidad_salida_pct_propuesto, sum(g.sum_retraso_salida_min)::numeric / nullif(sum(g.n_s), 0) AS k13_demora_media_salida_min_propuesto, 100 * sum(g.n_anticipados)::numeric / nullif(sum(g.n_r), 0) AS k14_llegadas_anticipadas_pct_propuesto, 100 * sum(g.n_severos)::numeric / nullif(sum(g.n_r), 0) AS k15_retrasos_severos_pct_propuesto, sum(g.sum_taxi_out)::numeric / nullif(sum(g.n_taxi_out), 0) AS k17_rodaje_salida_medio_min_propuesto, sum(g.sum_diferencia_duracion)::numeric / nullif(sum(g.n_duracion_eval), 0) AS k18_diferencia_duracion_min_propuesto, sum(g.sum_recuperacion)::numeric / nullif(sum(g.n_recuperacion_eval), 0) AS k19_recuperacion_en_vuelo_min_propuesto, 100 * sum(g.n_cancel_a)::numeric / nullif(sum(g.n_cancelados), 0) AS k20a_cancel_aerolinea_pct_propuesto, 100 * sum(g.n_cancel_b)::numeric / nullif(sum(g.n_cancelados), 0) AS k20b_cancel_clima_pct_propuesto, 100 * sum(g.n_cancel_c)::numeric / nullif(sum(g.n_cancelados), 0) AS k20c_cancel_nas_pct_propuesto, 100 * sum(g.n_cancel_d)::numeric / nullif(sum(g.n_cancelados), 0) AS k20d_cancel_seguridad_pct_propuesto, 100 * sum(g.n_retorno_puerta)::numeric / nullif(sum(g.n_b), 0) AS k21_retornos_puerta_pct_propuesto, sum(g.sum_retraso_llegada_min) AS k22_minutos_retraso_llegada_propuesto
FROM dw.agg_ruta_mensual g
JOIN dw.dim_fecha d ON d.fecha_key = g.mes_key
JOIN dw.dim_aerolinea a ON a.aerolinea_key = g.aerolinea_key
JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = g.aeropuerto_origen_key;

CREATE OR REPLACE VIEW publica.v_kpi_anual AS
SELECT d.anio AS anio, sum(g.n_b) AS n_b, sum(g.n_r) AS n_r, sum(g.n_p) AS n_p, sum(g.n_t) AS n_t, sum(g.n_s) AS n_s, sum(g.n_cancelados) AS n_cancelados, sum(g.n_desviados) AS n_desviados, sum(g.n_excluidos) AS n_excluidos, sum(g.n_filas) AS n_filas, sum(g.n_b) AS k01_volumen_b, sum(g.n_r) AS k02_llegadas_r, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_r), 0) AS k03_puntualidad_llegada_pct, 100 * sum(g.n_t)::numeric / nullif(sum(g.n_r), 0) AS k04_llegadas_retrasadas_pct, 100 * sum(g.n_cancelados)::numeric / nullif(sum(g.n_b), 0) AS k05_cancelaciones_pct, 100 * sum(g.n_desviados)::numeric / nullif(sum(g.n_b), 0) AS k06_desvios_pct, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_b), 0) AS k07_cumplimiento_programado_pct, sum(g.sum_retraso_llegada_min)::numeric / nullif(sum(g.n_r), 0) AS k08_demora_media_no_negativa_min, sum(g.sum_retraso_llegada)::numeric / nullif(sum(g.n_r), 0) AS k09_diferencia_media_con_signo_min, sum(g.sum_retraso_retrasados)::numeric / nullif(sum(g.n_t), 0) AS k10_severidad_media_retrasados_min, 100 * sum(g.n_s_puntual)::numeric / nullif(sum(g.n_s), 0) AS k12_puntualidad_salida_pct_propuesto, sum(g.sum_retraso_salida_min)::numeric / nullif(sum(g.n_s), 0) AS k13_demora_media_salida_min_propuesto, 100 * sum(g.n_anticipados)::numeric / nullif(sum(g.n_r), 0) AS k14_llegadas_anticipadas_pct_propuesto, 100 * sum(g.n_severos)::numeric / nullif(sum(g.n_r), 0) AS k15_retrasos_severos_pct_propuesto, sum(g.sum_taxi_out)::numeric / nullif(sum(g.n_taxi_out), 0) AS k17_rodaje_salida_medio_min_propuesto, sum(g.sum_diferencia_duracion)::numeric / nullif(sum(g.n_duracion_eval), 0) AS k18_diferencia_duracion_min_propuesto, sum(g.sum_recuperacion)::numeric / nullif(sum(g.n_recuperacion_eval), 0) AS k19_recuperacion_en_vuelo_min_propuesto, 100 * sum(g.n_cancel_a)::numeric / nullif(sum(g.n_cancelados), 0) AS k20a_cancel_aerolinea_pct_propuesto, 100 * sum(g.n_cancel_b)::numeric / nullif(sum(g.n_cancelados), 0) AS k20b_cancel_clima_pct_propuesto, 100 * sum(g.n_cancel_c)::numeric / nullif(sum(g.n_cancelados), 0) AS k20c_cancel_nas_pct_propuesto, 100 * sum(g.n_cancel_d)::numeric / nullif(sum(g.n_cancelados), 0) AS k20d_cancel_seguridad_pct_propuesto, 100 * sum(g.n_retorno_puerta)::numeric / nullif(sum(g.n_b), 0) AS k21_retornos_puerta_pct_propuesto, sum(g.sum_retraso_llegada_min) AS k22_minutos_retraso_llegada_propuesto
FROM dw.agg_ruta_mensual g
JOIN dw.dim_fecha d ON d.fecha_key = g.mes_key
JOIN dw.dim_aerolinea a ON a.aerolinea_key = g.aerolinea_key
JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = g.aeropuerto_origen_key
GROUP BY d.anio;

CREATE OR REPLACE VIEW publica.v_kpi_mensual AS
SELECT d.anio_mes AS anio_mes, sum(g.n_b) AS n_b, sum(g.n_r) AS n_r, sum(g.n_p) AS n_p, sum(g.n_t) AS n_t, sum(g.n_s) AS n_s, sum(g.n_cancelados) AS n_cancelados, sum(g.n_desviados) AS n_desviados, sum(g.n_excluidos) AS n_excluidos, sum(g.n_filas) AS n_filas, sum(g.n_b) AS k01_volumen_b, sum(g.n_r) AS k02_llegadas_r, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_r), 0) AS k03_puntualidad_llegada_pct, 100 * sum(g.n_t)::numeric / nullif(sum(g.n_r), 0) AS k04_llegadas_retrasadas_pct, 100 * sum(g.n_cancelados)::numeric / nullif(sum(g.n_b), 0) AS k05_cancelaciones_pct, 100 * sum(g.n_desviados)::numeric / nullif(sum(g.n_b), 0) AS k06_desvios_pct, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_b), 0) AS k07_cumplimiento_programado_pct, sum(g.sum_retraso_llegada_min)::numeric / nullif(sum(g.n_r), 0) AS k08_demora_media_no_negativa_min, sum(g.sum_retraso_llegada)::numeric / nullif(sum(g.n_r), 0) AS k09_diferencia_media_con_signo_min, sum(g.sum_retraso_retrasados)::numeric / nullif(sum(g.n_t), 0) AS k10_severidad_media_retrasados_min, 100 * sum(g.n_s_puntual)::numeric / nullif(sum(g.n_s), 0) AS k12_puntualidad_salida_pct_propuesto, sum(g.sum_retraso_salida_min)::numeric / nullif(sum(g.n_s), 0) AS k13_demora_media_salida_min_propuesto, 100 * sum(g.n_anticipados)::numeric / nullif(sum(g.n_r), 0) AS k14_llegadas_anticipadas_pct_propuesto, 100 * sum(g.n_severos)::numeric / nullif(sum(g.n_r), 0) AS k15_retrasos_severos_pct_propuesto, sum(g.sum_taxi_out)::numeric / nullif(sum(g.n_taxi_out), 0) AS k17_rodaje_salida_medio_min_propuesto, sum(g.sum_diferencia_duracion)::numeric / nullif(sum(g.n_duracion_eval), 0) AS k18_diferencia_duracion_min_propuesto, sum(g.sum_recuperacion)::numeric / nullif(sum(g.n_recuperacion_eval), 0) AS k19_recuperacion_en_vuelo_min_propuesto, 100 * sum(g.n_cancel_a)::numeric / nullif(sum(g.n_cancelados), 0) AS k20a_cancel_aerolinea_pct_propuesto, 100 * sum(g.n_cancel_b)::numeric / nullif(sum(g.n_cancelados), 0) AS k20b_cancel_clima_pct_propuesto, 100 * sum(g.n_cancel_c)::numeric / nullif(sum(g.n_cancelados), 0) AS k20c_cancel_nas_pct_propuesto, 100 * sum(g.n_cancel_d)::numeric / nullif(sum(g.n_cancelados), 0) AS k20d_cancel_seguridad_pct_propuesto, 100 * sum(g.n_retorno_puerta)::numeric / nullif(sum(g.n_b), 0) AS k21_retornos_puerta_pct_propuesto, sum(g.sum_retraso_llegada_min) AS k22_minutos_retraso_llegada_propuesto
FROM dw.agg_ruta_mensual g
JOIN dw.dim_fecha d ON d.fecha_key = g.mes_key
JOIN dw.dim_aerolinea a ON a.aerolinea_key = g.aerolinea_key
JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = g.aeropuerto_origen_key
GROUP BY d.anio_mes;

CREATE OR REPLACE VIEW publica.v_kpi_periodo_comparacion AS
SELECT d.periodo_comparacion AS periodo_comparacion, sum(g.n_b) AS n_b, sum(g.n_r) AS n_r, sum(g.n_p) AS n_p, sum(g.n_t) AS n_t, sum(g.n_s) AS n_s, sum(g.n_cancelados) AS n_cancelados, sum(g.n_desviados) AS n_desviados, sum(g.n_excluidos) AS n_excluidos, sum(g.n_filas) AS n_filas, sum(g.n_b) AS k01_volumen_b, sum(g.n_r) AS k02_llegadas_r, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_r), 0) AS k03_puntualidad_llegada_pct, 100 * sum(g.n_t)::numeric / nullif(sum(g.n_r), 0) AS k04_llegadas_retrasadas_pct, 100 * sum(g.n_cancelados)::numeric / nullif(sum(g.n_b), 0) AS k05_cancelaciones_pct, 100 * sum(g.n_desviados)::numeric / nullif(sum(g.n_b), 0) AS k06_desvios_pct, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_b), 0) AS k07_cumplimiento_programado_pct, sum(g.sum_retraso_llegada_min)::numeric / nullif(sum(g.n_r), 0) AS k08_demora_media_no_negativa_min, sum(g.sum_retraso_llegada)::numeric / nullif(sum(g.n_r), 0) AS k09_diferencia_media_con_signo_min, sum(g.sum_retraso_retrasados)::numeric / nullif(sum(g.n_t), 0) AS k10_severidad_media_retrasados_min, 100 * sum(g.n_s_puntual)::numeric / nullif(sum(g.n_s), 0) AS k12_puntualidad_salida_pct_propuesto, sum(g.sum_retraso_salida_min)::numeric / nullif(sum(g.n_s), 0) AS k13_demora_media_salida_min_propuesto, 100 * sum(g.n_anticipados)::numeric / nullif(sum(g.n_r), 0) AS k14_llegadas_anticipadas_pct_propuesto, 100 * sum(g.n_severos)::numeric / nullif(sum(g.n_r), 0) AS k15_retrasos_severos_pct_propuesto, sum(g.sum_taxi_out)::numeric / nullif(sum(g.n_taxi_out), 0) AS k17_rodaje_salida_medio_min_propuesto, sum(g.sum_diferencia_duracion)::numeric / nullif(sum(g.n_duracion_eval), 0) AS k18_diferencia_duracion_min_propuesto, sum(g.sum_recuperacion)::numeric / nullif(sum(g.n_recuperacion_eval), 0) AS k19_recuperacion_en_vuelo_min_propuesto, 100 * sum(g.n_cancel_a)::numeric / nullif(sum(g.n_cancelados), 0) AS k20a_cancel_aerolinea_pct_propuesto, 100 * sum(g.n_cancel_b)::numeric / nullif(sum(g.n_cancelados), 0) AS k20b_cancel_clima_pct_propuesto, 100 * sum(g.n_cancel_c)::numeric / nullif(sum(g.n_cancelados), 0) AS k20c_cancel_nas_pct_propuesto, 100 * sum(g.n_cancel_d)::numeric / nullif(sum(g.n_cancelados), 0) AS k20d_cancel_seguridad_pct_propuesto, 100 * sum(g.n_retorno_puerta)::numeric / nullif(sum(g.n_b), 0) AS k21_retornos_puerta_pct_propuesto, sum(g.sum_retraso_llegada_min) AS k22_minutos_retraso_llegada_propuesto
FROM dw.agg_ruta_mensual g
JOIN dw.dim_fecha d ON d.fecha_key = g.mes_key
JOIN dw.dim_aerolinea a ON a.aerolinea_key = g.aerolinea_key
JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = g.aeropuerto_origen_key
GROUP BY d.periodo_comparacion;

CREATE OR REPLACE VIEW publica.v_kpi_anual_aerolinea AS
SELECT d.anio AS anio, a.codigo_aerolinea AS codigo_aerolinea, a.nombre_actual AS aerolinea, sum(g.n_b) AS n_b, sum(g.n_r) AS n_r, sum(g.n_p) AS n_p, sum(g.n_t) AS n_t, sum(g.n_s) AS n_s, sum(g.n_cancelados) AS n_cancelados, sum(g.n_desviados) AS n_desviados, sum(g.n_excluidos) AS n_excluidos, sum(g.n_filas) AS n_filas, sum(g.n_b) AS k01_volumen_b, sum(g.n_r) AS k02_llegadas_r, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_r), 0) AS k03_puntualidad_llegada_pct, 100 * sum(g.n_t)::numeric / nullif(sum(g.n_r), 0) AS k04_llegadas_retrasadas_pct, 100 * sum(g.n_cancelados)::numeric / nullif(sum(g.n_b), 0) AS k05_cancelaciones_pct, 100 * sum(g.n_desviados)::numeric / nullif(sum(g.n_b), 0) AS k06_desvios_pct, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_b), 0) AS k07_cumplimiento_programado_pct, sum(g.sum_retraso_llegada_min)::numeric / nullif(sum(g.n_r), 0) AS k08_demora_media_no_negativa_min, sum(g.sum_retraso_llegada)::numeric / nullif(sum(g.n_r), 0) AS k09_diferencia_media_con_signo_min, sum(g.sum_retraso_retrasados)::numeric / nullif(sum(g.n_t), 0) AS k10_severidad_media_retrasados_min, 100 * sum(g.n_s_puntual)::numeric / nullif(sum(g.n_s), 0) AS k12_puntualidad_salida_pct_propuesto, sum(g.sum_retraso_salida_min)::numeric / nullif(sum(g.n_s), 0) AS k13_demora_media_salida_min_propuesto, 100 * sum(g.n_anticipados)::numeric / nullif(sum(g.n_r), 0) AS k14_llegadas_anticipadas_pct_propuesto, 100 * sum(g.n_severos)::numeric / nullif(sum(g.n_r), 0) AS k15_retrasos_severos_pct_propuesto, sum(g.sum_taxi_out)::numeric / nullif(sum(g.n_taxi_out), 0) AS k17_rodaje_salida_medio_min_propuesto, sum(g.sum_diferencia_duracion)::numeric / nullif(sum(g.n_duracion_eval), 0) AS k18_diferencia_duracion_min_propuesto, sum(g.sum_recuperacion)::numeric / nullif(sum(g.n_recuperacion_eval), 0) AS k19_recuperacion_en_vuelo_min_propuesto, 100 * sum(g.n_cancel_a)::numeric / nullif(sum(g.n_cancelados), 0) AS k20a_cancel_aerolinea_pct_propuesto, 100 * sum(g.n_cancel_b)::numeric / nullif(sum(g.n_cancelados), 0) AS k20b_cancel_clima_pct_propuesto, 100 * sum(g.n_cancel_c)::numeric / nullif(sum(g.n_cancelados), 0) AS k20c_cancel_nas_pct_propuesto, 100 * sum(g.n_cancel_d)::numeric / nullif(sum(g.n_cancelados), 0) AS k20d_cancel_seguridad_pct_propuesto, 100 * sum(g.n_retorno_puerta)::numeric / nullif(sum(g.n_b), 0) AS k21_retornos_puerta_pct_propuesto, sum(g.sum_retraso_llegada_min) AS k22_minutos_retraso_llegada_propuesto
FROM dw.agg_ruta_mensual g
JOIN dw.dim_fecha d ON d.fecha_key = g.mes_key
JOIN dw.dim_aerolinea a ON a.aerolinea_key = g.aerolinea_key
JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = g.aeropuerto_origen_key
GROUP BY d.anio, a.codigo_aerolinea, a.nombre_actual;

CREATE OR REPLACE VIEW publica.v_kpi_anual_origen AS
SELECT d.anio AS anio, o.airport_id AS origen_airport_id, o.codigo_aeropuerto AS origen_codigo, sum(g.n_b) AS n_b, sum(g.n_r) AS n_r, sum(g.n_p) AS n_p, sum(g.n_t) AS n_t, sum(g.n_s) AS n_s, sum(g.n_cancelados) AS n_cancelados, sum(g.n_desviados) AS n_desviados, sum(g.n_excluidos) AS n_excluidos, sum(g.n_filas) AS n_filas, sum(g.n_b) AS k01_volumen_b, sum(g.n_r) AS k02_llegadas_r, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_r), 0) AS k03_puntualidad_llegada_pct, 100 * sum(g.n_t)::numeric / nullif(sum(g.n_r), 0) AS k04_llegadas_retrasadas_pct, 100 * sum(g.n_cancelados)::numeric / nullif(sum(g.n_b), 0) AS k05_cancelaciones_pct, 100 * sum(g.n_desviados)::numeric / nullif(sum(g.n_b), 0) AS k06_desvios_pct, 100 * sum(g.n_p)::numeric / nullif(sum(g.n_b), 0) AS k07_cumplimiento_programado_pct, sum(g.sum_retraso_llegada_min)::numeric / nullif(sum(g.n_r), 0) AS k08_demora_media_no_negativa_min, sum(g.sum_retraso_llegada)::numeric / nullif(sum(g.n_r), 0) AS k09_diferencia_media_con_signo_min, sum(g.sum_retraso_retrasados)::numeric / nullif(sum(g.n_t), 0) AS k10_severidad_media_retrasados_min, 100 * sum(g.n_s_puntual)::numeric / nullif(sum(g.n_s), 0) AS k12_puntualidad_salida_pct_propuesto, sum(g.sum_retraso_salida_min)::numeric / nullif(sum(g.n_s), 0) AS k13_demora_media_salida_min_propuesto, 100 * sum(g.n_anticipados)::numeric / nullif(sum(g.n_r), 0) AS k14_llegadas_anticipadas_pct_propuesto, 100 * sum(g.n_severos)::numeric / nullif(sum(g.n_r), 0) AS k15_retrasos_severos_pct_propuesto, sum(g.sum_taxi_out)::numeric / nullif(sum(g.n_taxi_out), 0) AS k17_rodaje_salida_medio_min_propuesto, sum(g.sum_diferencia_duracion)::numeric / nullif(sum(g.n_duracion_eval), 0) AS k18_diferencia_duracion_min_propuesto, sum(g.sum_recuperacion)::numeric / nullif(sum(g.n_recuperacion_eval), 0) AS k19_recuperacion_en_vuelo_min_propuesto, 100 * sum(g.n_cancel_a)::numeric / nullif(sum(g.n_cancelados), 0) AS k20a_cancel_aerolinea_pct_propuesto, 100 * sum(g.n_cancel_b)::numeric / nullif(sum(g.n_cancelados), 0) AS k20b_cancel_clima_pct_propuesto, 100 * sum(g.n_cancel_c)::numeric / nullif(sum(g.n_cancelados), 0) AS k20c_cancel_nas_pct_propuesto, 100 * sum(g.n_cancel_d)::numeric / nullif(sum(g.n_cancelados), 0) AS k20d_cancel_seguridad_pct_propuesto, 100 * sum(g.n_retorno_puerta)::numeric / nullif(sum(g.n_b), 0) AS k21_retornos_puerta_pct_propuesto, sum(g.sum_retraso_llegada_min) AS k22_minutos_retraso_llegada_propuesto
FROM dw.agg_ruta_mensual g
JOIN dw.dim_fecha d ON d.fecha_key = g.mes_key
JOIN dw.dim_aerolinea a ON a.aerolinea_key = g.aerolinea_key
JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = g.aeropuerto_origen_key
GROUP BY d.anio, o.airport_id, o.codigo_aeropuerto;
