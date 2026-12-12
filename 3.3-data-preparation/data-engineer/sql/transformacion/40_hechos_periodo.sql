-- VERSION_LOGICA: hechos-1.0.1
-- PLANTILLA: curado.vuelo_p__P__ -> dw.fact_vuelos (partición por rango de vuelo_id) y dw.fact_desvio_aterrizaje.
-- Todas las uniones son por clave única (PK/UNIQUE) o por vigencia sin solapes (EXCLUDE): no multiplican filas.
-- Las claves que no resuelven toman el miembro -1 (la fila nunca se pierde); su conteo es un control de aceptación.
DROP TABLE IF EXISTS dw.fact_vuelos_p__P___nuevo;
CREATE TABLE dw.fact_vuelos_p__P___nuevo (LIKE dw.plantilla_fact_vuelos INCLUDING DEFAULTS INCLUDING CONSTRAINTS);

INSERT INTO dw.fact_vuelos_p__P___nuevo
SELECT v.vuelo_id, v.periodo,
       coalesce(df.fecha_key, -1), coalesce(a.aerolinea_key, -1), coalesce(ao.aeropuerto_key, -1),
       coalesce(ad.aeropuerto_key, -1), coalesce(r.ruta_key, -1), coalesce(bs.bloque_horario_key, -1),
       coalesce(bl.bloque_horario_key, -1), coalesce(e.estado_vuelo_key, -1),
       CASE WHEN v.elegible_r THEN coalesce(gl.grupo_retraso_key, -98) ELSE -99 END,
       CASE WHEN v.elegible_s THEN coalesce(gs.grupo_retraso_key, -98) ELSE -99 END,
       coalesce(gd.grupo_distancia_key, -1), v.periodo,
       v.flight_number_reporting_airline, v.tail_number,
       CASE WHEN v.crs_dep_time ~ '^[0-9]{4}$' THEN v.crs_dep_time::smallint END,
       CASE WHEN v.crs_arr_time ~ '^[0-9]{4}$' THEN v.crs_arr_time::smallint END,
       CASE WHEN v.dep_time ~ '^[0-9]{4}$' THEN v.dep_time::smallint END,
       CASE WHEN v.arr_time ~ '^[0-9]{4}$' THEN v.arr_time::smallint END,
       CASE WHEN v.wheels_off ~ '^[0-9]{4}$' THEN v.wheels_off::smallint END,
       CASE WHEN v.wheels_on ~ '^[0-9]{4}$' THEN v.wheels_on::smallint END,
       CASE WHEN v.first_dep_time ~ '^[0-9]{4}$' THEN v.first_dep_time::smallint END,
       v.elegible_b, v.elegible_r, v.elegible_s, v.motivos_exclusion, v.clave_duplicada, v.sin_dato_llegada,
       v.cancelled, v.diverted,
       CASE WHEN v.elegible_r THEN v.arr_del15 END,
       v.dep_del15, v.indicador_puntualidad, 1,
       v.dep_delay, v.dep_delay_minutes, v.arr_delay, v.arr_delay_minutes, v.retraso_total,
       v.taxi_out, v.taxi_in, v.crs_elapsed_time_an, v.actual_elapsed_time_an, v.air_time_an,
       v.diferencia_duracion, v.recuperacion_en_vuelo, v.distance, v.velocidad_implicita,
       v.carrier_delay, v.weather_delay, v.nas_delay, v.security_delay, v.late_aircraft_delay,
       v.causas_evaluables, v.retraso_total_causas, v.causa_principal,
       v.total_add_g_time, v.longest_add_g_time, v.es_retorno_puerta,
       v.conteo_aterrizajes_desvio, v.indicador_retorno_aereo_cancelado,
       v.div_reached_dest, v.div_actual_elapsed_time_an, v.div_arr_delay, v.div_distance
FROM curado.vuelo_p__P__ v
LEFT JOIN dw.dim_fecha df ON df.fecha = v.flight_date
LEFT JOIN dw.dim_aerolinea a ON a.aerolinea_key <> -1 AND a.dot_id_aerolinea = v.dot_id_reporting_airline
      AND a.codigo_aerolinea = v.reporting_airline
      AND v.flight_date BETWEEN a.fecha_inicio_vigencia AND coalesce(a.fecha_fin_vigencia, '9999-12-31')
LEFT JOIN dw.dim_aeropuerto ao ON ao.airport_seq_id = v.origin_airport_seq_id
LEFT JOIN dw.dim_aeropuerto ad ON ad.airport_seq_id = v.dest_airport_seq_id
LEFT JOIN dw.dim_ruta r ON r.origen_airport_id = v.origin_airport_id AND r.destino_airport_id = v.dest_airport_id
LEFT JOIN dw.dim_bloque_horario bs ON bs.codigo_bloque = v.dep_time_blk
LEFT JOIN dw.dim_bloque_horario bl ON bl.codigo_bloque = v.arr_time_blk
LEFT JOIN dw.dim_estado_vuelo e ON e.estado_vuelo = v.estado_vuelo
      AND e.codigo_cancelacion IS NOT DISTINCT FROM (CASE WHEN v.estado_vuelo = 'cancelado' THEN v.cancellation_code END)
LEFT JOIN dw.dim_grupo_retraso gl ON gl.grupo_retraso_key = v.arrival_delay_groups AND v.arrival_delay_groups BETWEEN -2 AND 12
LEFT JOIN dw.dim_grupo_retraso gs ON gs.grupo_retraso_key = v.departure_delay_groups AND v.departure_delay_groups BETWEEN -2 AND 12
LEFT JOIN dw.dim_grupo_distancia gd ON gd.grupo_distancia_key = v.distance_group AND v.distance_group > 0;

SELECT control.afirmar((SELECT count(*) FROM dw.fact_vuelos_p__P___nuevo) = (SELECT count(*) FROM curado.vuelo_p__P__),
       'fact __P__: filas de hechos = filas curadas (las uniones con dimensiones no multiplican ni pierden)');

ALTER TABLE dw.fact_vuelos_p__P___nuevo ADD CONSTRAINT ck_fv__P___rango
    CHECK (vuelo_id >= __P__::bigint * 10000000 AND vuelo_id < (__P__::bigint + 1) * 10000000);
ALTER TABLE dw.fact_vuelos_p__P___nuevo ADD PRIMARY KEY (vuelo_id);

-- Publicación SERIALIZADA entre procesos paralelos: DETACH/ATTACH clonan y validan FK y toman candados sobre el
-- padre y sobre fact_desvio_aterrizaje; sin serializar se producen interbloqueos. La construcción anterior sí es
-- paralela. El candado consultivo se libera al confirmar la transacción.
SELECT pg_advisory_xact_lock(hashtext('bts_publicar_fact_vuelos'));
DELETE FROM dw.fact_desvio_aterrizaje WHERE periodo = __P__;
DO $$ BEGIN
  IF to_regclass('dw.fact_vuelos_p__P__') IS NOT NULL THEN
    EXECUTE 'ALTER TABLE dw.fact_vuelos DETACH PARTITION dw.fact_vuelos_p__P__';
    -- No se hace DROP aquí: borrar una tabla con FK exige AccessExclusiveLock sobre las dimensiones, que otros
    -- procesos están leyendo (interbloqueo). Se renombra y se elimina después, en serie (transformar.limpiar_obsoletas).
    EXECUTE 'DROP TABLE IF EXISTS dw.fact_vuelos_p__P___obsoleta';
    EXECUTE 'ALTER TABLE dw.fact_vuelos_p__P__ RENAME TO fact_vuelos_p__P___obsoleta';
  END IF;
END $$;
ALTER TABLE dw.fact_vuelos_p__P___nuevo RENAME TO fact_vuelos_p__P__;
ALTER TABLE dw.fact_vuelos ATTACH PARTITION dw.fact_vuelos_p__P__
    FOR VALUES FROM (__P__::bigint * 10000000) TO ((__P__::bigint + 1) * 10000000);

-- Aterrizajes de desvío: una fila por DivN informado (N = 1..3); el código 9 no se interpreta como conteo.
INSERT INTO dw.fact_desvio_aterrizaje
SELECT v.vuelo_id, d.sec, v.periodo, coalesce(ap.aeropuerto_key, -1),
       CASE WHEN d.won ~ '^[0-9]{4}$' THEN d.won::smallint END, CASE WHEN d.woff ~ '^[0-9]{4}$' THEN d.woff::smallint END,
       d.tg, d.lg, d.tail
FROM curado.vuelo_p__P__ v
CROSS JOIN LATERAL (VALUES
    (1::smallint, v.div1_airport, v.div1_airport_seq_id, v.div1_wheels_on, v.div1_wheels_off, v.div1_total_g_time, v.div1_longest_g_time, v.div1_tail_num),
    (2::smallint, v.div2_airport, v.div2_airport_seq_id, v.div2_wheels_on, v.div2_wheels_off, v.div2_total_g_time, v.div2_longest_g_time, v.div2_tail_num),
    (3::smallint, v.div3_airport, v.div3_airport_seq_id, v.div3_wheels_on, v.div3_wheels_off, v.div3_total_g_time, v.div3_longest_g_time, v.div3_tail_num)
) d(sec, apt, seq, won, woff, tg, lg, tail)
LEFT JOIN dw.dim_aeropuerto ap ON ap.airport_seq_id = d.seq
WHERE d.apt IS NOT NULL OR d.seq IS NOT NULL;

INSERT INTO control.transformacion_periodo (capa, periodo, id_ejecucion, version_codigo, version_reglas,
                                            filas_entrada, filas_salida, detalle, huella_dependencias)
SELECT 'fact', __P__, '__ID__', '__VC__', '__VR__', (SELECT count(*) FROM curado.vuelo_p__P__), count(*),
       jsonb_build_object(
         'desconocidos', jsonb_build_object(
            'fecha', count(*) FILTER (WHERE fecha_key = -1), 'aerolinea', count(*) FILTER (WHERE aerolinea_key = -1),
            'origen', count(*) FILTER (WHERE aeropuerto_origen_key = -1), 'destino', count(*) FILTER (WHERE aeropuerto_destino_key = -1),
            'ruta', count(*) FILTER (WHERE ruta_key = -1), 'bloque_salida', count(*) FILTER (WHERE bloque_salida_key = -1),
            'bloque_llegada', count(*) FILTER (WHERE bloque_llegada_key = -1), 'estado', count(*) FILTER (WHERE estado_vuelo_key = -1),
            'grupo_llegada', count(*) FILTER (WHERE grupo_retraso_llegada_key = -98),
            'grupo_salida', count(*) FILTER (WHERE grupo_retraso_salida_key = -98),
            'grupo_distancia', count(*) FILTER (WHERE grupo_distancia_key = -1)),
         'desvio_aterrizajes', (SELECT count(*) FROM dw.fact_desvio_aterrizaje WHERE periodo = __P__)), '__HUELLA__'
FROM dw.fact_vuelos_p__P__;
