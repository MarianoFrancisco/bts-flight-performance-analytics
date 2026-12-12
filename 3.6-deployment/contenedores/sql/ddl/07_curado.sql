-- VERSION_LOGICA: curado-funciones-1.0.0
-- Capa curada común: implementación de RD01-RD14 del contrato del Data Administrator v1.1.
-- Una fila por registro de staging (no se elimina ninguna operación reportada: RD01/RD11).
-- Los valores originales se conservan; los valores analíticos inhabilitados van en columnas *_an (RD06).

-- Historial de transformaciones por capa y periodo (auditoría e idempotencia).
CREATE TABLE IF NOT EXISTS control.transformacion_periodo (
    id              bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    capa            text        NOT NULL,          -- curado | fact | desvio
    periodo         integer     NOT NULL,
    id_ejecucion    text        NOT NULL,
    version_codigo  text        NOT NULL,
    version_reglas  text        NOT NULL,
    filas_entrada   bigint      NOT NULL,
    filas_salida    bigint      NOT NULL,
    segundos        numeric(10,2),
    detalle         jsonb,
    registrado_utc  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_transformacion ON control.transformacion_periodo (capa, periodo, id DESC);
-- Huella SHA-256 de todas las dependencias (bts_etl.dependencias); la vigencia se decide comparándola.
ALTER TABLE control.transformacion_periodo ADD COLUMN IF NOT EXISTS huella_dependencias text;
CREATE OR REPLACE VIEW control.v_transformacion_vigente AS
SELECT DISTINCT ON (capa, periodo) * FROM control.transformacion_periodo ORDER BY capa, periodo, id DESC;

-- Identidad global (RD04): se calcula sobre TODO el staging antes del curado.
CREATE TABLE IF NOT EXISTS curado.clave_repetida (
    grupo                            text     PRIMARY KEY,   -- md5 de la clave candidata canónica
    flight_date                      date     NOT NULL,
    reporting_airline                text     NOT NULL,
    flight_number_reporting_airline  text     NOT NULL,
    origin_airport_id                integer  NOT NULL,
    dest_airport_id                  integer  NOT NULL,
    crs_dep_time                     char(4)  NOT NULL,
    n_filas                          integer  NOT NULL,
    n_huellas                        integer  NOT NULL,
    filas                            jsonb    NOT NULL,      -- [{periodo, registro_ordinal, huella}]
    version_reglas                   text     NOT NULL
);
CREATE TABLE IF NOT EXISTS curado.copia_exacta (
    huella_fila        bytea    PRIMARY KEY,
    n_copias           integer  NOT NULL,
    representante      jsonb    NOT NULL,                    -- {periodo, registro_ordinal}: el menor (periodo, ordinal)
    filas              jsonb    NOT NULL,
    version_reglas     text     NOT NULL
);
-- Banderas por fila afectada (muy pocas filas; el curado hace LEFT JOIN).
CREATE TABLE IF NOT EXISTS curado.identidad_fila (
    periodo            integer  NOT NULL,
    registro_ordinal   integer  NOT NULL,
    clave_duplicada    boolean  NOT NULL DEFAULT false,
    copia_exacta       boolean  NOT NULL DEFAULT false,
    representante      boolean  NOT NULL DEFAULT true,
    PRIMARY KEY (periodo, registro_ordinal)
);

-- HHMM local -> minutos desde las 00:00 (2400 = 1440). NULL si no es una hora HHMM válida (Q05).
CREATE OR REPLACE FUNCTION curado.hhmm_minutos(h text) RETURNS integer
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT CASE WHEN h ~ '^[0-9]{4}$'
               AND substr(h, 3, 2)::int < 60
               AND (substr(h, 1, 2)::int < 24 OR h = '2400')
         THEN substr(h, 1, 2)::int * 60 + substr(h, 3, 2)::int END
$$;

-- Normalización temporal de la programación (RD12, P09).
--  * Salida: FlightDate + CRSDepTime en la zona IANA del origen; 2400 = 00:00 del día siguiente.
--    Hora inexistente (salto DST de primavera) -> NULL. Hora ambigua (otoño) -> se resuelve solo si exactamente
--    una de las dos interpretaciones reproduce la llegada programada; si no, NULL.
--  * Llegada: salida UTC + CRSElapsedTime (> 0, RD06). Se acepta solo si, expresada en la zona del destino,
--    reproduce CRSArrTime. Así la fecha de llegada (cruces de medianoche, cambios de zona) se deduce con
--    evidencia y nunca se inventa: sin duración válida o con incoherencia -> NULL con su estado.
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace
                 WHERE n.nspname = 'curado' AND t.typname = 't_horas') THEN
    CREATE TYPE curado.t_horas AS (sal_local timestamp, sal_utc timestamptz, estado_salida text,
                                   lleg_local timestamp, lleg_utc timestamptz, estado_llegada text);
  END IF;
END $$;

CREATE OR REPLACE FUNCTION curado.normalizar_programado(p_fecha date, p_dep text, p_arr text, p_duracion integer,
                                                        p_zo text, p_zd text)
RETURNS curado.t_horas LANGUAGE plpgsql STABLE PARALLEL SAFE AS $$
DECLARE
  r curado.t_horas; md int; ma int; L timestamp; u0 timestamptz; cands timestamptz[]; c timestamptz;
  ok timestamptz[] := '{}'; ll timestamp; n int;
BEGIN
  md := curado.hhmm_minutos(p_dep); ma := curado.hhmm_minutos(p_arr);
  IF p_fecha IS NULL OR md IS NULL THEN
    r.estado_salida := 'sin_hora_valida'; r.estado_llegada := 'sin_salida'; RETURN r;
  END IF;
  L := p_fecha + make_interval(mins => md);
  r.sal_local := L;
  IF p_zo IS NULL THEN
    r.estado_salida := 'sin_zona'; r.estado_llegada := 'sin_salida'; RETURN r;
  END IF;
  u0 := L AT TIME ZONE p_zo;
  IF (u0 AT TIME ZONE p_zo) <> L THEN
    r.estado_salida := 'hora_inexistente_dst'; r.estado_llegada := 'sin_salida'; RETURN r;
  END IF;
  cands := ARRAY[u0];
  IF ((u0 - interval '1 hour') AT TIME ZONE p_zo) = L THEN cands := cands || (u0 - interval '1 hour'); END IF;
  IF ((u0 + interval '1 hour') AT TIME ZONE p_zo) = L THEN cands := cands || (u0 + interval '1 hour'); END IF;
  IF p_duracion IS NULL OR p_duracion <= 0 OR ma IS NULL OR p_zd IS NULL THEN
    IF array_length(cands, 1) = 1 THEN r.sal_utc := u0; r.estado_salida := 'normalizada';
    ELSE r.estado_salida := 'ambigua_dst_no_resuelta'; END IF;
    r.estado_llegada := CASE WHEN p_zd IS NULL THEN 'sin_zona' WHEN ma IS NULL THEN 'sin_hora_valida'
                             ELSE 'sin_duracion_valida' END;
    RETURN r;
  END IF;
  FOREACH c IN ARRAY cands LOOP
    ll := (c + make_interval(mins => p_duracion)) AT TIME ZONE p_zd;
    IF (extract(hour FROM ll) * 60 + extract(minute FROM ll))::int = ma % 1440 THEN ok := ok || c; END IF;
  END LOOP;
  n := coalesce(array_length(ok, 1), 0);
  IF n = 1 THEN
    r.sal_utc := ok[1];
    r.estado_salida := CASE WHEN array_length(cands, 1) > 1 THEN 'ambigua_dst_resuelta' ELSE 'normalizada' END;
    r.lleg_utc := ok[1] + make_interval(mins => p_duracion);
    r.lleg_local := r.lleg_utc AT TIME ZONE p_zd;
    r.estado_llegada := 'resuelta_por_duracion';
  ELSE
    IF array_length(cands, 1) = 1 THEN r.sal_utc := u0; r.estado_salida := 'normalizada';
    ELSE r.estado_salida := 'ambigua_dst_no_resuelta'; END IF;
    r.estado_llegada := CASE WHEN n = 0 THEN 'incoherente_con_duracion' ELSE 'ambigua_no_resuelta' END;
  END IF;
  RETURN r;
END $$;

-- Hora real (UTC) = hora programada UTC + demora (DepDelay/ArrDelay son minutos reales con signo).
-- Se acepta solo si la hora local resultante reproduce el HHMM real informado (DepTime/ArrTime).
CREATE OR REPLACE FUNCTION curado.hora_real_utc(p_prog_utc timestamptz, p_demora integer, p_hhmm_real text, p_zona text)
RETURNS timestamptz LANGUAGE sql STABLE PARALLEL SAFE AS $$
  SELECT CASE WHEN p_prog_utc IS NOT NULL AND p_demora IS NOT NULL AND curado.hhmm_minutos(p_hhmm_real) IS NOT NULL
               AND (extract(hour FROM ((p_prog_utc + make_interval(mins => p_demora)) AT TIME ZONE p_zona)) * 60
                    + extract(minute FROM ((p_prog_utc + make_interval(mins => p_demora)) AT TIME ZONE p_zona)))::int
                   = curado.hhmm_minutos(p_hhmm_real) % 1440
         THEN p_prog_utc + make_interval(mins => p_demora) END
$$;

-- Tabla curada (padre particionado por periodo; cada partición se construye aparte y se adjunta).
CREATE TABLE IF NOT EXISTS curado.vuelo (
    -- Identidad técnica y procedencia (RD01): vuelo_id = periodo * 10^7 + ordinal (reproducible y reversible).
    vuelo_id                         bigint   NOT NULL,
    periodo                          integer  NOT NULL,
    registro_ordinal                 integer  NOT NULL,
    huella_fila                      bytea    NOT NULL,
    -- Campos BTS de la base analítica (93 = 109 - 16 Div4/Div5 vacíos; RD13). Nombres snake_case del original.
    year                             smallint,
    quarter                          smallint,
    month                            smallint,
    day_of_month                     smallint,
    day_of_week                      smallint,
    flight_date                      date,
    reporting_airline                text,
    dot_id_reporting_airline         integer,
    iata_code_reporting_airline      text,
    tail_number                      text,
    flight_number_reporting_airline  text,
    origin_airport_id                integer,
    origin_airport_seq_id            integer,
    origin_city_market_id            integer,
    origin                           text,
    origin_city_name                 text,
    origin_state                     text,
    origin_state_fips                text,
    origin_state_name                text,
    origin_wac                       smallint,
    dest_airport_id                  integer,
    dest_airport_seq_id              integer,
    dest_city_market_id              integer,
    dest                             text,
    dest_city_name                   text,
    dest_state                       text,
    dest_state_fips                  text,
    dest_state_name                  text,
    dest_wac                         smallint,
    crs_dep_time                     char(4),
    dep_time                         char(4),
    dep_delay                        smallint,
    dep_delay_minutes                smallint,
    dep_del15                        smallint,
    departure_delay_groups           smallint,
    dep_time_blk                     text,
    taxi_out                         smallint,
    wheels_off                       char(4),
    wheels_on                        char(4),
    taxi_in                          smallint,
    crs_arr_time                     char(4),
    arr_time                         char(4),
    arr_delay                        smallint,
    arr_delay_minutes                smallint,
    arr_del15                        smallint,
    arrival_delay_groups             smallint,
    arr_time_blk                     text,
    cancelled                        smallint,
    cancellation_code                text,
    diverted                         smallint,
    crs_elapsed_time                 smallint,
    actual_elapsed_time              smallint,
    air_time                         smallint,
    flights                          smallint,
    distance                         smallint,
    distance_group                   smallint,
    carrier_delay                    smallint,
    weather_delay                    smallint,
    nas_delay                        smallint,
    security_delay                   smallint,
    late_aircraft_delay              smallint,
    first_dep_time                   char(4),
    total_add_g_time                 smallint,
    longest_add_g_time               smallint,
    div_airport_landings             smallint,
    div_reached_dest                 smallint,
    div_actual_elapsed_time          smallint,
    div_arr_delay                    smallint,
    div_distance                     smallint,
    div1_airport text, div1_airport_id integer, div1_airport_seq_id integer, div1_wheels_on char(4),
    div1_total_g_time smallint, div1_longest_g_time smallint, div1_wheels_off char(4), div1_tail_num text,
    div2_airport text, div2_airport_id integer, div2_airport_seq_id integer, div2_wheels_on char(4),
    div2_total_g_time smallint, div2_longest_g_time smallint, div2_wheels_off char(4), div2_tail_num text,
    div3_airport text, div3_airport_id integer, div3_airport_seq_id integer, div3_wheels_on char(4),
    div3_total_g_time smallint, div3_longest_g_time smallint, div3_wheels_off char(4), div3_tail_num text,
    -- RD06: valor analítico de duraciones de vuelo (> 0); el original queda en la columna sin sufijo.
    crs_elapsed_time_an              smallint,
    actual_elapsed_time_an           smallint,
    air_time_an                      smallint,
    div_actual_elapsed_time_an       smallint,
    medidas_inhabilitadas            text[]   NOT NULL,      -- p. ej. {crs_elapsed_time:negativa}
    -- Estado, identidad y poblaciones (RD04, RD07-RD09, documento 08)
    estado_vuelo                     text     NOT NULL,
    clave_incompleta                 boolean  NOT NULL,
    clave_duplicada                  boolean  NOT NULL,
    copia_exacta                     boolean  NOT NULL,
    representante_copia              boolean  NOT NULL,
    sin_dato_llegada                 boolean  NOT NULL,
    llegada_incoherente              boolean  NOT NULL,
    elegible_b                       boolean  NOT NULL,
    elegible_r                       boolean  NOT NULL,
    elegible_s                       boolean  NOT NULL,      -- S (BI; aceptada para validación técnica, rev. 1.2); no modifica B/R
    motivos_exclusion                text[]   NOT NULL,
    demora_extrema                   boolean  NOT NULL,      -- RD05/C02: > 1440 min (advertencia, sin recorte)
    -- Derivadas comunes (documento 08 y diccionario_variables_derivadas.csv)
    categoria_retraso                text     NOT NULL,
    severidad_retraso                text,
    retraso_total                    smallint,
    indicador_puntualidad            smallint,
    causas_evaluables                boolean  NOT NULL,
    retraso_total_causas             smallint,
    diferencia_causas_llegada        smallint,
    causa_principal                  text,
    semana_iso                       smallint,
    anio_iso                         smallint,
    trimestre                        smallint,
    es_fin_de_semana                 boolean,
    es_festivo_nominal               boolean,
    es_festivo_observado             boolean,
    es_dia_festivo                   boolean,
    ruta_dirigida                    text,
    velocidad_implicita              numeric(6,1),
    velocidad_elevada                boolean  NOT NULL,
    indicador_retorno_aereo_cancelado boolean,
    conteo_aterrizajes_desvio        smallint,
    hora_salida_programada           smallint,               -- 0-23 (2400 -> 0); dep_hour del predictivo
    hora_llegada_programada          smallint,
    periodo_comparacion              text     NOT NULL,
    es_retorno_puerta                smallint NOT NULL,      -- derivada BI
    diferencia_duracion              smallint,               -- derivada BI (R, ambas duraciones > 0)
    recuperacion_en_vuelo            smallint,               -- derivada BI (R, DepDelay presente)
    -- Normalización temporal (P09); las zonas IANA se obtienen de ref.aeropuerto_zona por AirportID
    salida_programada_local          timestamp,
    salida_programada_utc            timestamptz,
    estado_hora_salida               text     NOT NULL,
    llegada_programada_local         timestamp,
    llegada_programada_utc           timestamptz,
    estado_hora_llegada              text     NOT NULL,
    salida_real_utc                  timestamptz,
    llegada_real_utc                 timestamptz,
    CONSTRAINT pk_curado_vuelo PRIMARY KEY (periodo, registro_ordinal),
    CONSTRAINT ck_curado_vuelo_id CHECK (vuelo_id = periodo::bigint * 10000000 + registro_ordinal)
) PARTITION BY LIST (periodo);

COMMENT ON TABLE curado.vuelo IS 'Base limpia común BTS 2011-2021 (contrato DA v1.1). Una fila por registro de staging; vuelo_id = periodo*10^7 + ordinal.';
COMMENT ON COLUMN curado.vuelo.motivos_exclusion IS 'Todos los motivos aplicables (ref.motivo_exclusion); un registro puede acumular varios.';
COMMENT ON COLUMN curado.vuelo.elegible_s IS 'Población S: B, no cancelado, terna de salida presente y coherente. Definida por el BI y aceptada por el Data Administrator para validación técnica (revisión 1.2); aceptación final pendiente de las pruebas del tablero.';

-- Plantilla NO particionada con las mismas columnas y restricciones: las particiones nuevas se crean con
-- LIKE curado.plantilla_vuelo para no tomar candados sobre el padre durante la construcción paralela
-- (un LIKE del padre retiene AccessShareLock hasta el final y bloquea el DETACH de otro proceso).
-- Si curado.vuelo cambia, se recrea la plantilla (ATTACH PARTITION falla ante cualquier diferencia).
CREATE TABLE IF NOT EXISTS curado.plantilla_vuelo (LIKE curado.vuelo INCLUDING DEFAULTS INCLUDING CONSTRAINTS);
