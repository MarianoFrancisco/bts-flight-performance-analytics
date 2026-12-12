-- Consultas de ejemplo sobre la base bts_vuelos (PostgreSQL en Docker, 127.0.0.1:5433).
-- Las mismas consultas funcionan en DuckDB cambiando las tablas por read_parquet('datos/...').

-- 1) Puntualidad de llegada (K03) por año, sobre la población R
SELECT d.anio, 100.0 * count(*) FILTER (WHERE f.retraso_llegada < 15) / nullif(count(*), 0) AS k03_puntualidad
FROM dw.fact_vuelos f JOIN dw.dim_fecha d USING (fecha_key)
WHERE f.elegible_r
GROUP BY d.anio ORDER BY d.anio;

-- 2) Los mismos KPIs ya calculados desde los agregados (cociente de sumas)
SELECT anio, k01_volumen_b, k02_llegadas_r, k03_puntualidad_llegada_pct, k05_cancelaciones_pct
FROM publica.v_kpi_anual ORDER BY anio;

-- 3) Cancelaciones por motivo en 2020 (código D = seguridad, contexto COVID-19)
SELECT e.codigo_cancelacion, e.descripcion_cancelacion, count(*) AS cancelados
FROM dw.fact_vuelos f JOIN dw.dim_estado_vuelo e USING (estado_vuelo_key)
WHERE f.elegible_b AND f.cancelado = 1 AND f.periodo BETWEEN 202001 AND 202012
GROUP BY 1, 2 ORDER BY 3 DESC;

-- 4) Aeropuertos de origen con más llegadas retrasadas (con denominador visible)
SELECT o.origen_codigo, o.origen_nombre_actual, sum(g.n_r) AS llegadas_r,
       round(100.0 * sum(g.n_t) / nullif(sum(g.n_r), 0), 2) AS pct_retrasadas
FROM dw.agg_ruta_mensual g JOIN publica.v_aeropuerto_origen o ON o.aeropuerto_origen_key = g.aeropuerto_origen_key
GROUP BY 1, 2 HAVING sum(g.n_r) >= 100000 ORDER BY pct_retrasadas DESC LIMIT 15;

-- 5) Motivos de exclusión (se superponen: no sumar entre filas)
SELECT m AS motivo, count(*) FROM curado.vuelo, unnest(motivos_exclusion) m GROUP BY 1 ORDER BY 2 DESC;

-- 6) Trazabilidad: de un vuelo al archivo y línea originales. vuelo_id = periodo * 10^7 + línea del CSV, así que
--    2017030372375 es la línea 372.375 del CSV de marzo de 2017. curado.vuelo está particionada por periodo y su clave
--    es (periodo, registro_ordinal): filtrar por periodo hace que PostgreSQL lea solo esa partición.
SELECT vuelo_id, periodo, registro_ordinal, flight_date, reporting_airline, flight_number_reporting_airline, origin, dest
FROM curado.vuelo WHERE periodo = 201703 AND registro_ordinal = 372375;
