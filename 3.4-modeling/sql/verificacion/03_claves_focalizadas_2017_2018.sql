-- Verificación focalizada de los 4 grupos reportados por el Data Analyst predictivo (clave con Origin/Dest)
-- y comprobación con OriginAirportID/DestAirportID. Solo lectura; NO elimina filas.
-- Requiere cargados los periodos 201705, 201707, 201711, 201806.
WITH objetivos(flight_date, aerolinea, vuelo, origen, destino) AS (VALUES
    (date '2017-05-21', 'F9', '170',  'DEN', 'PHL'),
    (date '2017-07-05', 'AS', '608',  'SEA', 'LAS'),
    (date '2017-11-16', 'OO', '4529', 'MSP', 'DLH'),
    (date '2018-06-21', 'YX', '3624', 'DEN', 'XNA'))
SELECT s.periodo, s.registro_ordinal, s.flight_date, s.reporting_airline, s.flight_number_reporting_airline,
       s.origin, s.dest, s.origin_airport_id, s.dest_airport_id, s.crs_dep_time,
       count(*) OVER (PARTITION BY s.flight_date, s.reporting_airline, s.flight_number_reporting_airline,
                                   s.origin, s.dest, s.crs_dep_time) AS filas_clave_codigos,
       count(*) OVER (PARTITION BY s.flight_date, s.reporting_airline, s.flight_number_reporting_airline,
                                   s.origin_airport_id, s.dest_airport_id, s.crs_dep_time) AS filas_clave_airport_id,
       s.dep_time, s.arr_time, s.cancelled, s.diverted, s.tail_number, encode(s.huella_fila, 'hex') AS huella
FROM staging.vuelos s
JOIN objetivos o ON s.flight_date = o.flight_date AND s.reporting_airline = o.aerolinea
                AND s.flight_number_reporting_airline = o.vuelo AND s.origin = o.origen AND s.dest = o.destino
ORDER BY s.flight_date, s.registro_ordinal;
