-- PLANTILLA: controles globales CG01-CG20 sobre las capas cargadas (__ID__ = ejecución). Registra todo en
-- calidad.control_global y ABORTA (ROLLBACK de los registros) si un control de clase "error" incumple.
-- Se ejecuta SIN transacción única: la evidencia queda registrada aunque un control falle (la aserción final informa).
CREATE TEMP TABLE t_cg (control text, descripcion text, clase text, cumple boolean, resultado jsonb);

-- Proyección angosta de la capa curada (UN solo recorrido de curado.vuelo); los controles la reutilizan.
CREATE TEMP TABLE t_cur AS
SELECT vuelo_id, periodo, year, flight_date, reporting_airline, flight_number_reporting_airline, origin, dest,
       estado_vuelo, elegible_b, elegible_r, elegible_s, causas_evaluables, motivos_exclusion, medidas_inhabilitadas,
       clave_incompleta, demora_extrema, velocidad_elevada, dep_delay, arr_delay, div_arr_delay, arr_delay_minutes,
       arrival_delay_groups, crs_elapsed_time, crs_elapsed_time_an, actual_elapsed_time, actual_elapsed_time_an,
       air_time, air_time_an, div_actual_elapsed_time, div_actual_elapsed_time_an, retraso_total_causas,
       diferencia_causas_llegada, causa_principal,
       (carrier_delay IS NULL OR weather_delay IS NULL OR nas_delay IS NULL OR security_delay IS NULL OR late_aircraft_delay IS NULL) AS falta_causa,
       carrier_delay, weather_delay, nas_delay, security_delay, late_aircraft_delay,
       estado_hora_salida, estado_hora_llegada, salida_real_utc IS NOT NULL AS sal_real_ok, llegada_real_utc IS NOT NULL AS lleg_real_ok,
       (dep_time IS NOT NULL AND dep_delay IS NOT NULL) AS sal_real_dato, arr_time IS NOT NULL AS arr_time_dato,
       div_airport_landings, conteo_aterrizajes_desvio, cancelled, cancellation_code
FROM curado.vuelo;
ANALYZE t_cur;

-- CG01 Conservación entre capas, por periodo (RD01/RD11): carga vigente = staging = curado = hechos.
-- Un solo recorrido agrupado por capa (los hechos se particionan por vuelo_id: filtrar por periodo no poda).
CREATE TEMP TABLE t_cnt_st AS SELECT periodo, count(*) n FROM staging.vuelos GROUP BY periodo;
CREATE TEMP TABLE t_cnt_cu AS SELECT periodo, count(*) n FROM t_cur GROUP BY periodo;
CREATE TEMP TABLE t_cnt_fa AS SELECT periodo, count(*) n FROM dw.fact_vuelos GROUP BY periodo;
INSERT INTO t_cg
SELECT 'CG01', 'Conservación de filas por periodo: staging cargado = curado = hechos', 'error',
       bool_and(st = cu AND cu = fa AND st = esperadas),
       jsonb_build_object('periodos', count(*), 'filas_staging', sum(st), 'filas_curado', sum(cu), 'filas_hechos', sum(fa),
                          'filas_esperadas_carga', sum(esperadas),
                          'periodos_descuadrados', coalesce(jsonb_agg(periodo) FILTER (WHERE NOT (st = cu AND cu = fa AND st = esperadas)), '[]'))
FROM (SELECT c.periodo, c.filas_esperadas AS esperadas, coalesce(s.n, 0) AS st, coalesce(u.n, 0) AS cu, coalesce(f.n, 0) AS fa
      FROM control.v_carga_vigente c
      LEFT JOIN t_cnt_st s USING (periodo) LEFT JOIN t_cnt_cu u USING (periodo) LEFT JOIN t_cnt_fa f USING (periodo)) x;

-- CG02 Poblaciones B/R/S y causas (totales y por año).
INSERT INTO t_cg
SELECT 'CG02', 'Poblaciones B, R, S y causas evaluables por año', 'informativo', true,
       jsonb_build_object('total', jsonb_build_object('filas', sum(n), 'B', sum(b), 'R', sum(r), 'S', sum(s), 'causas_evaluables', sum(ce)),
                          'por_anio', jsonb_object_agg(anio, jsonb_build_object('filas', n, 'B', b, 'R', r, 'S', s, 'causas_evaluables', ce)))
FROM (SELECT year AS anio, count(*) n, count(*) FILTER (WHERE elegible_b) b, count(*) FILTER (WHERE elegible_r) r,
             count(*) FILTER (WHERE elegible_s) s, count(*) FILTER (WHERE causas_evaluables) ce
      FROM t_cur GROUP BY year) y;

-- CG03 Motivos de exclusión: conteo por motivo (superpuestos) y por combinación; conciliación N - B.
INSERT INTO t_cg
SELECT 'CG03', 'Motivos de exclusión (superpuestos) y combinaciones; N - |B| = filas con algún motivo de B', 'error',
       (SELECT count(*) FILTER (WHERE NOT elegible_b) FROM t_cur)
         = (SELECT count(*) FROM t_cur v WHERE EXISTS (SELECT 1 FROM unnest(v.motivos_exclusion) m
                                                         JOIN ref.motivo_exclusion r ON r.codigo = m AND r.poblacion = 'B')),
       jsonb_build_object(
         'por_motivo', (SELECT jsonb_object_agg(m, n) FROM (SELECT m, count(*) n FROM t_cur, unnest(motivos_exclusion) m GROUP BY m) z),
         'por_combinacion', (SELECT jsonb_object_agg(k, n) FROM (SELECT array_to_string(motivos_exclusion, '+') k, count(*) n
                                                                  FROM t_cur WHERE cardinality(motivos_exclusion) > 0 GROUP BY 1) z));

-- CG04 Identidad (RD04, RD09): copias exactas, claves repetidas distintas, claves incompletas.
INSERT INTO t_cg
SELECT 'CG04', 'Identidad: copias exactas, claves repetidas con contenido distinto, claves incompletas', 'informativo', true,
       jsonb_build_object('grupos_copia_exacta', (SELECT count(*) FROM curado.copia_exacta),
                          'filas_copia_no_representante', (SELECT count(*) FROM curado.identidad_fila WHERE copia_exacta AND NOT representante),
                          'grupos_clave_repetida_distinta', (SELECT count(*) FROM curado.clave_repetida WHERE n_huellas > 1),
                          'filas_clave_repetida_distinta', (SELECT coalesce(sum(n_filas), 0) FROM curado.clave_repetida WHERE n_huellas > 1),
                          'grupos', (SELECT coalesce(jsonb_agg(jsonb_build_object('fecha', flight_date, 'aerolinea', reporting_airline,
                                       'vuelo', flight_number_reporting_airline, 'origen', origin_airport_id, 'destino', dest_airport_id,
                                       'crs_dep_time', crs_dep_time, 'filas', filas) ORDER BY flight_date), '[]')
                                     FROM curado.clave_repetida WHERE n_huellas > 1),
                          'filas_clave_incompleta', (SELECT count(*) FROM t_cur WHERE clave_incompleta),
                          'ejemplos_clave_incompleta', (SELECT coalesce(jsonb_agg(jsonb_build_object('vuelo_id', vuelo_id, 'fecha', flight_date,
                                       'aerolinea', reporting_airline, 'vuelo', flight_number_reporting_airline)), '[]')
                                     FROM (SELECT * FROM t_cur WHERE clave_incompleta LIMIT 10) e));

-- CG05 Estados de vuelo (RD07/RD08) y ejemplos del estado compuesto 1/1.
INSERT INTO t_cg
SELECT 'CG05', 'Estados de vuelo; estado compuesto 1/1 conservado fuera de B/R', 'error',
       NOT EXISTS (SELECT 1 FROM t_cur WHERE estado_vuelo = 'contradictorio' AND (elegible_b OR elegible_r)),
       jsonb_build_object('por_estado', (SELECT jsonb_object_agg(estado_vuelo, n) FROM (SELECT estado_vuelo, count(*) n FROM t_cur GROUP BY 1) z),
                          'contradictorios', (SELECT coalesce(jsonb_agg(jsonb_build_object('vuelo_id', vuelo_id, 'fecha', flight_date,
                                  'aerolinea', reporting_airline, 'vuelo', flight_number_reporting_airline, 'ruta', origin || '-' || dest)
                                  ORDER BY vuelo_id), '[]') FROM t_cur WHERE estado_vuelo = 'contradictorio'));

-- CG06 RD06: medidas de duración inhabilitadas (negativas: NULL analítico; cero: marcado) y conservación del original.
INSERT INTO t_cg
SELECT 'CG06', 'RD06: duraciones negativas o cero inhabilitadas; el original se conserva', 'error',
       NOT EXISTS (SELECT 1 FROM t_cur WHERE (crs_elapsed_time <= 0 AND crs_elapsed_time_an IS NOT NULL)
                     OR (actual_elapsed_time <= 0 AND actual_elapsed_time_an IS NOT NULL) OR (air_time <= 0 AND air_time_an IS NOT NULL)
                     OR (div_actual_elapsed_time <= 0 AND div_actual_elapsed_time_an IS NOT NULL)),
       jsonb_build_object('por_tipo', (SELECT coalesce(jsonb_object_agg(m, n), '{}') FROM (SELECT m, count(*) n FROM t_cur, unnest(medidas_inhabilitadas) m GROUP BY m) z),
                          'negativas', (SELECT coalesce(jsonb_agg(jsonb_build_object('vuelo_id', vuelo_id, 'medidas', medidas_inhabilitadas,
                                         'crs_elapsed_time', crs_elapsed_time, 'div_actual_elapsed_time', div_actual_elapsed_time)
                                         ORDER BY vuelo_id), '[]')
                                        FROM t_cur WHERE array_to_string(medidas_inhabilitadas, ',') LIKE '%negativa%'));

-- CG07 RD05: demoras extremas (> 1440) y velocidad implícita > 700 mph (advertencias, sin recorte).
INSERT INTO t_cg
SELECT 'CG07', 'RD05: demoras > 1440 min y velocidad > 700 mph marcadas, sin recorte', 'informativo', true,
       jsonb_build_object('demora_extrema', count(*) FILTER (WHERE demora_extrema),
                          'dep_delay_gt_1440', count(*) FILTER (WHERE dep_delay > 1440), 'arr_delay_gt_1440', count(*) FILTER (WHERE arr_delay > 1440),
                          'div_arr_delay_gt_1440', count(*) FILTER (WHERE div_arr_delay > 1440),
                          'max_arr_delay', max(arr_delay), 'max_dep_delay', max(dep_delay),
                          'velocidad_elevada', count(*) FILTER (WHERE velocidad_elevada))
FROM t_cur;

-- CG08 Normalización temporal (P09): estados por combinación y aeropuertos con más incoherencias.
INSERT INTO t_cg
SELECT 'CG08', 'Normalización a UTC: salida por zona IANA; llegada validada con CRSElapsedTime y CRSArrTime', 'informativo', true,
       jsonb_build_object(
         'combinaciones', (SELECT jsonb_object_agg(k, n) FROM (SELECT estado_hora_salida || '|' || estado_hora_llegada k, count(*) n FROM t_cur GROUP BY 1) z),
         'salida_real_resuelta', (SELECT count(*) FROM t_cur WHERE sal_real_ok),
         'salida_real_con_dato', (SELECT count(*) FROM t_cur WHERE sal_real_dato),
         'llegada_real_resuelta', (SELECT count(*) FROM t_cur WHERE lleg_real_ok),
         'llegada_real_con_dato_en_r', (SELECT count(*) FROM t_cur WHERE elegible_r AND arr_time_dato),
         'top_aeropuertos_incoherentes', (SELECT coalesce(jsonb_agg(z ORDER BY n DESC), '[]') FROM (
             SELECT origin AS origen, dest AS destino, count(*) n FROM t_cur
             WHERE estado_hora_llegada = 'incoherente_con_duracion' GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 15) z));

-- CG09 Grupos de retraso BTS coherentes con ArrDelay en R (dim_grupo_retraso resuelve categoría y severidad).
INSERT INTO t_cg
SELECT 'CG09', 'ArrivalDelayGroups = piso(ArrDelay/15) acotado a [-2, 12] en R', 'advertencia',
       count(*) FILTER (WHERE arrival_delay_groups IS DISTINCT FROM greatest(-2, least(12, floor(arr_delay / 15.0)))::int) = 0,
       jsonb_build_object('evaluados', count(*),
                          'incoherentes', count(*) FILTER (WHERE arrival_delay_groups IS DISTINCT FROM greatest(-2, least(12, floor(arr_delay / 15.0)))::int))
FROM t_cur WHERE elegible_r;

-- CG10 Causas (C09 + documento 08): R retrasada, evaluables y motivo de no evaluación.
INSERT INTO t_cg
SELECT 'CG10', 'Causas: R con ArrDelay>=15; evaluables solo con 5 causas válidas y |suma - ArrDelayMinutes| <= 0,5', 'error',
       NOT EXISTS (SELECT 1 FROM t_cur WHERE causas_evaluables AND (NOT elegible_r OR arr_delay < 15 OR retraso_total_causas IS NULL
                     OR abs(retraso_total_causas - arr_delay_minutes) > 0.5)),
       jsonb_build_object('r_retrasada', count(*), 'evaluables', count(*) FILTER (WHERE causas_evaluables),
                          'falta_alguna_causa', count(*) FILTER (WHERE carrier_delay IS NULL OR weather_delay IS NULL OR nas_delay IS NULL
                                                                 OR security_delay IS NULL OR late_aircraft_delay IS NULL),
                          'diferencia_mayor_0_5', count(*) FILTER (WHERE NOT causas_evaluables AND diferencia_causas_llegada IS NOT NULL),
                          'causa_principal', (SELECT jsonb_object_agg(coalesce(causa_principal, 'NULL'), n) FROM
                                               (SELECT causa_principal, count(*) n FROM t_cur WHERE causas_evaluables GROUP BY 1) z))
FROM t_cur WHERE elegible_r AND arr_delay >= 15;

-- CG11 Códigos especiales (RD10): DivAirportLandings = 9 y CancellationCode por año.
INSERT INTO t_cg
SELECT 'CG11', 'Códigos especiales: DivAirportLandings=9 (retorno aéreo y cancelación) y CancellationCode por año', 'informativo', true,
       jsonb_build_object(
         'div_airport_landings_9', (SELECT jsonb_object_agg(estado_vuelo, n) FROM (SELECT estado_vuelo, count(*) n FROM t_cur
                                    WHERE div_airport_landings = 9 GROUP BY 1) z),
         'conteo_derivado_nulo_para_9', (SELECT count(*) FROM t_cur WHERE div_airport_landings = 9 AND conteo_aterrizajes_desvio IS NULL),
         'cancellation_code_por_anio', (SELECT jsonb_object_agg(anio, codigos) FROM (SELECT year anio, jsonb_object_agg(coalesce(cancellation_code, 'NULL'), n) codigos
                                         FROM (SELECT year, cancellation_code, count(*) n FROM t_cur WHERE cancelled = 1 GROUP BY 1, 2) a GROUP BY year) b));

-- CG12 Miembros desconocidos (-1) por clave foránea de los hechos.
INSERT INTO t_cg
SELECT 'CG12', 'Claves no resueltas (miembro desconocido: -1; -98 en grupos de retraso) por dimensión en fact_vuelos', 'advertencia',
       count(*) FILTER (WHERE fecha_key = -1 OR aerolinea_key = -1 OR estado_vuelo_key = -1 OR ruta_key = -1) = 0,
       jsonb_build_object('fecha', count(*) FILTER (WHERE fecha_key = -1), 'aerolinea', count(*) FILTER (WHERE aerolinea_key = -1),
                          'origen', count(*) FILTER (WHERE aeropuerto_origen_key = -1), 'destino', count(*) FILTER (WHERE aeropuerto_destino_key = -1),
                          'ruta', count(*) FILTER (WHERE ruta_key = -1), 'bloque_salida', count(*) FILTER (WHERE bloque_salida_key = -1),
                          'bloque_llegada', count(*) FILTER (WHERE bloque_llegada_key = -1), 'estado', count(*) FILTER (WHERE estado_vuelo_key = -1),
                          'grupo_llegada', count(*) FILTER (WHERE grupo_retraso_llegada_key = -98),
                          'grupo_salida', count(*) FILTER (WHERE grupo_retraso_salida_key = -98),
                          'grupo_distancia', count(*) FILTER (WHERE grupo_distancia_key = -1))
FROM dw.fact_vuelos;

-- CG13 Cardinalidad del desvío: una fila por DivN informado; todo aterrizaje pertenece a un hecho (FK).
INSERT INTO t_cg
SELECT 'CG13', 'fact_desvio_aterrizaje: filas, vuelos distintos, secuencias y aeropuertos no resueltos', 'informativo', true,
       jsonb_build_object('filas', count(*), 'vuelos', count(DISTINCT vuelo_id),
                          'por_secuencia', (SELECT jsonb_object_agg(secuencia, n) FROM (SELECT secuencia, count(*) n FROM dw.fact_desvio_aterrizaje GROUP BY 1) z),
                          'aeropuerto_desconocido', count(*) FILTER (WHERE aeropuerto_key = -1))
FROM dw.fact_desvio_aterrizaje;

-- CG14 Vigencia de la versión de aeropuerto del día del vuelo (unión exacta por SeqID).
INSERT INTO t_cg
SELECT 'CG14', 'Versión de aeropuerto (SeqID) vigente en FlightDate', 'informativo', true,
       jsonb_build_object('origen_fuera_de_vigencia', count(*) FILTER (WHERE f.fecha_key <> -1 AND o.aeropuerto_key <> -1 AND NOT (d.fecha BETWEEN o.fecha_inicio_vigencia AND coalesce(o.fecha_fin_vigencia, '9999-12-31'))),
                          'evaluados', count(*))
FROM dw.fact_vuelos f JOIN dw.dim_fecha d ON d.fecha_key = f.fecha_key JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = f.aeropuerto_origen_key;

-- CG15 Dimensiones: unicidad de claves naturales y solapes SCD2 de aeropuerto por airport_id.
INSERT INTO t_cg
SELECT 'CG15', 'Dimensiones: claves naturales únicas; SCD2 de aerolínea sin solapes (EXCLUDE); solapes de aeropuerto informados', 'error',
       (SELECT count(*) = count(DISTINCT (origen_airport_id, destino_airport_id)) FROM dw.dim_ruta WHERE ruta_key <> -1),
       jsonb_build_object('dim_aerolinea', (SELECT count(*) FROM dw.dim_aerolinea), 'transiciones', (SELECT count(*) FROM dw.dim_aerolinea WHERE es_transicion),
                          'dim_aeropuerto', (SELECT count(*) FROM dw.dim_aeropuerto), 'airport_id', (SELECT count(DISTINCT airport_id) FROM dw.dim_aeropuerto),
                          'solapes_aeropuerto', (SELECT count(*) FROM dw.dim_aeropuerto a JOIN dw.dim_aeropuerto b ON a.airport_id = b.airport_id
                                                  AND a.aeropuerto_key < b.aeropuerto_key
                                                  AND daterange(a.fecha_inicio_vigencia, a.fecha_fin_vigencia, '[]') && daterange(b.fecha_inicio_vigencia, b.fecha_fin_vigencia, '[]')),
                          'dim_ruta', (SELECT count(*) FROM dw.dim_ruta), 'dim_fecha', (SELECT count(*) FROM dw.dim_fecha));

-- CG16 KPIs K01-K22: el detalle (fact_vuelos) y los agregados (agg_ruta_mensual) producen exactamente los mismos valores.
INSERT INTO t_cg
SELECT 'CG16', 'KPIs globales: detalle = agregados (K01-K10, K12-K22); K11 detalle = agg_mediana', 'error',
       d.k01 = g.k01_volumen_b AND d.k02 = g.k02_llegadas_r AND d.k03 = g.k03_puntualidad_llegada_pct
       AND d.k04 = g.k04_llegadas_retrasadas_pct AND d.k05 = g.k05_cancelaciones_pct AND d.k06 = g.k06_desvios_pct
       AND d.k07 = g.k07_cumplimiento_programado_pct AND d.k08 = g.k08_demora_media_no_negativa_min
       AND d.k09 = g.k09_diferencia_media_con_signo_min AND d.k10 = g.k10_severidad_media_retrasados_min
       AND d.k11 = (SELECT mediana_retraso_retrasados FROM dw.agg_mediana WHERE nivel = 'total')
       AND d.k12 = g.k12_puntualidad_salida_pct_propuesto AND d.k13 = g.k13_demora_media_salida_min_propuesto
       AND d.k14 = g.k14_llegadas_anticipadas_pct_propuesto AND d.k15 = g.k15_retrasos_severos_pct_propuesto
       AND d.k17 = g.k17_rodaje_salida_medio_min_propuesto AND d.k18 = g.k18_diferencia_duracion_min_propuesto
       AND d.k19 = g.k19_recuperacion_en_vuelo_min_propuesto AND d.k21 = g.k21_retornos_puerta_pct_propuesto
       AND d.k22 = g.k22_minutos_retraso_llegada_propuesto,
       jsonb_build_object('detalle', to_jsonb(d), 'agregados', to_jsonb(g))
FROM publica.v_kpi_global_detalle d CROSS JOIN publica.v_kpi_global g;

-- CG17 Q01-Q15 y C01-C12 globales (suma de los resultados por periodo calculados en el staging).
INSERT INTO t_cg
SELECT 'CG17', 'Q01-Q15 (DA) y C01-C12 (DE): evaluados e incumplimientos globales', 'informativo', true,
       jsonb_object_agg(regla, jsonb_build_object('evaluados', ev, 'incumplimientos', inc))
FROM (SELECT regla, sum(evaluados) ev, sum(incumplimientos) inc FROM calidad.resultado_regla
      WHERE periodo IN (SELECT periodo FROM control.v_carga_vigente) GROUP BY regla) r;

-- CG18 Calendario: festivos observados por año, Juneteenth 2021 y Año Nuevo 2022 observado el 31/12/2021.
INSERT INTO t_cg
SELECT 'CG18', 'Calendario federal: observados por año, Juneteenth 2021-06-18, Año Nuevo 2022 observado 2021-12-31', 'error',
       (SELECT es_festivo_observado FROM ref.calendario_dia WHERE fecha = '2021-06-18')
       AND (SELECT es_festivo_observado FROM ref.calendario_dia WHERE fecha = '2021-12-31')
       AND NOT (SELECT es_festivo_observado FROM ref.calendario_dia WHERE fecha = '2011-01-01')
       AND (SELECT count(*) FROM t_cur v JOIN ref.calendario_dia c ON c.fecha = v.flight_date) = (SELECT count(*) FROM t_cur),
       (SELECT jsonb_object_agg(anio, n) FROM (SELECT anio, count(*) FILTER (WHERE es_festivo_observado) n FROM ref.calendario_dia
                                              WHERE cobertura_validada GROUP BY anio) z);

-- CG19 Zonas horarias: aeropuertos sin zona y offsets verificados.
INSERT INTO t_cg
SELECT 'CG19', 'Zonas IANA: asignadas y con offset estándar = Master Coordinate', 'error',
       NOT EXISTS (SELECT 1 FROM ref.aeropuerto_zona WHERE zona_iana IS NOT NULL AND NOT coincide_offset),
       jsonb_build_object('aeropuertos', count(*), 'con_zona', count(zona_iana), 'por_zona',
                          (SELECT jsonb_object_agg(coalesce(zona_iana, 'SIN_ZONA'), n) FROM (SELECT zona_iana, count(*) n FROM ref.aeropuerto_zona GROUP BY 1) z))
FROM ref.aeropuerto_zona;

-- CG20 Historial de transformaciones (idempotencia: repeticiones no agregan filas, solo reemplazan particiones).
INSERT INTO t_cg
SELECT 'CG20', 'Historial: ejecuciones por capa (las repeticiones reemplazan particiones; no duplican)', 'informativo', true,
       (SELECT jsonb_object_agg(capa, jsonb_build_object('registros', n, 'periodos', p)) FROM
          (SELECT capa, count(*) n, count(DISTINCT periodo) p FROM control.transformacion_periodo GROUP BY capa) z);

INSERT INTO calidad.control_global (id_ejecucion, control, descripcion, clase, estado, resultado)
SELECT '__ID__', control, descripcion, clase,
       CASE WHEN clase = 'informativo' THEN 'informativo' WHEN cumple THEN 'ok' ELSE 'incumple' END, coalesce(resultado, '{}'::jsonb)
FROM t_cg;
SELECT control || ' ' || CASE WHEN clase = 'informativo' THEN 'informativo' WHEN cumple THEN 'ok' ELSE 'INCUMPLE' END FROM t_cg ORDER BY control;
SELECT control.afirmar(NOT EXISTS (SELECT 1 FROM t_cg WHERE clase = 'error' AND cumple IS DISTINCT FROM true),
       'controles globales de clase error: todos cumplen');
