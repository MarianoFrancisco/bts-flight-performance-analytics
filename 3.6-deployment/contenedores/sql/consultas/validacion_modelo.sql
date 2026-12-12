-- Validaciones TC13-TC17 del modelo físico (casos de aceptación del BI Analyst). Solo lectura.
-- Resultado sobre los 132 meses en Docker: resultados/evidencias/validacion_TC13_TC17_docker.txt
\pset footer off
\timing on
SET work_mem = '64MB';
\echo '== TC13 Uniones: fact_vuelos frente a fact_vuelos unido a sus 9 dimensiones (12 claves)'
SELECT (SELECT count(*) FROM dw.fact_vuelos) AS filas_fact,
       (SELECT count(*) FROM dw.fact_vuelos f
          JOIN dw.dim_fecha d ON d.fecha_key = f.fecha_key
          JOIN dw.dim_aerolinea a ON a.aerolinea_key = f.aerolinea_key
          JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = f.aeropuerto_origen_key
          JOIN dw.dim_aeropuerto de ON de.aeropuerto_key = f.aeropuerto_destino_key
          JOIN dw.dim_ruta r ON r.ruta_key = f.ruta_key
          JOIN dw.dim_bloque_horario bs ON bs.bloque_horario_key = f.bloque_salida_key
          JOIN dw.dim_bloque_horario bl ON bl.bloque_horario_key = f.bloque_llegada_key
          JOIN dw.dim_estado_vuelo e ON e.estado_vuelo_key = f.estado_vuelo_key
          JOIN dw.dim_grupo_retraso gl ON gl.grupo_retraso_key = f.grupo_retraso_llegada_key
          JOIN dw.dim_grupo_retraso gs ON gs.grupo_retraso_key = f.grupo_retraso_salida_key
          JOIN dw.dim_grupo_distancia gd ON gd.grupo_distancia_key = f.grupo_distancia_key
          JOIN dw.dim_lote_carga l ON l.lote_key = f.lote_key) AS filas_unidas;
\echo '== TC14 Claves sin resolver (miembro desconocido) por clave foránea'
SELECT count(*) FILTER (WHERE fecha_key = -1) fecha, count(*) FILTER (WHERE aerolinea_key = -1) aerolinea,
       count(*) FILTER (WHERE aeropuerto_origen_key = -1) origen, count(*) FILTER (WHERE aeropuerto_destino_key = -1) destino,
       count(*) FILTER (WHERE ruta_key = -1) ruta, count(*) FILTER (WHERE bloque_salida_key = -1) bloque_salida,
       count(*) FILTER (WHERE bloque_llegada_key = -1) bloque_llegada, count(*) FILTER (WHERE estado_vuelo_key = -1) estado,
       count(*) FILTER (WHERE grupo_retraso_llegada_key = -98) grupo_llegada, count(*) FILTER (WHERE grupo_retraso_salida_key = -98) grupo_salida,
       count(*) FILTER (WHERE grupo_distancia_key = -1) distancia, count(*) FILTER (WHERE lote_key = -1) lote
FROM dw.fact_vuelos;
\echo '== TC15 SCD2 aerolínea: EV en 2011 y en 2015'
SELECT d.anio, a.codigo_aerolinea, a.nombre_aerolinea, a.nombre_actual, count(*) vuelos
FROM dw.fact_vuelos f JOIN dw.dim_aerolinea a USING (aerolinea_key) JOIN dw.dim_fecha d USING (fecha_key)
WHERE f.vuelo_id BETWEEN 201101 * 10000000::bigint AND 201112 * 10000000::bigint + 9999999 AND a.codigo_aerolinea = 'EV' GROUP BY 1,2,3,4
UNION ALL
SELECT d.anio, a.codigo_aerolinea, a.nombre_aerolinea, a.nombre_actual, count(*)
FROM dw.fact_vuelos f JOIN dw.dim_aerolinea a USING (aerolinea_key) JOIN dw.dim_fecha d USING (fecha_key)
WHERE f.vuelo_id BETWEEN 201501 * 10000000::bigint AND 201512 * 10000000::bigint + 9999999 AND a.codigo_aerolinea = 'EV' GROUP BY 1,2,3,4 ORDER BY 1;
\echo '== TC16 SCD2 aeropuerto: ATL como origen en 2011-06 y 2011-07'
SELECT f.periodo, ap.airport_id, f.aeropuerto_origen_key AS airport_seq_id, count(*) vuelos
FROM dw.fact_vuelos f JOIN dw.dim_aeropuerto ap ON ap.aeropuerto_key = f.aeropuerto_origen_key
WHERE f.vuelo_id BETWEEN 201106 * 10000000::bigint AND 201107 * 10000000::bigint + 9999999 AND ap.codigo_aeropuerto = 'ATL'
GROUP BY 1,2,3 ORDER BY 1,3;
\echo '== TC17 Agregado frente a detalle por mes (132 meses)'
WITH ag AS (SELECT mes_key / 100 AS periodo, sum(n_b) n_b FROM dw.agg_ruta_mensual GROUP BY 1),
     de AS (SELECT periodo, count(*) FILTER (WHERE elegible_b) n_b FROM dw.fact_vuelos GROUP BY 1)
SELECT count(*) AS meses, count(*) FILTER (WHERE ag.n_b = de.n_b) AS meses_iguales, sum(ag.n_b) AS suma_agregado, sum(de.n_b) AS suma_detalle
FROM ag FULL JOIN de USING (periodo);
