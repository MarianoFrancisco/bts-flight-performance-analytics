-- VERSION_LOGICA: curado-1.1.0
-- PLANTILLA: staging.vuelos_p__P__ -> curado.vuelo (partición __P__). La rellena bts_etl.transformar
-- (__P__ = periodo, __ID__ = id de ejecución, __VR__ = versión de reglas, __VC__ = versión de código,
--  __CHEQUEO_ENTEROS__ = condición generada desde esquema.py). Se ejecuta en UNA transacción (psql -1):
-- la partición nueva se construye aparte y sustituye a la anterior de forma atómica (idempotente).

-- 1) Conversión sin pérdida: las medidas de staging (numeric) deben ser enteras y caber en smallint.
SELECT control.afirmar(NOT EXISTS (SELECT 1 FROM staging.vuelos_p__P__ s WHERE __CHEQUEO_ENTEROS__),
       'staging __P__: medidas enteras dentro de smallint (conversión sin pérdida)');

DROP TABLE IF EXISTS curado.vuelo_p__P___nuevo;
CREATE TABLE curado.vuelo_p__P___nuevo (LIKE curado.plantilla_vuelo INCLUDING DEFAULTS INCLUDING CONSTRAINTS);

INSERT INTO curado.vuelo_p__P___nuevo
SELECT
    s.periodo::bigint * 10000000 + s.registro_ordinal, s.periodo, s.registro_ordinal, s.huella_fila,
    s.year, s.quarter, s.month, s.dayof_month, s.day_of_week, s.flight_date, s.reporting_airline,
    s.dot_id_reporting_airline, s.iata_code_reporting_airline, s.tail_number, s.flight_number_reporting_airline,
    s.origin_airport_id, s.origin_airport_seq_id, s.origin_city_market_id, s.origin, s.origin_city_name,
    s.origin_state, s.origin_state_fips, s.origin_state_name, s.origin_wac,
    s.dest_airport_id, s.dest_airport_seq_id, s.dest_city_market_id, s.dest, s.dest_city_name,
    s.dest_state, s.dest_state_fips, s.dest_state_name, s.dest_wac,
    s.crs_dep_time, s.dep_time, s.dep_delay::smallint, s.dep_delay_minutes::smallint, s.dep_del15,
    s.departure_delay_groups, s.dep_time_blk, s.taxi_out::smallint, s.wheels_off, s.wheels_on,
    s.taxi_in::smallint, s.crs_arr_time, s.arr_time, s.arr_delay::smallint, s.arr_delay_minutes::smallint,
    s.arr_del15, s.arrival_delay_groups, s.arr_time_blk, s.cancelled, s.cancellation_code, s.diverted,
    s.crs_elapsed_time::smallint, s.actual_elapsed_time::smallint, s.air_time::smallint, s.flights::smallint,
    s.distance::smallint, s.distance_group, s.carrier_delay::smallint, s.weather_delay::smallint,
    s.nas_delay::smallint, s.security_delay::smallint, s.late_aircraft_delay::smallint, s.first_dep_time,
    s.total_add_g_time::smallint, s.longest_add_g_time::smallint, s.div_airport_landings, s.div_reached_dest,
    s.div_actual_elapsed_time::smallint, s.div_arr_delay::smallint, s.div_distance::smallint,
    s.div1_airport, s.div1_airport_id, s.div1_airport_seq_id, s.div1_wheels_on, s.div1_total_g_time::smallint,
    s.div1_longest_g_time::smallint, s.div1_wheels_off, s.div1_tail_num,
    s.div2_airport, s.div2_airport_id, s.div2_airport_seq_id, s.div2_wheels_on, s.div2_total_g_time::smallint,
    s.div2_longest_g_time::smallint, s.div2_wheels_off, s.div2_tail_num,
    s.div3_airport, s.div3_airport_id, s.div3_airport_seq_id, s.div3_wheels_on, s.div3_total_g_time::smallint,
    s.div3_longest_g_time::smallint, s.div3_wheels_off, s.div3_tail_num,
    -- RD06: duraciones de vuelo analíticas (> 0)
    CASE WHEN s.crs_elapsed_time > 0 THEN s.crs_elapsed_time::smallint END,
    CASE WHEN s.actual_elapsed_time > 0 THEN s.actual_elapsed_time::smallint END,
    CASE WHEN s.air_time > 0 THEN s.air_time::smallint END,
    CASE WHEN s.div_actual_elapsed_time > 0 THEN s.div_actual_elapsed_time::smallint END,
    array_remove(ARRAY[
        CASE WHEN s.crs_elapsed_time < 0 THEN 'crs_elapsed_time:negativa' WHEN s.crs_elapsed_time = 0 THEN 'crs_elapsed_time:cero' END,
        CASE WHEN s.actual_elapsed_time < 0 THEN 'actual_elapsed_time:negativa' WHEN s.actual_elapsed_time = 0 THEN 'actual_elapsed_time:cero' END,
        CASE WHEN s.air_time < 0 THEN 'air_time:negativa' WHEN s.air_time = 0 THEN 'air_time:cero' END,
        CASE WHEN s.div_actual_elapsed_time < 0 THEN 'div_actual_elapsed_time:negativa' WHEN s.div_actual_elapsed_time = 0 THEN 'div_actual_elapsed_time:cero' END
    ]::text[], NULL),
    -- Estado, identidad y poblaciones
    f.estado, f.m_cinc, f.m_ident, coalesce(i.copia_exacta, false), coalesce(i.representante, true),
    g.sin_lleg, g.lleg_inc, g.b, h.r,
    g.b AND s.cancelled = 0 AND s.dep_delay IS NOT NULL AND s.dep_delay_minutes IS NOT NULL AND s.dep_del15 IS NOT NULL
        AND s.dep_delay_minutes = greatest(s.dep_delay, 0) AND s.dep_del15 = (s.dep_delay >= 15)::int,
    array_remove(ARRAY[
        CASE WHEN f.m_fuera THEN 'fuera_de_periodo' END,
        CASE WHEN f.m_fecha THEN 'fecha_invalida' END,
        CASE WHEN f.m_cal THEN 'calendario_inconsistente' END,
        CASE WHEN f.m_cinc THEN 'clave_incompleta' END,
        CASE WHEN f.m_cdom THEN 'clave_dominio_invalido' END,
        CASE WHEN f.m_ident THEN 'identidad_no_conciliada' END,
        CASE WHEN f.m_copia THEN 'copia_exacta_no_representante' END,
        CASE WHEN f.estado = 'no_determinado' THEN 'estado_no_determinado' END,
        CASE WHEN f.estado = 'contradictorio' THEN 'estado_compuesto' END,
        CASE WHEN f.estado = 'cancelado' THEN 'cancelado' END,
        CASE WHEN f.estado = 'desviado' THEN 'desviado' END,
        CASE WHEN g.sin_lleg THEN 'sin_dato_llegada' END,
        CASE WHEN g.lleg_inc THEN 'llegada_incoherente' END
    ]::text[], NULL),
    coalesce(s.dep_delay > 1440 OR s.arr_delay > 1440 OR s.div_arr_delay > 1440, false),
    -- Derivadas de llegada (solo en R)
    CASE WHEN NOT h.r THEN 'no_evaluable' WHEN s.arr_delay < 0 THEN 'anticipado'
         WHEN s.arr_delay < 15 THEN 'puntual_sin_anticipacion' ELSE 'retrasado' END,
    CASE WHEN h.r AND s.arr_delay >= 180 THEN 'severo_180_mas' WHEN h.r AND s.arr_delay >= 60 THEN 'moderado_60_179'
         WHEN h.r AND s.arr_delay >= 15 THEN 'leve_15_59' END,
    CASE WHEN h.r THEN s.arr_delay_minutes::smallint END,
    CASE WHEN h.r THEN (s.arr_delay < 15)::int END,
    k.evaluable,
    CASE WHEN k.evaluable THEN k.suma END,
    CASE WHEN h.r AND s.arr_delay >= 15 AND k.cinco_ok THEN k.suma - s.arr_delay_minutes::int END,
    CASE WHEN k.evaluable THEN
        CASE WHEN (s.carrier_delay = k.maximo)::int + (s.weather_delay = k.maximo)::int + (s.nas_delay = k.maximo)::int
                  + (s.security_delay = k.maximo)::int + (s.late_aircraft_delay = k.maximo)::int > 1 THEN 'multiple'
             WHEN s.carrier_delay = k.maximo THEN 'aerolinea' WHEN s.weather_delay = k.maximo THEN 'clima'
             WHEN s.nas_delay = k.maximo THEN 'nas' WHEN s.security_delay = k.maximo THEN 'seguridad'
             ELSE 'avion_tardio' END END,
    -- Calendario (unión 1:1 por FlightDate con ref.calendario_dia)
    c.semana_iso, c.anio_iso, c.trimestre, c.es_fin_de_semana,
    c.es_festivo_nominal, c.es_festivo_observado, c.es_festivo_observado,
    CASE WHEN s.origin_airport_id IS NOT NULL AND s.dest_airport_id IS NOT NULL
         THEN s.origin_airport_id || '-' || s.dest_airport_id END,
    CASE WHEN s.distance > 0 AND s.air_time > 0 THEN round(60.0 * s.distance / s.air_time, 1) END,
    coalesce(s.distance > 0 AND s.air_time > 0 AND 60.0 * s.distance / s.air_time > 700, false),
    CASE WHEN s.div_airport_landings = 9 THEN true WHEN s.div_airport_landings BETWEEN 0 AND 5 THEN false END,
    CASE WHEN s.div_airport_landings BETWEEN 0 AND 5 THEN s.div_airport_landings END,
    (curado.hhmm_minutos(s.crs_dep_time) / 60) % 24,
    (curado.hhmm_minutos(s.crs_arr_time) / 60) % 24,
    CASE WHEN s.year <= 2019 THEN '2011-2019' ELSE '2020-2021' END,
    (s.first_dep_time IS NOT NULL)::int,
    CASE WHEN h.r AND s.actual_elapsed_time > 0 AND s.crs_elapsed_time > 0
         THEN (s.actual_elapsed_time - s.crs_elapsed_time)::smallint END,
    CASE WHEN h.r AND s.dep_delay IS NOT NULL THEN (s.dep_delay - s.arr_delay)::smallint END,
    -- Normalización temporal
    n.sal_local, n.sal_utc, n.estado_salida, n.lleg_local, n.lleg_utc, n.estado_llegada,
    curado.hora_real_utc(n.sal_utc, s.dep_delay::int, s.dep_time, zo.zona_iana),
    curado.hora_real_utc(n.lleg_utc, s.arr_delay::int, s.arr_time, zd.zona_iana)
FROM staging.vuelos_p__P__ s
LEFT JOIN curado.identidad_fila i ON i.periodo = s.periodo AND i.registro_ordinal = s.registro_ordinal
LEFT JOIN ref.calendario_dia c ON c.fecha = s.flight_date
LEFT JOIN ref.aeropuerto_zona zo ON zo.airport_id = s.origin_airport_id
LEFT JOIN ref.aeropuerto_zona zd ON zd.airport_id = s.dest_airport_id
CROSS JOIN LATERAL (SELECT
    s.flight_date IS NULL AS m_fecha,
    (s.flight_date IS NOT NULL AND (c.fecha IS NULL OR s.year IS DISTINCT FROM c.anio OR s.quarter IS DISTINCT FROM c.trimestre
        OR s.month IS DISTINCT FROM c.mes OR s.dayof_month IS DISTINCT FROM c.dia_mes
        OR s.day_of_week IS DISTINCT FROM c.dia_semana_iso)) AS m_cal,
    (s.flight_date IS NOT NULL AND to_char(s.flight_date, 'YYYYMM')::int <> s.periodo) AS m_fuera,
    (s.flight_date IS NULL OR s.reporting_airline IS NULL OR s.flight_number_reporting_airline IS NULL
        OR s.origin_airport_id IS NULL OR s.dest_airport_id IS NULL OR s.crs_dep_time IS NULL) AS m_cinc,
    coalesce((s.crs_dep_time IS NOT NULL AND curado.hhmm_minutos(s.crs_dep_time) IS NULL)
        OR s.origin_airport_id <= 0 OR s.dest_airport_id <= 0
        OR s.flight_number_reporting_airline !~ '^[0-9]{1,5}$' OR s.reporting_airline !~ '^[A-Z0-9]{2,3}$', false) AS m_cdom,
    coalesce(i.clave_duplicada, false) AS m_ident,
    coalesce(i.copia_exacta AND NOT i.representante, false) AS m_copia,
    CASE WHEN s.cancelled IS NULL OR s.diverted IS NULL OR s.cancelled NOT IN (0, 1) OR s.diverted NOT IN (0, 1)
              THEN 'no_determinado'
         WHEN s.cancelled = 1 AND s.diverted = 1 THEN 'contradictorio'
         WHEN s.cancelled = 1 THEN 'cancelado' WHEN s.diverted = 1 THEN 'desviado' ELSE 'regular' END AS estado
) f
CROSS JOIN LATERAL (SELECT
    (f.estado = 'regular' AND (s.arr_delay IS NULL OR s.arr_delay_minutes IS NULL OR s.arr_del15 IS NULL)) AS sin_lleg,
    (f.estado = 'regular' AND s.arr_delay IS NOT NULL AND s.arr_delay_minutes IS NOT NULL AND s.arr_del15 IS NOT NULL
        AND NOT (s.arr_del15 IN (0, 1) AND s.arr_delay_minutes = greatest(s.arr_delay, 0)
                 AND s.arr_del15 = (s.arr_delay >= 15)::int)) AS lleg_inc,
    NOT (f.m_fecha OR f.m_cal OR f.m_fuera OR f.m_cinc OR f.m_cdom OR f.m_ident OR f.m_copia
         OR f.estado IN ('no_determinado', 'contradictorio')) AS b
) g
CROSS JOIN LATERAL (SELECT g.b AND f.estado = 'regular' AND NOT g.sin_lleg AND NOT g.lleg_inc AS r) h
CROSS JOIN LATERAL (SELECT q.*,
    h.r AND s.arr_delay >= 15 AND s.arr_del15 = 1 AND q.cinco_ok AND abs(q.suma - s.arr_delay_minutes) <= 0.5 AS evaluable
  FROM (SELECT
    (s.carrier_delay IS NOT NULL AND s.weather_delay IS NOT NULL AND s.nas_delay IS NOT NULL
        AND s.security_delay IS NOT NULL AND s.late_aircraft_delay IS NOT NULL
        AND s.carrier_delay >= 0 AND s.weather_delay >= 0 AND s.nas_delay >= 0 AND s.security_delay >= 0
        AND s.late_aircraft_delay >= 0) AS cinco_ok,
    (s.carrier_delay + s.weather_delay + s.nas_delay + s.security_delay + s.late_aircraft_delay)::int AS suma,
    greatest(s.carrier_delay, s.weather_delay, s.nas_delay, s.security_delay, s.late_aircraft_delay) AS maximo) q
) k
CROSS JOIN LATERAL curado.normalizar_programado(s.flight_date, s.crs_dep_time, s.crs_arr_time,
    CASE WHEN s.crs_elapsed_time > 0 THEN s.crs_elapsed_time::int END, zo.zona_iana, zd.zona_iana) n;

-- 2) Conservación (RD01/RD11): cada fila de staging tiene exactamente una fila curada.
SELECT control.afirmar((SELECT count(*) FROM curado.vuelo_p__P___nuevo) = (SELECT count(*) FROM staging.vuelos_p__P__),
       'curado __P__: filas curadas = filas de staging');
SELECT control.afirmar(NOT EXISTS (SELECT 1 FROM curado.vuelo_p__P___nuevo
                                   WHERE elegible_r AND NOT elegible_b OR elegible_s AND NOT elegible_b
                                      OR elegible_b <> NOT EXISTS (SELECT 1 FROM unnest(motivos_exclusion) m
                                                                   JOIN ref.motivo_exclusion r ON r.codigo = m AND r.poblacion = 'B')),
       'curado __P__: R y S son subconjuntos de B; B coincide con la ausencia de motivos de B');

-- 3) Índice y restricción de partición antes de adjuntar (evita el recorrido de validación).
ALTER TABLE curado.vuelo_p__P___nuevo ADD CONSTRAINT ck_p__P___periodo CHECK (periodo = __P__);
ALTER TABLE curado.vuelo_p__P___nuevo ADD PRIMARY KEY (periodo, registro_ordinal);
SELECT pg_advisory_xact_lock(hashtext('bts_publicar_curado_vuelo'));    -- publicación serializada entre procesos
DO $$ BEGIN
  IF to_regclass('curado.vuelo_p__P__') IS NOT NULL THEN
    EXECUTE 'ALTER TABLE curado.vuelo DETACH PARTITION curado.vuelo_p__P__';
    EXECUTE 'DROP TABLE curado.vuelo_p__P__';
  END IF;
END $$;
ALTER TABLE curado.vuelo_p__P___nuevo RENAME TO vuelo_p__P__;
ALTER TABLE curado.vuelo ATTACH PARTITION curado.vuelo_p__P__ FOR VALUES IN (__P__);

INSERT INTO control.transformacion_periodo (capa, periodo, id_ejecucion, version_codigo, version_reglas,
                                            filas_entrada, filas_salida, detalle, huella_dependencias)
SELECT 'curado', __P__, '__ID__', '__VC__', '__VR__',
       (SELECT count(*) FROM staging.vuelos_p__P__), count(*),
       jsonb_build_object('elegible_b', count(*) FILTER (WHERE elegible_b), 'elegible_r', count(*) FILTER (WHERE elegible_r),
                          'elegible_s', count(*) FILTER (WHERE elegible_s),
                          'causas_evaluables', count(*) FILTER (WHERE causas_evaluables)), '__HUELLA__'
FROM curado.vuelo_p__P__;
