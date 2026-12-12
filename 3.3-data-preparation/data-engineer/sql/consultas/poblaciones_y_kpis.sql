-- SQL de referencia: poblaciones B, R y S y KPIs K01–K22 (PostgreSQL, base bts_vuelos). Solo lectura.
-- Las poblaciones ya están materializadas como banderas en cada fila (curado.vuelo y dw.fact_vuelos):
--   B = elegible_b   R = elegible_r   S = elegible_s
-- B y R y los KPIs K01–K11 son los del contrato del Data Administrator (versión 1.1). S y las definiciones K12–K22
-- (del BI) fueron aceptadas por el Data Administrator para validación técnica en la revisión 1.2; su aceptación final
-- depende de las pruebas del tablero. Por eso las columnas de las vistas conservan el sufijo _propuesto.
-- B se obtiene SIEMPRE con la bandera, nunca restando conteos de motivos: una fila puede acumular varios motivos.
-- Conteos de control 2011–2021: total 66.794.677 | B 66.794.655 | R 65.347.021 | S 65.502.198.
-- Las fórmulas son las mismas de las vistas publica.v_kpi_* (src/bts_etl/publicacion.py, FORMULAS_KPI): cociente de
-- sumas sobre dw.agg_ruta_mensual, con NULLIF en cada denominador (denominador cero -> NULL). K11 (mediana) y K16
-- (cuotas por causa) tienen su propio agregado. Los agregados son idénticos al detalle (TC17, CG16).

-- 1) Poblaciones globales desde el detalle (recorre fact_vuelos completo: 13 GB; usar solo para conciliar)
SELECT count(*)                          AS total,
       count(*) FILTER (WHERE elegible_b) AS n_b,
       count(*) FILTER (WHERE elegible_r) AS n_r,
       count(*) FILTER (WHERE elegible_s) AS n_s
FROM dw.fact_vuelos;

-- 2) Poblaciones por periodo desde los agregados (instantáneo; mismo resultado que el detalle)
SELECT mes_key / 100 AS periodo, sum(n_filas) AS total, sum(n_b) AS n_b, sum(n_r) AS n_r, sum(n_s) AS n_s
FROM dw.agg_ruta_mensual GROUP BY 1 ORDER BY 1;

-- 3) Un periodo desde el detalle (lee una sola partición gracias al rango de vuelo_id)
SELECT count(*) FILTER (WHERE elegible_b) AS n_b, count(*) FILTER (WHERE elegible_r) AS n_r, count(*) FILTER (WHERE elegible_s) AS n_s
FROM dw.fact_vuelos WHERE vuelo_id BETWEEN 201907 * 10000000::bigint AND 201907 * 10000000::bigint + 9999999;

-- 4) Motivos de exclusión: conteos por motivo (SE SUPERPONEN; no se suman) y conciliación por fila
SELECT m AS motivo, count(*) AS filas
FROM dw.fact_vuelos f, unnest(f.motivos_exclusion) m
WHERE f.vuelo_id BETWEEN 201705 * 10000000::bigint AND 201705 * 10000000::bigint + 9999999
GROUP BY 1 ORDER BY 2 DESC;
--    N − N_B = filas con al menos un motivo de B (no la suma de motivos):
SELECT sum(n_filas) - sum(n_b) AS fuera_de_b, sum(n_b) - sum(n_r) AS b_fuera_de_r FROM dw.agg_ruta_mensual;   -- 22 y 1.447.634

-- 5) KPIs K01–K10 y K12–K22 (salvo K16) como cociente de sumas sobre los agregados. Para filtrar se agrega un WHERE
--    sobre mes_key, aerolinea_key o los aeropuertos (aquí, 2011–2021 completo; para 2019: mes_key BETWEEN 20190101 AND 20191231).
SELECT sum(n_b)                                                                    AS k01_volumen_b,                 -- N_B
       sum(n_r)                                                                    AS k02_llegadas_r,                -- N_R
       round(100.0 * sum(n_p) / nullif(sum(n_r), 0), 2)                            AS k03_puntualidad_llegada_pct,   -- N_P / N_R
       round(100.0 * sum(n_t) / nullif(sum(n_r), 0), 2)                            AS k04_llegadas_retrasadas_pct,   -- N_T / N_R
       round(100.0 * sum(n_cancelados) / nullif(sum(n_b), 0), 2)                   AS k05_cancelaciones_pct,         -- cancelados de B / N_B
       round(100.0 * sum(n_desviados) / nullif(sum(n_b), 0), 2)                    AS k06_desvios_pct,               -- desviados de B / N_B
       round(100.0 * sum(n_p) / nullif(sum(n_b), 0), 2)                            AS k07_cumplimiento_programado_pct, -- N_P / N_B
       round(sum(sum_retraso_llegada_min)::numeric / nullif(sum(n_r), 0), 2)       AS k08_demora_media_min,          -- ArrDelayMinutes en R / N_R
       round(sum(sum_retraso_llegada)::numeric / nullif(sum(n_r), 0), 2)           AS k09_diferencia_media_min,      -- ArrDelay en R / N_R
       round(sum(sum_retraso_retrasados)::numeric / nullif(sum(n_t), 0), 2)        AS k10_severidad_media_min,       -- ArrDelay retrasados / N_T
       round(100.0 * sum(n_s_puntual) / nullif(sum(n_s), 0), 2)                    AS k12_puntualidad_salida_pct,    -- S con DepDelay < 15 / N_S
       round(sum(sum_retraso_salida_min)::numeric / nullif(sum(n_s), 0), 2)        AS k13_demora_media_salida_min,   -- DepDelayMinutes en S / N_S
       round(100.0 * sum(n_anticipados) / nullif(sum(n_r), 0), 2)                  AS k14_llegadas_anticipadas_pct,  -- R con ArrDelay < 0 / N_R
       round(100.0 * sum(n_severos) / nullif(sum(n_r), 0), 2)                      AS k15_retrasos_180_pct,          -- R con ArrDelay >= 180 / N_R
       round(sum(sum_taxi_out)::numeric / nullif(sum(n_taxi_out), 0), 2)           AS k17_rodaje_salida_min,         -- TaxiOut en S con TaxiOut > 0
       round(sum(sum_diferencia_duracion)::numeric / nullif(sum(n_duracion_eval), 0), 2) AS k18_real_menos_programada_min, -- R con ambas duraciones > 0
       round(sum(sum_recuperacion)::numeric / nullif(sum(n_recuperacion_eval), 0), 2)    AS k19_recuperacion_en_vuelo_min, -- DepDelay − ArrDelay en R
       round(100.0 * sum(n_cancel_a) / nullif(sum(n_cancelados), 0), 2)            AS k20a_cancel_aerolinea_pct,     -- código A / cancelados de B
       round(100.0 * sum(n_cancel_b) / nullif(sum(n_cancelados), 0), 2)            AS k20b_cancel_clima_pct,
       round(100.0 * sum(n_cancel_c) / nullif(sum(n_cancelados), 0), 2)            AS k20c_cancel_nas_pct,
       round(100.0 * sum(n_cancel_d) / nullif(sum(n_cancelados), 0), 2)            AS k20d_cancel_seguridad_pct,
       round(100.0 * sum(n_retorno_puerta) / nullif(sum(n_b), 0), 2)              AS k21_retornos_puerta_pct,       -- B con FirstDepTime / N_B
       sum(sum_retraso_llegada_min)                                                AS k22_minutos_retraso_llegada    -- Σ ArrDelayMinutes en R
FROM dw.agg_ruta_mensual;

-- 6) K11 (mediana de ArrDelay en R retrasada). No es aditiva: nunca se suman ni promedian medianas. Se lee de
--    dw.agg_mediana en sus niveles precalculados (total, anio, anio_aerolinea, anio_origen, anio_destino, mes) ...
SELECT nivel, clave_nivel, periodo, mediana_retraso_retrasados AS k11_mediana_min, n_t
FROM dw.agg_mediana WHERE nivel IN ('total', 'anio') ORDER BY nivel DESC, periodo;
--    ... o, para cualquier otro filtro, se calcula la mediana real sobre el detalle (aquí, julio de 2019: una partición)
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY retraso_llegada) AS k11_mediana_min, count(*) AS n_t
FROM dw.fact_vuelos
WHERE vuelo_id BETWEEN 201907 * 10000000::bigint AND 201907 * 10000000::bigint + 9999999 AND elegible_r AND retraso_llegada >= 15;

-- 7) K16 (cuota de minutos por causa): denominador = minutos de las cinco causas del mismo filtro (no hay «total de la celda»)
SELECT causa, sum(minutos) AS minutos,
       round(100.0 * sum(minutos) / nullif(sum(sum(minutos)) OVER (), 0), 2) AS k16_cuota_pct
FROM dw.agg_causas_mensual GROUP BY causa ORDER BY 2 DESC;

-- 8) Conciliación: los KPIs del punto 5 calculados aquí frente a la vista publicada publica.v_kpi_global
--    (debe devolver 0 diferencias; la vista no redondea, por eso se compara con tolerancia 1e-9)
WITH a AS (SELECT 100.0 * sum(n_anticipados) / nullif(sum(n_r), 0) AS k14, 100.0 * sum(n_severos) / nullif(sum(n_r), 0) AS k15,
                  sum(sum_taxi_out)::numeric / nullif(sum(n_taxi_out), 0) AS k17,
                  sum(sum_diferencia_duracion)::numeric / nullif(sum(n_duracion_eval), 0) AS k18,
                  sum(sum_recuperacion)::numeric / nullif(sum(n_recuperacion_eval), 0) AS k19,
                  100.0 * sum(n_cancel_d) / nullif(sum(n_cancelados), 0) AS k20d,
                  100.0 * sum(n_retorno_puerta) / nullif(sum(n_b), 0) AS k21, sum(sum_retraso_llegada_min) AS k22
           FROM dw.agg_ruta_mensual)
SELECT (abs(a.k14 - v.k14_llegadas_anticipadas_pct_propuesto) > 1e-9)::int + (abs(a.k15 - v.k15_retrasos_severos_pct_propuesto) > 1e-9)::int
     + (abs(a.k17 - v.k17_rodaje_salida_medio_min_propuesto) > 1e-9)::int + (abs(a.k18 - v.k18_diferencia_duracion_min_propuesto) > 1e-9)::int
     + (abs(a.k19 - v.k19_recuperacion_en_vuelo_min_propuesto) > 1e-9)::int + (abs(a.k20d - v.k20d_cancel_seguridad_pct_propuesto) > 1e-9)::int
     + (abs(a.k21 - v.k21_retornos_puerta_pct_propuesto) > 1e-9)::int + (a.k22 <> v.k22_minutos_retraso_llegada_propuesto)::int AS diferencias
FROM a, publica.v_kpi_global v;

-- 9) Conciliación detalle = agregados para K14–K22 en un mes (lee una partición de fact_vuelos)
WITH d AS (SELECT count(*) FILTER (WHERE elegible_r AND retraso_llegada < 0) AS n_anticipados,
                  count(*) FILTER (WHERE elegible_r AND retraso_llegada >= 180) AS n_severos,
                  coalesce(sum(taxi_out) FILTER (WHERE elegible_s AND taxi_out > 0), 0) AS sum_taxi_out,
                  count(diferencia_duracion) AS n_duracion_eval, coalesce(sum(diferencia_duracion), 0) AS sum_diferencia_duracion,
                  count(recuperacion_en_vuelo) AS n_recuperacion_eval, coalesce(sum(recuperacion_en_vuelo), 0) AS sum_recuperacion,
                  count(*) FILTER (WHERE elegible_b AND estado_vuelo_key = 5) AS n_cancel_d,
                  count(*) FILTER (WHERE elegible_b AND es_retorno_puerta = 1) AS n_retorno_puerta,
                  coalesce(sum(retraso_llegada_min) FILTER (WHERE elegible_r), 0) AS sum_retraso_llegada_min
           FROM dw.fact_vuelos WHERE vuelo_id BETWEEN 201907 * 10000000::bigint AND 201907 * 10000000::bigint + 9999999),
     a AS (SELECT sum(n_anticipados) n_anticipados, sum(n_severos) n_severos, sum(sum_taxi_out) sum_taxi_out, sum(n_duracion_eval) n_duracion_eval,
                  sum(sum_diferencia_duracion) sum_diferencia_duracion, sum(n_recuperacion_eval) n_recuperacion_eval,
                  sum(sum_recuperacion) sum_recuperacion, sum(n_cancel_d) n_cancel_d, sum(n_retorno_puerta) n_retorno_puerta,
                  sum(sum_retraso_llegada_min) sum_retraso_llegada_min
           FROM dw.agg_ruta_mensual WHERE mes_key = 20190701)
SELECT (d.n_anticipados, d.n_severos, d.sum_taxi_out, d.n_duracion_eval, d.sum_diferencia_duracion, d.n_recuperacion_eval,
        d.sum_recuperacion, d.n_cancel_d, d.n_retorno_puerta, d.sum_retraso_llegada_min)
     = (a.n_anticipados, a.n_severos, a.sum_taxi_out, a.n_duracion_eval, a.sum_diferencia_duracion, a.n_recuperacion_eval,
        a.sum_recuperacion, a.n_cancel_d, a.n_retorno_puerta, a.sum_retraso_llegada_min) AS detalle_igual_agregado
FROM d, a;

-- 10) Conciliación detalle = agregados por periodo (TC17), con las tres poblaciones (recorre fact_vuelos completo)
WITH d AS (SELECT periodo, count(*) FILTER (WHERE elegible_b) b, count(*) FILTER (WHERE elegible_r) r, count(*) FILTER (WHERE elegible_s) s
           FROM dw.fact_vuelos GROUP BY 1),
     a AS (SELECT mes_key / 100 AS periodo, sum(n_b) b, sum(n_r) r, sum(n_s) s FROM dw.agg_ruta_mensual GROUP BY 1)
SELECT count(*) AS periodos, count(*) FILTER (WHERE d.b = a.b AND d.r = a.r AND d.s = a.s) AS periodos_iguales
FROM d FULL JOIN a USING (periodo);
