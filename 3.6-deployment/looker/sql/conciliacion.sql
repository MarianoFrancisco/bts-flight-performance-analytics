-- Conciliación de las vistas lk_* con las vistas de indicadores de Data Engineering.
-- Ejecutar en BigQuery después de vistas_looker.sql. Toda fila debe dar dif = 0.

WITH
ruta AS (
  SELECT
    SUM(n_b) AS k01, SUM(n_r) AS k02,
    ROUND(100 * SUM(n_p) / SUM(n_r), 6) AS k03,
    ROUND(100 * SUM(n_t) / SUM(n_r), 6) AS k04,
    ROUND(100 * SUM(n_cancelados) / SUM(n_b), 6) AS k05,
    ROUND(100 * SUM(n_desviados) / SUM(n_b), 6) AS k06,
    ROUND(100 * SUM(n_p) / SUM(n_b), 6) AS k07,
    ROUND(SUM(sum_retraso_llegada_min) / SUM(n_r), 6) AS k08,
    ROUND(SUM(sum_retraso_llegada) / SUM(n_r), 6) AS k09,
    ROUND(SUM(sum_retraso_retrasados) / SUM(n_t), 6) AS k10,
    ROUND(100 * SUM(n_s_puntual) / SUM(n_s), 6) AS k12,
    ROUND(SUM(sum_retraso_salida_min) / SUM(n_s), 6) AS k13,
    ROUND(SUM(sum_retraso_llegada_min), 6) AS k22
  FROM bts_grupo3.lk_ruta
),
ref AS (
  SELECT
    k01_volumen_b AS k01, k02_llegadas_r AS k02,
    ROUND(k03_puntualidad_llegada_pct, 6) AS k03,
    ROUND(k04_llegadas_retrasadas_pct, 6) AS k04,
    ROUND(k05_cancelaciones_pct, 6) AS k05,
    ROUND(k06_desvios_pct, 6) AS k06,
    ROUND(k07_cumplimiento_programado_pct, 6) AS k07,
    ROUND(k08_demora_media_no_negativa_min, 6) AS k08,
    ROUND(k09_diferencia_media_con_signo_min, 6) AS k09,
    ROUND(k10_severidad_media_retrasados_min, 6) AS k10,
    ROUND(k12_puntualidad_salida_pct_propuesto, 6) AS k12,
    ROUND(k13_demora_media_salida_min_propuesto, 6) AS k13,
    ROUND(k22_minutos_retraso_llegada_propuesto, 6) AS k22
  FROM bts_grupo3.v_kpi_global
)
SELECT 'global ' || kpi AS control, valor, referencia, ROUND(valor - referencia, 4) AS dif
FROM (
  SELECT 'K01' AS kpi, r.k01 AS valor, f.k01 AS referencia FROM ruta r, ref f UNION ALL
  SELECT 'K02', r.k02, f.k02 FROM ruta r, ref f UNION ALL
  SELECT 'K03', r.k03, f.k03 FROM ruta r, ref f UNION ALL
  SELECT 'K04', r.k04, f.k04 FROM ruta r, ref f UNION ALL
  SELECT 'K05', r.k05, f.k05 FROM ruta r, ref f UNION ALL
  SELECT 'K06', r.k06, f.k06 FROM ruta r, ref f UNION ALL
  SELECT 'K07', r.k07, f.k07 FROM ruta r, ref f UNION ALL
  SELECT 'K08', r.k08, f.k08 FROM ruta r, ref f UNION ALL
  SELECT 'K09', r.k09, f.k09 FROM ruta r, ref f UNION ALL
  SELECT 'K10', r.k10, f.k10 FROM ruta r, ref f UNION ALL
  SELECT 'K12', r.k12, f.k12 FROM ruta r, ref f UNION ALL
  SELECT 'K13', r.k13, f.k13 FROM ruta r, ref f UNION ALL
  SELECT 'K22', r.k22, f.k22 FROM ruta r, ref f
)

UNION ALL
-- K03 por año
SELECT 'anual K03 ' || CAST(r.anio AS STRING),
       ROUND(100 * SUM(r.n_p) / SUM(r.n_r), 6),
       ROUND(ANY_VALUE(a.k03_puntualidad_llegada_pct), 6),
       ROUND(100 * SUM(r.n_p) / SUM(r.n_r) - ANY_VALUE(a.k03_puntualidad_llegada_pct), 4)
FROM bts_grupo3.lk_ruta r
JOIN bts_grupo3.v_kpi_anual a ON a.anio = r.anio
GROUP BY r.anio

UNION ALL
-- N_R por año y aerolínea: cuenta las celdas que no cuadran
SELECT 'anual x aerolínea N_R (celdas distintas)',
       COUNTIF(x.n_r != x.ref), 0, COUNTIF(x.n_r != x.ref)
FROM (
  SELECT r.anio, r.codigo_aerolinea, SUM(r.n_r) AS n_r, ANY_VALUE(a.n_r) AS ref
  FROM bts_grupo3.lk_ruta r
  JOIN bts_grupo3.v_kpi_anual_aerolinea a
    ON a.anio = r.anio AND a.codigo_aerolinea = r.codigo_aerolinea
  GROUP BY 1, 2
) x

UNION ALL
-- Cada rol suma N_B completo y da una fila por airport_id
SELECT 'rol ' || rol || ' N_B', SUM(n_b), 66794655, SUM(n_b) - 66794655
FROM bts_grupo3.lk_aeropuerto_rol GROUP BY rol
UNION ALL
SELECT 'airport_id con más de una coordenada', COUNT(*), 0, COUNT(*)
FROM (
  SELECT airport_id FROM bts_grupo3.lk_aeropuerto_rol
  GROUP BY airport_id HAVING COUNT(DISTINCT aeropuerto_geo) > 1
)
UNION ALL
SELECT 'K11 anio_origen sin código', COUNTIF(aeropuerto_nivel IS NULL), 0, COUNTIF(aeropuerto_nivel IS NULL)
FROM bts_grupo3.lk_mediana WHERE nivel IN ('anio_origen', 'anio_destino')

UNION ALL
-- Los demás agregados cuadran con la ruta
SELECT 'distribución N_R', SUM(n_r), 65347021, SUM(n_r) - 65347021 FROM bts_grupo3.lk_distribucion
UNION ALL
SELECT 'segmentos N_B', SUM(n_b), 66794655, SUM(n_b) - 66794655 FROM bts_grupo3.lk_segmentos
UNION ALL
SELECT 'causas minutos ' || c.causa, SUM(c.minutos), ANY_VALUE(k.minutos), SUM(c.minutos) - ANY_VALUE(k.minutos)
FROM bts_grupo3.lk_causas c
JOIN (SELECT causa, SUM(minutos) AS minutos FROM bts_grupo3.v_kpi_causas_anual GROUP BY causa) k
  USING (causa)
GROUP BY c.causa
UNION ALL
SELECT 'mediana K11 total', k11_mediana_min, 38, k11_mediana_min - 38
FROM bts_grupo3.lk_mediana WHERE nivel = 'total'
UNION ALL
SELECT 'excluidos de B', COUNT(*), 22, COUNT(*) - 22 FROM bts_grupo3.lk_excluidos

ORDER BY control;
