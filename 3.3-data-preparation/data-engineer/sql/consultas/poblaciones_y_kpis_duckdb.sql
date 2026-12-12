-- SQL de referencia para los archivos Parquet (DuckDB, sin PostgreSQL). Ejecutar desde la carpeta raíz del paquete de consumo
-- (Data_Engineering_Datos_Consumo o la carpeta data/ del repositorio). En Data_Engineering_Grupo_3.zip los agregados y vistas
-- están en datos/modelo_dimensional/{agregados,indicadores}/ en lugar de datos/bi/{agregados,indicadores}/.
-- Nombres de las banderas: descriptivo elegible_b / elegible_r / elegible_s_propuesta_bi;
-- predictivo elegible_B / elegible_R (sin S); fact_vuelos elegible_b / elegible_r / elegible_s.
-- B y R y K01–K11: contrato del Data Administrator 1.1. S y las definiciones K12–K22 (del BI): aceptadas por el Data
-- Administrator para validación técnica en la revisión 1.2; la aceptación final depende de las pruebas del tablero
-- (por eso las columnas de las vistas conservan el sufijo _propuesto y el descriptivo el nombre elegible_s_propuesta_bi).
-- B se calcula SIEMPRE con la bandera (los motivos de exclusión se superponen y no se restan).
-- Todas las divisiones usan NULLIF en el denominador (cero -> NULL). K11 es una mediana: se calcula sobre el detalle o se lee
-- de agg_mediana en sus niveles precalculados; nunca se suman ni promedian medianas.

-- 1) Poblaciones globales y por periodo desde el descriptivo (control: B 66.794.655, R 65.347.021, S 65.502.198)
SELECT periodo, count(*) AS total, count(*) FILTER (WHERE elegible_b) AS n_b, count(*) FILTER (WHERE elegible_r) AS n_r,
       count(*) FILTER (WHERE elegible_s_propuesta_bi) AS n_s
FROM read_parquet('datos/descriptivo/**/*.parquet') GROUP BY ROLLUP (periodo) ORDER BY periodo NULLS LAST;

-- 2) Población del modelo predictivo: R con horario programado completo (control: 65.347.019)
SELECT count(*) FILTER (WHERE "elegible_R") AS n_r, count(*) FILTER (WHERE "elegible_R" AND horario_programado_completo) AS n_r_horario_completo
FROM read_parquet('datos/predictivo/**/*.parquet');

-- 3) Motivos (se superponen): conteo por motivo y filas fuera de B
SELECT m AS motivo, count(*) FROM (SELECT unnest(motivos_exclusion) AS m FROM read_parquet('datos/descriptivo/**/*.parquet')) GROUP BY 1 ORDER BY 2 DESC;
SELECT count(*) FILTER (WHERE NOT elegible_b) AS fuera_de_b FROM read_parquet('datos/descriptivo/**/*.parquet');   -- 22

-- 4) K01–K22 desde el DETALLE para un filtro cualquiera (aquí, 2019). K16 se calcula en el punto 7.
SELECT count(*) FILTER (WHERE elegible_b) AS k01,
       count(*) FILTER (WHERE elegible_r) AS k02,
       round(100.0 * count(*) FILTER (WHERE elegible_r AND arr_delay < 15) / nullif(count(*) FILTER (WHERE elegible_r), 0), 2) AS k03,
       round(100.0 * count(*) FILTER (WHERE elegible_r AND arr_delay >= 15) / nullif(count(*) FILTER (WHERE elegible_r), 0), 2) AS k04,
       round(100.0 * count(*) FILTER (WHERE elegible_b AND cancelled = 1) / nullif(count(*) FILTER (WHERE elegible_b), 0), 2) AS k05,
       round(100.0 * count(*) FILTER (WHERE elegible_b AND diverted = 1) / nullif(count(*) FILTER (WHERE elegible_b), 0), 2) AS k06,
       round(100.0 * count(*) FILTER (WHERE elegible_r AND arr_delay < 15) / nullif(count(*) FILTER (WHERE elegible_b), 0), 2) AS k07,
       round(sum(arr_delay_minutes) FILTER (WHERE elegible_r) / nullif(count(*) FILTER (WHERE elegible_r), 0), 2) AS k08,
       round(sum(arr_delay) FILTER (WHERE elegible_r) / nullif(count(*) FILTER (WHERE elegible_r), 0), 2) AS k09,
       round(sum(arr_delay) FILTER (WHERE elegible_r AND arr_delay >= 15) / nullif(count(*) FILTER (WHERE elegible_r AND arr_delay >= 15), 0), 2) AS k10,
       median(arr_delay) FILTER (WHERE elegible_r AND arr_delay >= 15) AS k11,                         -- mediana real del detalle
       round(100.0 * count(*) FILTER (WHERE elegible_s_propuesta_bi AND dep_delay < 15) / nullif(count(*) FILTER (WHERE elegible_s_propuesta_bi), 0), 2) AS k12,
       round(sum(greatest(dep_delay, 0)) FILTER (WHERE elegible_s_propuesta_bi) / nullif(count(*) FILTER (WHERE elegible_s_propuesta_bi), 0), 2) AS k13,  -- DepDelayMinutes = max(DepDelay, 0) en S
       round(100.0 * count(*) FILTER (WHERE elegible_r AND arr_delay < 0) / nullif(count(*) FILTER (WHERE elegible_r), 0), 2) AS k14,
       round(100.0 * count(*) FILTER (WHERE elegible_r AND arr_delay >= 180) / nullif(count(*) FILTER (WHERE elegible_r), 0), 2) AS k15,
       round(sum(taxi_out) FILTER (WHERE elegible_s_propuesta_bi AND taxi_out > 0) / nullif(count(*) FILTER (WHERE elegible_s_propuesta_bi AND taxi_out > 0), 0), 2) AS k17,
       round(avg(actual_elapsed_time_an - crs_elapsed_time_an) FILTER (WHERE elegible_r), 2) AS k18,   -- *_an es nulo si la duración no es > 0
       round(avg(dep_delay - arr_delay) FILTER (WHERE elegible_r), 2) AS k19,
       round(100.0 * count(*) FILTER (WHERE elegible_b AND cancelled = 1 AND cancellation_code = 'A') / nullif(count(*) FILTER (WHERE elegible_b AND cancelled = 1), 0), 2) AS k20a,
       round(100.0 * count(*) FILTER (WHERE elegible_b AND cancelled = 1 AND cancellation_code = 'B') / nullif(count(*) FILTER (WHERE elegible_b AND cancelled = 1), 0), 2) AS k20b,
       round(100.0 * count(*) FILTER (WHERE elegible_b AND cancelled = 1 AND cancellation_code = 'C') / nullif(count(*) FILTER (WHERE elegible_b AND cancelled = 1), 0), 2) AS k20c,
       round(100.0 * count(*) FILTER (WHERE elegible_b AND cancelled = 1 AND cancellation_code = 'D') / nullif(count(*) FILTER (WHERE elegible_b AND cancelled = 1), 0), 2) AS k20d,
       round(100.0 * count(*) FILTER (WHERE elegible_b AND first_dep_time IS NOT NULL) / nullif(count(*) FILTER (WHERE elegible_b), 0), 2) AS k21,
       sum(arr_delay_minutes) FILTER (WHERE elegible_r) AS k22
FROM read_parquet('datos/descriptivo/**/*.parquet') WHERE year = 2019;

-- 5) Los mismos KPIs desde el agregado del tablero (cociente de sumas; deben coincidir con el punto 4, salvo K11)
SELECT sum(n_b) AS k01, sum(n_r) AS k02,
       round(100.0 * sum(n_p) / nullif(sum(n_r), 0), 2) AS k03, round(100.0 * sum(n_t) / nullif(sum(n_r), 0), 2) AS k04,
       round(100.0 * sum(n_cancelados) / nullif(sum(n_b), 0), 2) AS k05, round(100.0 * sum(n_desviados) / nullif(sum(n_b), 0), 2) AS k06,
       round(100.0 * sum(n_p) / nullif(sum(n_b), 0), 2) AS k07, round(sum(sum_retraso_llegada_min) / nullif(sum(n_r), 0), 2) AS k08,
       round(sum(sum_retraso_llegada) / nullif(sum(n_r), 0), 2) AS k09, round(sum(sum_retraso_retrasados) / nullif(sum(n_t), 0), 2) AS k10,
       round(100.0 * sum(n_s_puntual) / nullif(sum(n_s), 0), 2) AS k12, round(sum(sum_retraso_salida_min) / nullif(sum(n_s), 0), 2) AS k13,
       round(100.0 * sum(n_anticipados) / nullif(sum(n_r), 0), 2) AS k14, round(100.0 * sum(n_severos) / nullif(sum(n_r), 0), 2) AS k15,
       round(sum(sum_taxi_out) / nullif(sum(n_taxi_out), 0), 2) AS k17,
       round(sum(sum_diferencia_duracion) / nullif(sum(n_duracion_eval), 0), 2) AS k18,
       round(sum(sum_recuperacion) / nullif(sum(n_recuperacion_eval), 0), 2) AS k19,
       round(100.0 * sum(n_cancel_a) / nullif(sum(n_cancelados), 0), 2) AS k20a, round(100.0 * sum(n_cancel_b) / nullif(sum(n_cancelados), 0), 2) AS k20b,
       round(100.0 * sum(n_cancel_c) / nullif(sum(n_cancelados), 0), 2) AS k20c, round(100.0 * sum(n_cancel_d) / nullif(sum(n_cancelados), 0), 2) AS k20d,
       round(100.0 * sum(n_retorno_puerta) / nullif(sum(n_b), 0), 2) AS k21, sum(sum_retraso_llegada_min) AS k22
FROM read_parquet('datos/bi/agregados/agg_ruta_mensual.parquet') WHERE mes_key BETWEEN 20190101 AND 20191231;

-- 6) K11 desde los niveles precalculados (total, anio, anio_aerolinea, anio_origen, anio_destino, mes). Para otros filtros,
--    la mediana real del detalle (punto 4). El valor de 2019 debe ser igual a la mediana del punto 4.
SELECT nivel, clave_nivel, periodo, mediana_retraso_retrasados AS k11, n_t
FROM read_parquet('datos/bi/agregados/agg_mediana.parquet') WHERE nivel IN ('total', 'anio') ORDER BY nivel DESC, periodo;

-- 7) K16: cuota de minutos por causa (2019) desde el agregado y desde el detalle; denominador = minutos de las cinco causas
SELECT causa, sum(minutos) AS minutos, round(100.0 * sum(minutos) / nullif(sum(sum(minutos)) OVER (), 0), 2) AS k16
FROM read_parquet('datos/bi/agregados/agg_causas_mensual.parquet') WHERE mes_key BETWEEN 20190101 AND 20191231 GROUP BY causa ORDER BY 2 DESC;
SELECT causa, sum(minutos) AS minutos, round(100.0 * sum(minutos) / nullif(sum(sum(minutos)) OVER (), 0), 2) AS k16
FROM (SELECT unnest(['aerolinea', 'clima', 'nas', 'seguridad', 'avion_tardio']) AS causa,
             unnest([carrier_delay, weather_delay, nas_delay, security_delay, late_aircraft_delay]) AS minutos
      FROM read_parquet('datos/descriptivo/**/*.parquet') WHERE year = 2019 AND causas_evaluables)
GROUP BY causa ORDER BY 2 DESC;

-- 8) Conciliación del agregado con la vista publicada v_kpi_global (2011–2021): debe devolver 0 diferencias
WITH a AS (SELECT 100.0 * sum(n_anticipados) / nullif(sum(n_r), 0) AS k14, 100.0 * sum(n_severos) / nullif(sum(n_r), 0) AS k15,
                  sum(sum_taxi_out) / nullif(sum(n_taxi_out), 0) AS k17, sum(sum_diferencia_duracion) / nullif(sum(n_duracion_eval), 0) AS k18,
                  sum(sum_recuperacion) / nullif(sum(n_recuperacion_eval), 0) AS k19, 100.0 * sum(n_cancel_d) / nullif(sum(n_cancelados), 0) AS k20d,
                  100.0 * sum(n_retorno_puerta) / nullif(sum(n_b), 0) AS k21, sum(sum_retraso_llegada_min) AS k22
           FROM read_parquet('datos/bi/agregados/agg_ruta_mensual.parquet'))
SELECT (abs(a.k14 - v.k14_llegadas_anticipadas_pct_propuesto) > 1e-9)::int + (abs(a.k15 - v.k15_retrasos_severos_pct_propuesto) > 1e-9)::int
     + (abs(a.k17 - v.k17_rodaje_salida_medio_min_propuesto) > 1e-9)::int + (abs(a.k18 - v.k18_diferencia_duracion_min_propuesto) > 1e-9)::int
     + (abs(a.k19 - v.k19_recuperacion_en_vuelo_min_propuesto) > 1e-9)::int + (abs(a.k20d - v.k20d_cancel_seguridad_pct_propuesto) > 1e-9)::int
     + (abs(a.k21 - v.k21_retornos_puerta_pct_propuesto) > 1e-9)::int + (a.k22 <> v.k22_minutos_retraso_llegada_propuesto)::int AS diferencias
FROM a, read_parquet('datos/bi/indicadores/v_kpi_global.parquet') v;
