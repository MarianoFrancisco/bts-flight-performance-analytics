-- VERSION_LOGICA: agregados-1.0.0
-- PLANTILLA: agregados desde dw.fact_vuelos (nunca desde los CSV). Los mensuales guardan numeradores y denominadores
-- aditivos; agg_mediana guarda medianas por nivel, calculadas sobre el detalle (no aditivas).
-- __VC__ / __VR__: versiones de datos y reglas. Se reconstruyen completos (TRUNCATE + INSERT) en una transacción.
TRUNCATE dw.agg_ruta_mensual, dw.agg_distribucion_mensual, dw.agg_causas_mensual, dw.agg_mediana, dw.agg_segmentos_mensual;

-- Vista temporal (no copia los hechos): cada agregado recorre dw.fact_vuelos con escaneo paralelo.
CREATE TEMP VIEW t_f AS
SELECT CASE WHEN f.fecha_key = -1 THEN -1 ELSE (f.fecha_key / 100) * 100 + 1 END AS mes_key, f.*
FROM dw.fact_vuelos f;

INSERT INTO dw.agg_ruta_mensual
SELECT mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key,
       count(*), count(*) FILTER (WHERE elegible_b), count(*) FILTER (WHERE elegible_r),
       count(*) FILTER (WHERE elegible_r AND retraso_llegada < 15), count(*) FILTER (WHERE elegible_r AND retraso_llegada >= 15),
       count(*) FILTER (WHERE elegible_s), count(*) FILTER (WHERE elegible_s AND retraso_salida < 15),
       count(*) FILTER (WHERE elegible_b AND cancelado = 1), count(*) FILTER (WHERE elegible_b AND desviado = 1),
       count(*) FILTER (WHERE NOT elegible_b),
       coalesce(sum(retraso_llegada) FILTER (WHERE elegible_r), 0),
       coalesce(sum(retraso_llegada_min) FILTER (WHERE elegible_r), 0),
       coalesce(sum(retraso_llegada) FILTER (WHERE elegible_r AND retraso_llegada >= 15), 0),
       count(*) FILTER (WHERE elegible_r AND retraso_llegada < 0), count(*) FILTER (WHERE elegible_r AND retraso_llegada >= 180),
       coalesce(sum(retraso_salida_min) FILTER (WHERE elegible_s), 0),
       count(*) FILTER (WHERE elegible_s AND taxi_out > 0), coalesce(sum(taxi_out) FILTER (WHERE elegible_s AND taxi_out > 0), 0),
       count(diferencia_duracion), coalesce(sum(diferencia_duracion), 0),
       count(recuperacion_en_vuelo), coalesce(sum(recuperacion_en_vuelo), 0),
       count(*) FILTER (WHERE elegible_b AND estado_vuelo_key = 2), count(*) FILTER (WHERE elegible_b AND estado_vuelo_key = 3),
       count(*) FILTER (WHERE elegible_b AND estado_vuelo_key = 4), count(*) FILTER (WHERE elegible_b AND estado_vuelo_key = 5),
       count(*) FILTER (WHERE elegible_b AND estado_vuelo_key = 6),
       count(*) FILTER (WHERE causas_evaluables), coalesce(sum(retraso_total_causas), 0),
       count(*) FILTER (WHERE elegible_b AND es_retorno_puerta = 1), coalesce(sum(distancia) FILTER (WHERE elegible_b), 0),
       'BTS-OTP-2011-2021/__VC__', '__VR__'
FROM t_f GROUP BY 1, 2, 3, 4;

INSERT INTO dw.agg_distribucion_mensual
SELECT mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key, grupo_retraso_llegada_key, count(*),
       'BTS-OTP-2011-2021/__VC__', '__VR__'
FROM t_f WHERE elegible_r GROUP BY 1, 2, 3, 4, 5;

INSERT INTO dw.agg_causas_mensual
SELECT mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key, c.causa, sum(c.minutos), count(*),
       'BTS-OTP-2011-2021/__VC__', '__VR__'
FROM t_f
CROSS JOIN LATERAL (VALUES ('aerolinea', demora_aerolinea), ('clima', demora_clima), ('nas', demora_nas),
                           ('seguridad', demora_seguridad), ('avion_tardio', demora_avion_tardio)) c(causa, minutos)
WHERE causas_evaluables GROUP BY 1, 2, 3, 4, 5;

-- K11: medianas recalculadas sobre el detalle de R retrasada en cada nivel publicado (nunca desde agregados).
CREATE TEMP TABLE t_ret ON COMMIT DROP AS
SELECT d.anio, d.anio_mes, a.codigo_aerolinea, o.airport_id AS origen, de.airport_id AS destino, f.retraso_llegada
FROM t_f f JOIN dw.dim_fecha d ON d.fecha_key = f.fecha_key
JOIN dw.dim_aerolinea a ON a.aerolinea_key = f.aerolinea_key
JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = f.aeropuerto_origen_key
JOIN dw.dim_aeropuerto de ON de.aeropuerto_key = f.aeropuerto_destino_key
WHERE f.elegible_r AND f.retraso_llegada >= 15;
INSERT INTO dw.agg_mediana
SELECT 'total', 'total', '2011-2021', percentile_cont(0.5) WITHIN GROUP (ORDER BY retraso_llegada), count(*), 'BTS-OTP-2011-2021/__VC__', '__VR__' FROM t_ret
UNION ALL SELECT 'anio', 'total', anio::text, percentile_cont(0.5) WITHIN GROUP (ORDER BY retraso_llegada), count(*), 'BTS-OTP-2011-2021/__VC__', '__VR__' FROM t_ret GROUP BY anio
UNION ALL SELECT 'anio_aerolinea', coalesce(codigo_aerolinea, 'desconocida'), anio::text, percentile_cont(0.5) WITHIN GROUP (ORDER BY retraso_llegada), count(*), 'BTS-OTP-2011-2021/__VC__', '__VR__' FROM t_ret GROUP BY 2, anio
UNION ALL SELECT 'anio_origen', coalesce(origen::text, 'desconocido'), anio::text, percentile_cont(0.5) WITHIN GROUP (ORDER BY retraso_llegada), count(*), 'BTS-OTP-2011-2021/__VC__', '__VR__' FROM t_ret GROUP BY 2, anio
UNION ALL SELECT 'anio_destino', coalesce(destino::text, 'desconocido'), anio::text, percentile_cont(0.5) WITHIN GROUP (ORDER BY retraso_llegada), count(*), 'BTS-OTP-2011-2021/__VC__', '__VR__' FROM t_ret GROUP BY 2, anio
UNION ALL SELECT 'mes', 'total', anio_mes, percentile_cont(0.5) WITHIN GROUP (ORDER BY retraso_llegada), count(*), 'BTS-OTP-2011-2021/__VC__', '__VR__' FROM t_ret GROUP BY anio_mes;

INSERT INTO dw.agg_segmentos_mensual
SELECT f.mes_key, f.aerolinea_key, f.aeropuerto_origen_key, coalesce(d.dia_semana, 0), coalesce(d.es_dia_festivo, false),
       coalesce(b.franja, 'desconocida'), coalesce(g.rango_distancia, 'desconocido'),
       count(*), count(*) FILTER (WHERE elegible_b), count(*) FILTER (WHERE elegible_r),
       count(*) FILTER (WHERE elegible_r AND retraso_llegada < 15), count(*) FILTER (WHERE elegible_r AND retraso_llegada >= 15),
       count(*) FILTER (WHERE elegible_b AND cancelado = 1), count(*) FILTER (WHERE elegible_b AND desviado = 1),
       coalesce(sum(retraso_llegada) FILTER (WHERE elegible_r), 0), coalesce(sum(retraso_llegada_min) FILTER (WHERE elegible_r), 0),
       coalesce(sum(retraso_llegada) FILTER (WHERE elegible_r AND retraso_llegada >= 15), 0),
       count(*) FILTER (WHERE elegible_s), count(*) FILTER (WHERE elegible_s AND retraso_salida < 15),
       coalesce(sum(retraso_salida_min) FILTER (WHERE elegible_s), 0),
       count(*) FILTER (WHERE causas_evaluables), coalesce(sum(retraso_total_causas), 0),
       'BTS-OTP-2011-2021/__VC__', '__VR__'
FROM t_f f
JOIN dw.dim_fecha d ON d.fecha_key = f.fecha_key
JOIN dw.dim_bloque_horario b ON b.bloque_horario_key = f.bloque_salida_key
JOIN dw.dim_grupo_distancia g ON g.grupo_distancia_key = f.grupo_distancia_key
GROUP BY 1, 2, 3, 4, 5, 6, 7;

-- Conciliación obligatoria (contrato BI §4): SUM(n_b) del agregado = COUNT(fact con elegible_b), total y por mes.
SELECT control.afirmar(NOT EXISTS (
  SELECT 1 FROM (SELECT mes_key, sum(n_b) nb, sum(n_r) nr, sum(n_filas) nf FROM dw.agg_ruta_mensual GROUP BY 1) a
  FULL JOIN (SELECT mes_key, count(*) FILTER (WHERE elegible_b) nb, count(*) FILTER (WHERE elegible_r) nr, count(*) nf
             FROM t_f GROUP BY 1) f USING (mes_key)
  WHERE a.nb IS DISTINCT FROM f.nb OR a.nr IS DISTINCT FROM f.nr OR a.nf IS DISTINCT FROM f.nf),
  'agg_ruta_mensual: n_b, n_r y n_filas concilian con fact_vuelos en cada mes');
SELECT control.afirmar((SELECT sum(n_r) FROM dw.agg_distribucion_mensual) = (SELECT count(*) FROM t_f WHERE elegible_r),
  'agg_distribucion_mensual: SUM(n_r) = N_R');
SELECT control.afirmar((SELECT coalesce(sum(minutos), 0) FROM dw.agg_causas_mensual)
                       = (SELECT coalesce(sum(retraso_total_causas), 0) FROM t_f),
  'agg_causas_mensual: SUM(minutos de las 5 causas) = SUM(retraso_total_causas) (denominador único de K16)');
SELECT control.afirmar((SELECT sum(n_b) FROM dw.agg_segmentos_mensual) = (SELECT count(*) FROM t_f WHERE elegible_b)
                       AND (SELECT sum(n_r) FROM dw.agg_segmentos_mensual) = (SELECT count(*) FROM t_f WHERE elegible_r),
  'agg_segmentos_mensual: n_b y n_r concilian con fact_vuelos');
SELECT control.afirmar((SELECT n_t FROM dw.agg_mediana WHERE nivel = 'total')
                       = (SELECT count(*) FROM t_f WHERE elegible_r AND retraso_llegada >= 15),
  'agg_mediana: soporte total = N_T');
