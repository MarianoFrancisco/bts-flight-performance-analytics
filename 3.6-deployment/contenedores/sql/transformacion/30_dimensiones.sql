-- VERSION_LOGICA: dimensiones-1.0.2
-- PLANTILLA: dimensiones conformadas desde ref.* (catálogos originales) y los valores observados en curado.vuelo.
-- Claves deterministas (se pueden reconstruir sin cambiar): fecha AAAAMMDD, aeropuerto = AirportSeqID,
-- bloque = hora de inicio, grupos = código BTS, lote = periodo; aerolínea y ruta numeradas por orden natural.
-- Carga por UPSERT: no se truncan dimensiones referenciadas por hechos.

-- dim_fecha ---------------------------------------------------------------------------------------------------
INSERT INTO dw.dim_fecha VALUES (-1, NULL, NULL, NULL, NULL, 'desconocido', NULL, NULL, NULL, 'desconocido',
                                 NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL)
ON CONFLICT (fecha_key) DO NOTHING;
INSERT INTO dw.dim_fecha
SELECT to_char(c.fecha, 'YYYYMMDD')::int, c.fecha, c.anio, c.trimestre, c.mes, lm.descripcion, to_char(c.fecha, 'YYYY-MM'),
       c.dia_mes, c.dia_semana_iso, lw.descripcion, c.semana_iso, c.anio_iso, c.es_fin_de_semana,
       c.es_festivo_nominal, c.es_festivo_observado, c.es_festivo_observado, c.nombre_festivo,
       CASE WHEN c.anio <= 2019 THEN '2011-2019' ELSE '2020-2021' END
FROM ref.calendario_dia c
LEFT JOIN ref.lookup lm ON lm.catalogo = 'L_MONTHS' AND lm.codigo = c.mes::text
LEFT JOIN ref.lookup lw ON lw.catalogo = 'L_WEEKDAYS' AND lw.codigo = c.dia_semana_iso::text
WHERE c.fecha BETWEEN '2011-01-01' AND '2021-12-31'
ON CONFLICT (fecha_key) DO UPDATE SET es_festivo_nominal = EXCLUDED.es_festivo_nominal,
  es_festivo_observado = EXCLUDED.es_festivo_observado, es_dia_festivo = EXCLUDED.es_dia_festivo,
  nombre_festivo = EXCLUDED.nombre_festivo, nombre_mes = EXCLUDED.nombre_mes, nombre_dia = EXCLUDED.nombre_dia;

-- dim_aerolinea (SCD2 por tramo de L_CARRIER_HISTORY, resuelta por DOT_ID + código + año) ----------------------
CREATE TEMP TABLE t_obs ON COMMIT DROP AS
SELECT dot_id_reporting_airline AS dot, reporting_airline AS cod, year AS anio,
       min(flight_date) AS fmin, max(flight_date) AS fmax,
       mode() WITHIN GROUP (ORDER BY iata_code_reporting_airline) AS iata
FROM curado.vuelo
WHERE dot_id_reporting_airline IS NOT NULL AND reporting_airline IS NOT NULL AND year IS NOT NULL
GROUP BY 1, 2, 3;
CREATE TEMP TABLE t_isla ON COMMIT DROP AS
SELECT o.*, x.tramos,
       o.anio - row_number() OVER (PARTITION BY o.dot, o.cod, coalesce(x.tramos::text, '') ORDER BY o.anio) AS grp
FROM t_obs o
CROSS JOIN LATERAL (SELECT array_agg(t.ordinal ORDER BY t.anio_inicio, t.ordinal) AS tramos
                    FROM ref.carrier_tramo t
                    WHERE t.codigo = o.cod AND t.anio_inicio <= o.anio AND coalesce(t.anio_fin, 9999) >= o.anio) x;
CREATE TEMP TABLE t_version ON COMMIT DROP AS
SELECT dot, cod, tramos, min(anio) AS a0, max(anio) AS a1, min(fmin) AS fmin, max(fmax) AS fmax,
       mode() WITHIN GROUP (ORDER BY iata) AS iata,
       row_number() OVER (PARTITION BY dot, cod ORDER BY min(anio)) AS nisla,
       count(*) OVER (PARTITION BY dot, cod) AS nislas
FROM t_isla GROUP BY dot, cod, tramos, grp;

-- Estabilidad: si una clave ya existente pasaría a representar otra versión (DOT_ID, código, inicio de vigencia), se
-- aborta y se pide reconstruir (ejecutar.py dimensiones --reconstruir + hechos --todos --forzar).
CREATE TEMP TABLE t_aer_clave ON COMMIT DROP AS
SELECT row_number() OVER (ORDER BY v.cod, v.dot, v.a0)::int AS k, v.dot, v.cod,
       CASE WHEN cardinality(v.tramos) = 1 AND v.nisla = 1 THEN make_date(least(t1.anio_inicio, v.a0), 1, 1) ELSE make_date(v.a0, 1, 1) END AS ini
FROM t_version v LEFT JOIN ref.carrier_tramo t1 ON t1.codigo = v.cod AND cardinality(v.tramos) = 1 AND t1.ordinal = v.tramos[1];
SELECT control.afirmar(NOT EXISTS (SELECT 1 FROM dw.dim_aerolinea d JOIN t_aer_clave c ON c.k = d.aerolinea_key
                                   WHERE (d.dot_id_aerolinea, d.codigo_aerolinea, d.fecha_inicio_vigencia) IS DISTINCT FROM (c.dot, c.cod, c.ini))
                       AND NOT EXISTS (SELECT 1 FROM dw.dim_aerolinea d WHERE d.aerolinea_key > (SELECT coalesce(max(k), 0) FROM t_aer_clave)),
       'dim_aerolinea: claves estables (si falla: dimensiones --reconstruir y hechos --todos --forzar)');
INSERT INTO dw.dim_aerolinea (aerolinea_key, nombre_aerolinea, nombre_actual, origen_vigencia)
VALUES (-1, 'desconocida', 'desconocida', 'miembro_desconocido') ON CONFLICT (aerolinea_key) DO NOTHING;
INSERT INTO dw.dim_aerolinea
SELECT row_number() OVER (ORDER BY v.cod, v.dot, v.a0)::int, v.dot, v.cod, v.iata,
       CASE WHEN cardinality(v.tramos) = 1 THEN t1.nombre
            WHEN cardinality(v.tramos) > 1 THEN
                 (SELECT string_agg(t.nombre || ' (' || t.anio_inicio || '-' || coalesce(t.anio_fin::text, '') || ')', ' / '
                                    ORDER BY t.anio_inicio)
                  FROM ref.carrier_tramo t WHERE t.codigo = v.cod AND t.ordinal = ANY (v.tramos)) || ' [año de transición]'
            ELSE split_part(ld.descripcion, ':', 1) END,
       -- nombre_actual (tipo 1): último tramo del código iniciado dentro del período de estudio; así un código
       -- reasignado después de 2021 (XE -> JSX en 2024) no rotula la serie histórica. Respaldo: L_UNIQUE_CARRIERS.
       coalesce((SELECT t.nombre FROM ref.carrier_tramo t WHERE t.codigo = v.cod AND t.anio_inicio <= 2021
                 ORDER BY t.anio_inicio DESC, t.ordinal LIMIT 1), lu.descripcion, split_part(ld.descripcion, ':', 1)),
       ld.descripcion,
       coalesce(cv.tipo_operador, 'sin_clasificar'), coalesce(cv.grupo_corporativo_actual, v.cod),
       array_to_string(v.tramos, ','), coalesce(cardinality(v.tramos) > 1, false),
       CASE WHEN cardinality(v.tramos) = 1 AND v.nisla = 1 THEN make_date(least(t1.anio_inicio, v.a0), 1, 1)
            ELSE make_date(v.a0, 1, 1) END,
       CASE WHEN cardinality(v.tramos) = 1 AND v.nisla = v.nislas
                 THEN CASE WHEN t1.anio_fin IS NULL THEN NULL ELSE make_date(greatest(t1.anio_fin, v.a1), 12, 31) END
            ELSE make_date(v.a1, 12, 31) END,
       cardinality(v.tramos) = 1 AND v.nisla = v.nislas AND t1.anio_fin IS NULL,
       v.fmin, v.fmax,
       CASE WHEN cardinality(v.tramos) = 1 THEN 'catalogo_anual_L_CARRIER_HISTORY'
            WHEN cardinality(v.tramos) > 1 THEN 'transicion_anual_varios_tramos'
            ELSE 'sin_tramo_en_catalogo_anios_observados' END
FROM t_version v
LEFT JOIN ref.carrier_tramo t1 ON t1.codigo = v.cod AND cardinality(v.tramos) = 1 AND t1.ordinal = v.tramos[1]
LEFT JOIN ref.lookup lu ON lu.catalogo = 'L_UNIQUE_CARRIERS' AND lu.codigo = v.cod
LEFT JOIN ref.lookup ld ON ld.catalogo = 'L_AIRLINE_ID' AND ld.codigo = v.dot::text
LEFT JOIN ref.convencion_aerolinea cv ON cv.codigo = v.cod
ON CONFLICT (aerolinea_key) DO UPDATE SET dot_id_aerolinea = EXCLUDED.dot_id_aerolinea, codigo_aerolinea = EXCLUDED.codigo_aerolinea,
  codigo_iata = EXCLUDED.codigo_iata, nombre_aerolinea = EXCLUDED.nombre_aerolinea, nombre_actual = EXCLUDED.nombre_actual,
  nombre_dot = EXCLUDED.nombre_dot, tipo_operador = EXCLUDED.tipo_operador,
  grupo_corporativo_actual = EXCLUDED.grupo_corporativo_actual, tramo_catalogo = EXCLUDED.tramo_catalogo,
  es_transicion = EXCLUDED.es_transicion, fecha_inicio_vigencia = EXCLUDED.fecha_inicio_vigencia,
  fecha_fin_vigencia = EXCLUDED.fecha_fin_vigencia, es_vigente = EXCLUDED.es_vigente,
  primera_fecha_observada = EXCLUDED.primera_fecha_observada, ultima_fecha_observada = EXCLUDED.ultima_fecha_observada,
  origen_vigencia = EXCLUDED.origen_vigencia;

-- dim_aeropuerto (SCD2 por AirportSeqID; todas las versiones de los aeropuertos observados) ------------------
INSERT INTO dw.dim_aeropuerto (aeropuerto_key, nombre_aeropuerto, nombre_actual, etiqueta_aeropuerto)
VALUES (-1, 'desconocido', 'desconocido', 'desconocido') ON CONFLICT (aeropuerto_key) DO NOTHING;
INSERT INTO dw.dim_aeropuerto
SELECT m.airport_seq_id, m.airport_seq_id, m.airport_id, m.airport, m.display_airport_name,
       m.display_airport_city_name_full, m.city_market_id, m.display_city_market_name_full,
       m.airport_state_code, m.airport_state_name, m.airport_state_fips,
       CASE WHEN m.airport = 'GUM' THEN 'US-GU' WHEN m.airport = 'SPN' THEN 'US-MP' WHEN m.airport = 'PPG' THEN 'US-AS'
            WHEN m.airport_country_code_iso = 'US' AND m.airport_state_code ~ '^[A-Z]{2}$' AND m.airport_state_code <> 'TT'
                 THEN 'US-' || m.airport_state_code END,
       m.airport_country_code_iso, m.airport_wac, round(m.latitude, 6), round(m.longitude, 6),
       round(ult.latitude, 6)::text || ',' || round(ult.longitude, 6)::text,
       ult.display_airport_name,
       ult.airport || ' – ' || ult.display_airport_city_name_full,
       m.utc_local_time_variation, z.zona_iana, m.airport_start_date, m.airport_thru_date,
       m.airport_is_latest = 1, m.airport_is_closed = 1
FROM ref.master_cord m
JOIN ref.aeropuerto_zona z ON z.airport_id = m.airport_id
CROSS JOIN LATERAL (SELECT * FROM ref.master_cord u WHERE u.airport_id = m.airport_id
                    ORDER BY u.airport_is_latest DESC, u.airport_start_date DESC LIMIT 1) ult
ON CONFLICT (aeropuerto_key) DO UPDATE SET airport_id = EXCLUDED.airport_id, codigo_aeropuerto = EXCLUDED.codigo_aeropuerto,
  nombre_aeropuerto = EXCLUDED.nombre_aeropuerto, ciudad = EXCLUDED.ciudad, lat_long = EXCLUDED.lat_long,
  nombre_actual = EXCLUDED.nombre_actual, etiqueta_aeropuerto = EXCLUDED.etiqueta_aeropuerto,
  zona_iana = EXCLUDED.zona_iana, estado_iso = EXCLUDED.estado_iso;

-- dim_ruta (ruta dirigida por AirportID estables) ----------------------------------------------------------
INSERT INTO dw.dim_ruta VALUES (-1, NULL, NULL, 'desconocida', NULL, NULL) ON CONFLICT (ruta_key) DO NOTHING;
-- Claves estables: un par existente conserva su ruta_key; los pares nuevos reciben max(ruta_key) + n.
CREATE TEMP TABLE t_ruta ON COMMIT DROP AS
SELECT r.o, r.d, coalesce(ao.airport, r.o::text) || '-' || coalesce(ad.airport, r.d::text) AS codigo, r.dist, r.grupo
FROM (SELECT origin_airport_id o, dest_airport_id d, mode() WITHIN GROUP (ORDER BY distance) dist,
             mode() WITHIN GROUP (ORDER BY distance_group) grupo
      FROM curado.vuelo WHERE origin_airport_id IS NOT NULL AND dest_airport_id IS NOT NULL GROUP BY 1, 2) r
LEFT JOIN LATERAL (SELECT airport FROM ref.master_cord u WHERE u.airport_id = r.o
                   ORDER BY airport_is_latest DESC, airport_start_date DESC LIMIT 1) ao ON true
LEFT JOIN LATERAL (SELECT airport FROM ref.master_cord u WHERE u.airport_id = r.d
                   ORDER BY airport_is_latest DESC, airport_start_date DESC LIMIT 1) ad ON true;
UPDATE dw.dim_ruta k SET codigo_ruta = t.codigo, distancia_referencia = t.dist, grupo_distancia_ref = t.grupo
FROM t_ruta t WHERE k.origen_airport_id = t.o AND k.destino_airport_id = t.d;
INSERT INTO dw.dim_ruta
SELECT (SELECT coalesce(max(ruta_key), 0) FROM dw.dim_ruta) + row_number() OVER (ORDER BY t.o, t.d), t.o, t.d, t.codigo, t.dist, t.grupo
FROM t_ruta t WHERE NOT EXISTS (SELECT 1 FROM dw.dim_ruta k WHERE k.origen_airport_id = t.o AND k.destino_airport_id = t.d);

-- dim_bloque_horario (L_DEPARRBLK) --------------------------------------------------------------------------
INSERT INTO dw.dim_bloque_horario VALUES (-1, NULL, 'desconocido', NULL, 'desconocida') ON CONFLICT DO NOTHING;
INSERT INTO dw.dim_bloque_horario
SELECT CASE WHEN codigo = '0001-0559' THEN 0 ELSE substr(codigo, 1, 2)::int END, codigo, descripcion,
       CASE WHEN codigo = '0001-0559' THEN 0 ELSE substr(codigo, 1, 2)::int END,
       CASE WHEN codigo = '0001-0559' OR substr(codigo, 1, 2)::int < 6 THEN 'madrugada'
            WHEN substr(codigo, 1, 2)::int < 12 THEN 'mañana' WHEN substr(codigo, 1, 2)::int < 18 THEN 'tarde'
            ELSE 'noche' END
FROM ref.lookup WHERE catalogo = 'L_DEPARRBLK'
ON CONFLICT (bloque_horario_key) DO UPDATE SET codigo_bloque = EXCLUDED.codigo_bloque, descripcion = EXCLUDED.descripcion,
  franja = EXCLUDED.franja;

-- dim_estado_vuelo (dimensión basura: estado del contrato + motivo L_CANCELLATION) --------------------------
INSERT INTO dw.dim_estado_vuelo
SELECT k, e, c, d, cod, dsc, nota FROM (VALUES
  (-1::smallint, 'desconocido', NULL::smallint, NULL::smallint, NULL::char(1), NULL, 'Combinación no prevista'),
  (1, 'regular', 0, 0, NULL, NULL, NULL),
  (2, 'cancelado', 1, 0, 'A', 'Aerolínea', NULL),
  (3, 'cancelado', 1, 0, 'B', 'Clima', NULL),
  (4, 'cancelado', 1, 0, 'C', 'Sistema Nacional del Espacio Aéreo', NULL),
  (5, 'cancelado', 1, 0, 'D', 'Seguridad', 'Desde el 17/04/2020 DOT permitió clasificar como seguridad cancelaciones ligadas a acciones gubernamentales por COVID-19; no equivale a COVID en todos los casos (contrato DA 1.1, doc. 17)'),
  (6, 'cancelado', 1, 0, NULL, 'Sin motivo informado', 'Se conserva sin inventar motivo (Q09)'),
  (7, 'desviado', 0, 1, NULL, NULL, NULL),
  (8, 'contradictorio', 1, 1, NULL, NULL, 'Estado compuesto 1/1: fuera de B/R (RD08)'),
  (9, 'no_determinado', NULL, NULL, NULL, NULL, 'Estado ausente o fuera de 0/1')) v(k, e, c, d, cod, dsc, nota)
ON CONFLICT (estado_vuelo_key) DO UPDATE SET descripcion_cancelacion = EXCLUDED.descripcion_cancelacion, nota = EXCLUDED.nota;

-- dim_grupo_retraso (L_ONTIME_DELAY_GROUPS; categorías del contrato) -----------------------------------------
-- -1 es un código BTS válido (-15 a -1 min): el miembro desconocido de esta dimensión es -98.
INSERT INTO dw.dim_grupo_retraso VALUES
  (-99, 'No evaluable (fuera de R / S)', NULL, 'no_evaluable', NULL),
  (-98, 'Desconocido', NULL, 'no_evaluable', NULL) ON CONFLICT DO NOTHING;
INSERT INTO dw.dim_grupo_retraso
SELECT codigo::smallint, descripcion,
       CASE WHEN codigo::int = -2 THEN NULL ELSE codigo::int * 15 END,
       CASE WHEN codigo::int < 0 THEN 'anticipado' WHEN codigo::int = 0 THEN 'puntual_sin_anticipacion' ELSE 'retrasado' END,
       CASE WHEN codigo::int BETWEEN 1 AND 3 THEN 'leve_15_59' WHEN codigo::int BETWEEN 4 AND 11 THEN 'moderado_60_179'
            WHEN codigo::int = 12 THEN 'severo_180_mas' END
FROM ref.lookup WHERE catalogo = 'L_ONTIME_DELAY_GROUPS'
ON CONFLICT (grupo_retraso_key) DO UPDATE SET descripcion = EXCLUDED.descripcion, limite_inferior_min = EXCLUDED.limite_inferior_min,
  categoria_retraso = EXCLUDED.categoria_retraso, severidad_retraso = EXCLUDED.severidad_retraso;

-- dim_grupo_distancia (L_DISTANCE_GROUP_250) ----------------------------------------------------------------
INSERT INTO dw.dim_grupo_distancia VALUES (-1, 'Desconocido', 'desconocido') ON CONFLICT DO NOTHING;
INSERT INTO dw.dim_grupo_distancia
SELECT codigo::smallint, descripcion,
       CASE WHEN codigo::int <= 2 THEN 'corta' WHEN codigo::int <= 6 THEN 'media' ELSE 'larga' END
FROM ref.lookup WHERE catalogo = 'L_DISTANCE_GROUP_250'
ON CONFLICT (grupo_distancia_key) DO UPDATE SET descripcion = EXCLUDED.descripcion;

-- dim_lote_carga (un lote por archivo mensual en la versión vigente) ------------------------------------------
INSERT INTO dw.dim_lote_carga
SELECT a.periodo, 'BTS-OTP-2011-2021/__VC__', '__VR__', a.archivo,
       substr(a.periodo::text, 1, 4) || '-' || substr(a.periodo::text, 5, 2), a.sha256, c.filas_cargadas,
       c.id_ejecucion, t.id_ejecucion, now()
FROM control.archivo_fuente a
JOIN control.v_carga_vigente c USING (periodo)
LEFT JOIN control.v_transformacion_vigente t ON t.capa = 'curado' AND t.periodo = a.periodo
ON CONFLICT (lote_key) DO UPDATE SET version_datos = EXCLUDED.version_datos, version_reglas = EXCLUDED.version_reglas,
  sha256_origen = EXCLUDED.sha256_origen, filas = EXCLUDED.filas, id_ejecucion_staging = EXCLUDED.id_ejecucion_staging,
  id_ejecucion_curado = EXCLUDED.id_ejecucion_curado, fecha_carga = EXCLUDED.fecha_carga;

-- Controles de dimensiones
SELECT control.afirmar((SELECT count(*) FROM dw.dim_fecha WHERE fecha_key <> -1) = 4018, 'dim_fecha: 4.018 días 2011-2021');
SELECT control.afirmar(NOT EXISTS (SELECT 1 FROM curado.vuelo v WHERE NOT EXISTS (
         SELECT 1 FROM dw.dim_aerolinea a WHERE a.dot_id_aerolinea = v.dot_id_reporting_airline
           AND a.codigo_aerolinea = v.reporting_airline
           AND v.flight_date BETWEEN a.fecha_inicio_vigencia AND coalesce(a.fecha_fin_vigencia, '9999-12-31'))
         AND v.dot_id_reporting_airline IS NOT NULL),
       'dim_aerolinea: toda operación resuelve exactamente una versión vigente (EXCLUDE impide solapes)');
