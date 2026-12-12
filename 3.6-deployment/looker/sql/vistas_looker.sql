-- Vistas de consumo para Looker Studio (BigQuery, SQL estándar).
-- Requiere las tablas de looker/01_carga_bigquery.md en el dataset bts_grupo3.
-- Todas las vistas exponen los mismos nombres de filtro para que los controles
-- de Looker filtren varias fuentes a la vez. No se guardan tasas: los KPIs son
-- campos calculados (02_fuentes_y_campos.md).

-- Ruta mensual: páginas 1, 2, 5, 6 y 7.
CREATE OR REPLACE VIEW bts_grupo3.lk_ruta AS
SELECT
  PARSE_DATE('%Y%m%d', CAST(mes_key AS STRING)) AS fecha_mes,
  *
FROM bts_grupo3.v_bi_ruta_mensual;

-- Aeropuerto en rol de origen o destino: mapa y rankings de aeropuertos.
-- Cada vuelo aparece una vez por rol; se filtra siempre por un único rol.
CREATE OR REPLACE VIEW bts_grupo3.lk_aeropuerto_rol AS
SELECT 'Origen' AS rol,
       origen_airport_id AS airport_id, origen_codigo AS aeropuerto_codigo,
       origen_etiqueta AS aeropuerto_etiqueta, origen_estado AS aeropuerto_estado,
       origen_estado_iso AS aeropuerto_estado_iso, origen_lat_long AS aeropuerto_geo,
       r.*
FROM bts_grupo3.lk_ruta AS r
UNION ALL
SELECT 'Destino' AS rol,
       destino_airport_id, destino_codigo,
       destino_etiqueta, destino_estado,
       destino_estado_iso, destino_lat_long,
       r.*
FROM bts_grupo3.lk_ruta AS r;

-- Etiquetas comunes de fecha, aerolínea y aeropuertos para los demás agregados.
CREATE OR REPLACE VIEW bts_grupo3.lk_contexto AS
SELECT DISTINCT
  mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key,
  fecha_mes, anio, trimestre, mes, anio_mes, periodo_comparacion,
  codigo_aerolinea, aerolinea, aerolinea_historica, tipo_operador, grupo_corporativo_actual,
  origen_airport_id, origen_codigo, origen_etiqueta, origen_estado, origen_estado_iso,
  destino_airport_id, destino_codigo, destino_etiqueta, destino_estado, destino_estado_iso
FROM bts_grupo3.lk_ruta;

-- Histograma de retrasos (solo R): página 4.
CREATE OR REPLACE VIEW bts_grupo3.lk_distribucion AS
SELECT c.* EXCEPT (mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key),
       g.grupo_retraso_key,
       g.descripcion AS grupo_retraso,
       g.limite_inferior_min,
       g.categoria_retraso,
       g.severidad_retraso,
       d.n_r
FROM bts_grupo3.agg_distribucion_mensual AS d
JOIN bts_grupo3.lk_contexto AS c
  USING (mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key)
JOIN bts_grupo3.dim_grupo_retraso AS g USING (grupo_retraso_key);

-- Minutos por causa (K16): página 7.
CREATE OR REPLACE VIEW bts_grupo3.lk_causas AS
SELECT c.* EXCEPT (mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key),
       a.causa,
       CASE a.causa
         WHEN 'avion_tardio' THEN 'Avión tardío'
         WHEN 'aerolinea' THEN 'Aerolínea'
         WHEN 'nas' THEN 'NAS'
         WHEN 'clima' THEN 'Clima (atribuido)'
         WHEN 'seguridad' THEN 'Seguridad'
       END AS causa_etiqueta,
       a.minutos,
       a.n_causas_eval
FROM bts_grupo3.agg_causas_mensual AS a
JOIN bts_grupo3.lk_contexto AS c
  USING (mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key);

-- Segmentos por aeropuerto de origen (franja, día, festivo, distancia): página 4.
-- No tiene destino: los controles de destino no aplican a esta fuente.
CREATE OR REPLACE VIEW bts_grupo3.lk_segmentos AS
SELECT
  PARSE_DATE('%Y%m%d', CAST(s.mes_key AS STRING)) AS fecha_mes,
  f.anio, f.trimestre, f.mes, f.anio_mes, f.periodo_comparacion,
  a.codigo_aerolinea, a.nombre_actual AS aerolinea, a.nombre_aerolinea AS aerolinea_historica,
  a.tipo_operador, a.grupo_corporativo_actual,
  o.airport_id AS origen_airport_id, o.codigo_aeropuerto AS origen_codigo,
  o.etiqueta_aeropuerto AS origen_etiqueta, o.estado_nombre AS origen_estado,
  o.estado_iso AS origen_estado_iso,
  s.dia_semana,
  CASE s.dia_semana
    WHEN 1 THEN '1 Lun' WHEN 2 THEN '2 Mar' WHEN 3 THEN '3 Mié' WHEN 4 THEN '4 Jue'
    WHEN 5 THEN '5 Vie' WHEN 6 THEN '6 Sáb' WHEN 7 THEN '7 Dom'
  END AS dia_semana_etiqueta,
  IF(s.es_dia_festivo, 'Festivo', 'No festivo') AS festivo,
  s.franja, s.rango_distancia,
  s.* EXCEPT (mes_key, aerolinea_key, aeropuerto_origen_key, dia_semana, es_dia_festivo,
              franja, rango_distancia)
FROM bts_grupo3.agg_segmentos_mensual AS s
JOIN bts_grupo3.dim_fecha AS f ON f.fecha_key = s.mes_key
JOIN bts_grupo3.dim_aerolinea AS a USING (aerolinea_key)
JOIN bts_grupo3.dim_aeropuerto AS o ON o.aeropuerto_key = s.aeropuerto_origen_key;

-- K11 precalculado: solo en los niveles de agg_mediana. Los campos llevan
-- nombres propios (sin fecha_mes, anio ni codigo_aerolinea) para que los
-- controles globales no los filtren: K11 se muestra como tabla fija.
CREATE OR REPLACE VIEW bts_grupo3.lk_mediana AS
SELECT
  m.nivel,
  m.clave_nivel,
  m.periodo,
  IF(m.nivel IN ('anio', 'anio_aerolinea', 'anio_origen', 'anio_destino'),
     SAFE_CAST(m.periodo AS INT64), NULL) AS anio_nivel,
  IF(m.nivel = 'mes', m.periodo, NULL) AS anio_mes_nivel,
  IF(m.nivel = 'anio_aerolinea', m.clave_nivel, NULL) AS aerolinea_nivel,
  ap.aeropuerto_codigo AS aeropuerto_nivel,
  m.mediana_retraso_retrasados AS k11_mediana_min,
  m.n_t
FROM bts_grupo3.agg_mediana AS m
LEFT JOIN (
  SELECT DISTINCT origen_airport_id AS airport_id, origen_codigo AS aeropuerto_codigo
  FROM bts_grupo3.lk_contexto
  UNION DISTINCT
  SELECT DISTINCT destino_airport_id, destino_codigo
  FROM bts_grupo3.lk_contexto
) AS ap
  ON m.nivel IN ('anio_origen', 'anio_destino')
 AND SAFE_CAST(m.clave_nivel AS INT64) = ap.airport_id;

-- 22 filas fuera de B (tabla excluidos_b cargada desde looker/datos/excluidos_b.csv).
-- Lleva aerolinea y periodo_comparacion para responder a los controles globales.
CREATE OR REPLACE VIEW bts_grupo3.lk_excluidos AS
SELECT e.fecha,
       DATE_TRUNC(e.fecha, MONTH) AS fecha_mes,
       EXTRACT(YEAR FROM e.fecha) AS anio,
       IF(EXTRACT(YEAR FROM e.fecha) <= 2019, '2011-2019', '2020-2021') AS periodo_comparacion,
       e.codigo_aerolinea, a.aerolinea, e.numero_vuelo, e.origen_codigo, e.destino_codigo,
       e.motivos_exclusion, e.motivo_principal
FROM bts_grupo3.excluidos_b AS e
LEFT JOIN (
  SELECT DISTINCT codigo_aerolinea, aerolinea FROM bts_grupo3.lk_contexto
) AS a USING (codigo_aerolinea);
