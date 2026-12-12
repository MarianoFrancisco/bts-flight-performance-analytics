-- Ejemplo REAL generado por src/bts_etl/cargador_pg.py (script_carga) para enero de 2011. Lo produce y ejecuta
-- `python -I -B ejecutar.py cargar-todo --periodos 201101` con `psql -1` (una transacción). Las rutas se reemplazaron
-- por <carpeta_salidas>; no se ejecuta a mano.
\set ON_ERROR_STOP on
-- 0) Protección: solo la base del proyecto tiene un marcador aceptado.
SELECT control.afirmar(EXISTS (SELECT 1 FROM control.instancia WHERE id = ANY (ARRAY['bts-grupo3-docker'])), 'instancia del proyecto verificada (marcador aceptado; no es el PostgreSQL nativo)');
-- 1) Procedencia y ejecución
CREATE TEMP TABLE t_archivo (LIKE control.archivo_fuente INCLUDING DEFAULTS) ON COMMIT DROP;
ALTER TABLE t_archivo DROP COLUMN registrado_utc;
\copy t_archivo FROM '<carpeta_salidas>/staging/periodo=201101/_carga/archivo_fuente.csv' WITH (FORMAT csv)
INSERT INTO control.archivo_fuente (periodo, anio, mes, archivo, bytes, sha256, lineas_fisicas, cabecera_sha256, fuente)
SELECT * FROM t_archivo
ON CONFLICT (periodo) DO UPDATE SET archivo = EXCLUDED.archivo, bytes = EXCLUDED.bytes, sha256 = EXCLUDED.sha256,
  lineas_fisicas = EXCLUDED.lineas_fisicas, cabecera_sha256 = EXCLUDED.cabecera_sha256, fuente = EXCLUDED.fuente,
  registrado_utc = now();
CREATE TEMP TABLE t_ejecucion (LIKE control.ejecucion) ON COMMIT DROP;
\copy t_ejecucion FROM '<carpeta_salidas>/staging/periodo=201101/_carga/ejecucion.csv' WITH (FORMAT csv)
INSERT INTO control.ejecucion SELECT * FROM t_ejecucion
ON CONFLICT (id_ejecucion) DO UPDATE SET fin_utc = EXCLUDED.fin_utc, estado = EXCLUDED.estado, detalle = EXCLUDED.detalle;
-- 2) Staging (reemplazo idempotente de la partición del mes)
CREATE TABLE IF NOT EXISTS staging.vuelos_p201101 PARTITION OF staging.vuelos FOR VALUES IN (201101);
TRUNCATE staging.vuelos_p201101;
\copy staging.vuelos (periodo, registro_ordinal, huella_fila, year, quarter, month, dayof_month, day_of_week, flight_date, reporting_airline, dot_id_reporting_airline, iata_code_reporting_airline, tail_number, flight_number_reporting_airline, origin_airport_id, origin_airport_seq_id, origin_city_market_id, origin, origin_city_name, origin_state, origin_state_fips, origin_state_name, origin_wac, dest_airport_id, dest_airport_seq_id, dest_city_market_id, dest, dest_city_name, dest_state, dest_state_fips, dest_state_name, dest_wac, crs_dep_time, dep_time, dep_delay, dep_delay_minutes, dep_del15, departure_delay_groups, dep_time_blk, taxi_out, wheels_off, wheels_on, taxi_in, crs_arr_time, arr_time, arr_delay, arr_delay_minutes, arr_del15, arrival_delay_groups, arr_time_blk, cancelled, cancellation_code, diverted, crs_elapsed_time, actual_elapsed_time, air_time, flights, distance, distance_group, carrier_delay, weather_delay, nas_delay, security_delay, late_aircraft_delay, first_dep_time, total_add_g_time, longest_add_g_time, div_airport_landings, div_reached_dest, div_actual_elapsed_time, div_arr_delay, div_distance, div1_airport, div1_airport_id, div1_airport_seq_id, div1_wheels_on, div1_total_g_time, div1_longest_g_time, div1_wheels_off, div1_tail_num, div2_airport, div2_airport_id, div2_airport_seq_id, div2_wheels_on, div2_total_g_time, div2_longest_g_time, div2_wheels_off, div2_tail_num, div3_airport, div3_airport_id, div3_airport_seq_id, div3_wheels_on, div3_total_g_time, div3_longest_g_time, div3_wheels_off, div3_tail_num, div4_airport, div4_airport_id, div4_airport_seq_id, div4_wheels_on, div4_total_g_time, div4_longest_g_time, div4_wheels_off, div4_tail_num, div5_airport, div5_airport_id, div5_airport_seq_id, div5_wheels_on, div5_total_g_time, div5_longest_g_time, div5_wheels_off, div5_tail_num, col_110_sin_nombre) FROM pstdin WITH (FORMAT csv, HEADER true)
-- 3) Hallazgos fila a fila (FORCE_NOT_NULL: en reglas de registro la columna es '' y no NULL)
CREATE TABLE IF NOT EXISTS calidad.hallazgo_p201101 PARTITION OF calidad.hallazgo FOR VALUES IN (201101);
TRUNCATE calidad.hallazgo_p201101;
\copy calidad.hallazgo (periodo, registro_ordinal, regla, columna, valor) FROM '<carpeta_salidas>/staging/periodo=201101/_carga/hallazgos.csv' WITH (FORMAT csv, HEADER true, FORCE_NOT_NULL (columna))
-- 4) Resultados agregados por regla
DELETE FROM calidad.resultado_regla WHERE periodo = 201101;
CREATE TEMP TABLE t_reglas (periodo integer, regla text, columna text, evaluados bigint, incumplimientos bigint,
                            hallazgos_escritos bigint) ON COMMIT DROP;
\copy t_reglas FROM '<carpeta_salidas>/staging/periodo=201101/_carga/reglas.csv' WITH (FORMAT csv)
INSERT INTO calidad.resultado_regla (periodo, regla, columna, evaluados, incumplimientos, hallazgos_escritos, version_reglas, id_ejecucion)
SELECT periodo, regla, coalesce(columna, ''), evaluados, incumplimientos, hallazgos_escritos,
       'QC-3.0', '20261211T153712Z-0e1741' FROM t_reglas;
-- 5) Resumen completo
CREATE TEMP TABLE t_resumen (periodo integer, id_ejecucion text, contenido jsonb) ON COMMIT DROP;
\copy t_resumen FROM '<carpeta_salidas>/staging/periodo=201101/_carga/resumen.csv' WITH (FORMAT csv)
INSERT INTO calidad.resumen_periodo SELECT * FROM t_resumen
ON CONFLICT (periodo) DO UPDATE SET id_ejecucion = EXCLUDED.id_ejecucion, contenido = EXCLUDED.contenido;
-- 6) Historial y conciliación (cualquier fallo revierte TODO)
INSERT INTO control.carga_periodo (periodo, id_ejecucion, sha256_fuente, clave_idempotencia, filas_esperadas, filas_cargadas,
                                   hallazgos_esperados, hallazgos_cargados, reglas_esperadas, reglas_cargadas)
SELECT 201101, '20261211T153712Z-0e1741', 'd4b1e9d2f8b5ec2cbcf9ae90c490412afbc9f8dce69af99f3bd750654b63011b', '6283ecfbd42eb634df077e8901d313ad852e4c6248c41f584c29911e0b2ae872',
       494400, (SELECT count(*) FROM staging.vuelos_p201101),
       1008, (SELECT count(*) FROM calidad.hallazgo_p201101),
       114, (SELECT count(*) FROM calidad.resultado_regla WHERE periodo = 201101);
SELECT control.afirmar(filas_cargadas = filas_esperadas, 'staging 201101: filas cargadas = ' || filas_esperadas),
       control.afirmar(hallazgos_cargados = hallazgos_esperados, 'hallazgos 201101 completos'),
       control.afirmar(reglas_cargadas = reglas_esperadas, 'reglas 201101 completas')
FROM control.carga_periodo WHERE periodo = 201101 ORDER BY id DESC LIMIT 1;
