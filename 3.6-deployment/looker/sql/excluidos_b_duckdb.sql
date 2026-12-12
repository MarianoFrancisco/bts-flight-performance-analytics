-- Filas fuera de B (22) para la tabla de excluidos de la página 1.
-- Ejecutar desde data-analysis-project/data:
--   duckdb -c ".read ../2-bi-analyst/looker/sql/excluidos_b_duckdb.sql"
COPY (
    SELECT fl_date AS fecha,
           carrier_code AS codigo_aerolinea,
           flight_number AS numero_vuelo,
           origin AS origen_codigo,
           dest AS destino_codigo,
           array_to_string(motivos_exclusion, ', ') AS motivos_exclusion,
           motivos_exclusion[1] AS motivo_principal
    FROM read_parquet('datos/descriptivo/**/*.parquet', hive_partitioning = true)
    WHERE NOT elegible_b
    ORDER BY fecha, codigo_aerolinea, numero_vuelo
) TO '../2-bi-analyst/looker/datos/excluidos_b.csv' (HEADER, DELIMITER ',');
