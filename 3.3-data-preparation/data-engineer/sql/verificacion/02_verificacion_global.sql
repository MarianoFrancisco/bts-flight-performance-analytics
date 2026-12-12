-- Verificaciones globales (todas las particiones cargadas). Detectan coincidencias ENTRE archivos,
-- relevantes si algún archivo contiene registros fuera de su periodo nominal.
-- Informativa en duplicados/colisiones (los lista); aserción en conciliación global.
\set ON_ERROR_STOP on

-- G1 Cada periodo cargado cuadra
SELECT control.afirmar(bool_and(cuadra), 'G1 todos los periodos vigentes cuadran') FROM control.v_carga_vigente;

-- G2 Claves candidatas repetidas en periodos (archivos) DISTINTOS
SELECT flight_date, reporting_airline, flight_number_reporting_airline, origin_airport_id, dest_airport_id, crs_dep_time,
       array_agg(periodo || ':' || registro_ordinal ORDER BY periodo, registro_ordinal) AS registros,
       count(DISTINCT huella_fila) AS versiones_distintas,
       CASE WHEN count(DISTINCT huella_fila) = 1 THEN 'duplicado_exacto' ELSE 'colision' END AS tipo
FROM staging.vuelos
WHERE crs_dep_time IS NOT NULL
GROUP BY 1, 2, 3, 4, 5, 6
HAVING count(DISTINCT periodo) > 1;

-- G3 Huellas idénticas en archivos distintos
SELECT huella_fila, array_agg(periodo || ':' || registro_ordinal) AS registros
FROM staging.vuelos GROUP BY huella_fila HAVING count(DISTINCT periodo) > 1;
