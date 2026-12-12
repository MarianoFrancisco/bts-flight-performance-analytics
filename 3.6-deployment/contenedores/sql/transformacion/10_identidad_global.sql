-- PLANTILLA: identidad global sobre TODO staging.vuelos (RD04, C06/C07 entre archivos). __VR__ = versión de reglas.
-- Copia exacta  = misma huella_fila (SHA-256 de los 110 campos del registro original).
-- Clave repetida distinta = misma clave candidata completa con más de una huella.
-- Representante determinista de copias exactas: menor (periodo = archivo mensual, registro_ordinal).
-- Optimización: primero se identifican las huellas/claves repetidas con un agregado ligero (count) y solo
-- después se recuperan sus filas; así no se construyen agregados JSON para los ~66,8 M grupos únicos.
TRUNCATE curado.copia_exacta, curado.clave_repetida, curado.identidad_fila;

CREATE TEMP TABLE t_huella_rep ON COMMIT DROP AS
SELECT huella_fila FROM staging.vuelos GROUP BY huella_fila HAVING count(*) > 1;

INSERT INTO curado.copia_exacta (huella_fila, n_copias, representante, filas, version_reglas)
SELECT s.huella_fila, count(*),
       (jsonb_agg(jsonb_build_object('periodo', s.periodo, 'registro_ordinal', s.registro_ordinal)
                  ORDER BY s.periodo, s.registro_ordinal)) -> 0,
       jsonb_agg(jsonb_build_object('periodo', s.periodo, 'registro_ordinal', s.registro_ordinal) ORDER BY s.periodo, s.registro_ordinal),
       '__VR__'
FROM staging.vuelos s JOIN t_huella_rep r USING (huella_fila)
GROUP BY s.huella_fila;

CREATE TEMP TABLE t_clave_rep ON COMMIT DROP AS
SELECT flight_date, reporting_airline, flight_number_reporting_airline, origin_airport_id, dest_airport_id, crs_dep_time
FROM staging.vuelos
WHERE flight_date IS NOT NULL AND reporting_airline IS NOT NULL AND flight_number_reporting_airline IS NOT NULL
  AND origin_airport_id IS NOT NULL AND dest_airport_id IS NOT NULL AND crs_dep_time IS NOT NULL
GROUP BY 1, 2, 3, 4, 5, 6 HAVING count(*) > 1;

INSERT INTO curado.clave_repetida
SELECT md5(concat_ws('|', s.flight_date, s.reporting_airline, s.flight_number_reporting_airline, s.origin_airport_id,
                     s.dest_airport_id, s.crs_dep_time)),
       s.flight_date, s.reporting_airline, s.flight_number_reporting_airline, s.origin_airport_id, s.dest_airport_id, s.crs_dep_time,
       count(*), count(DISTINCT s.huella_fila),
       jsonb_agg(jsonb_build_object('periodo', s.periodo, 'registro_ordinal', s.registro_ordinal,
                                    'huella', encode(s.huella_fila, 'hex')) ORDER BY s.periodo, s.registro_ordinal),
       '__VR__'
FROM staging.vuelos s
JOIN t_clave_rep k USING (flight_date, reporting_airline, flight_number_reporting_airline, origin_airport_id, dest_airport_id, crs_dep_time)
GROUP BY s.flight_date, s.reporting_airline, s.flight_number_reporting_airline, s.origin_airport_id, s.dest_airport_id, s.crs_dep_time;

INSERT INTO curado.identidad_fila (periodo, registro_ordinal, clave_duplicada, copia_exacta, representante)
SELECT periodo, registro_ordinal, bool_or(cd), bool_or(ce), bool_and(rep)
FROM (
  SELECT (f ->> 'periodo')::int AS periodo, (f ->> 'registro_ordinal')::int AS registro_ordinal,
         true AS cd, false AS ce, true AS rep
  FROM curado.clave_repetida, jsonb_array_elements(filas) f WHERE n_huellas > 1
  UNION ALL
  SELECT (f ->> 'periodo')::int, (f ->> 'registro_ordinal')::int, false, true, f = representante
  FROM curado.copia_exacta, jsonb_array_elements(filas) f
) x
GROUP BY periodo, registro_ordinal;

-- Coherencia con el diagnóstico por archivo del staging (Python): las colisiones intra-archivo deben estar incluidas.
SELECT control.afirmar(
  (SELECT coalesce(sum((contenido -> 'identificacion' ->> 'grupos_clave_repetida')::int), 0) FROM calidad.resumen_periodo)
  <= (SELECT count(*) FROM curado.clave_repetida),
  'identidad global: incluye todos los grupos de clave repetida detectados por archivo');
