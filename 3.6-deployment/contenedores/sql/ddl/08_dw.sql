-- Modelo dimensional (constelación del BI Analyst v1.0) implementado físicamente por Data Engineering.
-- Decisiones físicas propias: claves sustitutas enteras con miembro -1, SCD2 sin solapes garantizado por
-- restricción EXCLUDE, hechos particionados por rango de vuelo_id (= periodo * 10^7 + ordinal), medidas en
-- smallint (minutos/millas enteros verificados), FK reales hacia todas las dimensiones.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS dw.dim_fecha (
    fecha_key             integer PRIMARY KEY,           -- AAAAMMDD; -1 desconocida
    fecha                 date UNIQUE,
    anio                  smallint,
    trimestre             smallint,
    mes                   smallint,
    nombre_mes            varchar(12),
    anio_mes              char(7),
    dia_mes               smallint,
    dia_semana            smallint,                      -- 1 = lunes ... 7 = domingo
    nombre_dia            varchar(12),
    semana_iso            smallint,
    anio_iso              smallint,
    es_fin_de_semana      boolean,
    es_festivo_nominal    boolean,
    es_festivo_observado  boolean,
    es_dia_festivo        boolean,
    nombre_festivo        varchar(120),
    periodo_comparacion   varchar(9),
    CONSTRAINT ck_dim_fecha_desconocida CHECK (fecha_key = -1 OR fecha IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS dw.dim_aerolinea (
    aerolinea_key             integer PRIMARY KEY,       -- -1 desconocida
    dot_id_aerolinea          integer,
    codigo_aerolinea          varchar(3),
    codigo_iata               varchar(3),
    nombre_aerolinea          varchar(200),              -- nombre del tramo (L_CARRIER_HISTORY) o de la transición
    nombre_actual             varchar(120),              -- tipo 1: L_UNIQUE_CARRIERS
    nombre_dot                varchar(160),              -- L_AIRLINE_ID del DOT_ID (procedencia)
    tipo_operador             varchar(13),
    grupo_corporativo_actual  varchar(3),
    tramo_catalogo            text,                      -- ordinal(es) de L_CARRIER_HISTORY
    es_transicion             boolean NOT NULL DEFAULT false,
    fecha_inicio_vigencia     date,
    fecha_fin_vigencia        date,                      -- NULL = vigente
    es_vigente                boolean NOT NULL DEFAULT false,
    primera_fecha_observada   date,
    ultima_fecha_observada    date,
    origen_vigencia           text,
    CONSTRAINT ex_dim_aerolinea_sin_solape EXCLUDE USING gist (
        dot_id_aerolinea WITH =, codigo_aerolinea WITH =,
        daterange(fecha_inicio_vigencia, fecha_fin_vigencia, '[]') WITH &&) WHERE (aerolinea_key <> -1)
);

CREATE TABLE IF NOT EXISTS dw.dim_aeropuerto (
    aeropuerto_key         integer PRIMARY KEY,          -- = airport_seq_id (estable y trazable); -1 desconocido
    airport_seq_id         integer UNIQUE,
    airport_id             integer,
    codigo_aeropuerto      varchar(4),
    nombre_aeropuerto      varchar(160),
    ciudad                 varchar(120),
    city_market_id         integer,
    nombre_mercado         varchar(120),
    estado_codigo          varchar(2),
    estado_nombre          varchar(60),
    estado_fips            varchar(2),
    estado_iso             varchar(5),
    pais_iso               varchar(2),
    wac                    smallint,
    latitud                numeric(10,6),
    longitud               numeric(10,6),
    lat_long               varchar(30),                  -- tipo 1 (versión vigente del airport_id)
    nombre_actual          varchar(160),                 -- tipo 1
    etiqueta_aeropuerto    varchar(200),                 -- tipo 1
    variacion_utc          varchar(6),
    zona_iana              varchar(40),
    fecha_inicio_vigencia  date,
    fecha_fin_vigencia     date,
    es_vigente             boolean NOT NULL DEFAULT false,
    esta_cerrado           boolean NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS ix_dim_aeropuerto_id ON dw.dim_aeropuerto (airport_id);

CREATE TABLE IF NOT EXISTS dw.dim_ruta (
    ruta_key              integer PRIMARY KEY,           -- -1 desconocida
    origen_airport_id     integer,
    destino_airport_id    integer,
    codigo_ruta           varchar(20),
    distancia_referencia  smallint,                      -- moda de Distance
    grupo_distancia_ref   smallint,
    CONSTRAINT uq_dim_ruta UNIQUE (origen_airport_id, destino_airport_id)
);

CREATE TABLE IF NOT EXISTS dw.dim_bloque_horario (
    bloque_horario_key  smallint PRIMARY KEY,            -- hora de inicio 0..23 (bloque 0001-0559 = 0); -1 desconocido
    codigo_bloque       varchar(9) UNIQUE,
    descripcion         varchar(40),
    hora_inicio         smallint,
    franja              varchar(12)
);

CREATE TABLE IF NOT EXISTS dw.dim_estado_vuelo (
    estado_vuelo_key         smallint PRIMARY KEY,
    estado_vuelo             varchar(16) NOT NULL,
    cancelled                smallint,
    diverted                 smallint,
    codigo_cancelacion       char(1),
    descripcion_cancelacion  varchar(60),
    nota                     varchar(200),
    CONSTRAINT uq_dim_estado UNIQUE NULLS NOT DISTINCT (estado_vuelo, codigo_cancelacion)
);

CREATE TABLE IF NOT EXISTS dw.dim_grupo_retraso (
    grupo_retraso_key    smallint PRIMARY KEY,           -- -2..12 BTS; -99 no_evaluable; -1 desconocido
    descripcion          varchar(60) NOT NULL,
    limite_inferior_min  smallint,
    categoria_retraso    varchar(25) NOT NULL,
    severidad_retraso    varchar(16)
);

CREATE TABLE IF NOT EXISTS dw.dim_grupo_distancia (
    grupo_distancia_key  smallint PRIMARY KEY,           -- 1..11; -1 desconocido
    descripcion          varchar(40) NOT NULL,
    rango_distancia      varchar(12)
);

CREATE TABLE IF NOT EXISTS dw.dim_lote_carga (
    lote_key            integer PRIMARY KEY,             -- = periodo AAAAMM (un lote por archivo mensual y versión vigente)
    version_datos       varchar(30) NOT NULL,
    version_reglas      varchar(10) NOT NULL,
    archivo_origen      varchar(160) NOT NULL,
    periodo             char(7) NOT NULL,
    sha256_origen       char(64) NOT NULL,
    filas               bigint NOT NULL,
    id_ejecucion_staging text,
    id_ejecucion_curado  text,
    fecha_carga         timestamptz NOT NULL
);

-- Hechos: una fila por operación reportada (incluye las excluidas de B/R, con banderas y motivos).
CREATE TABLE IF NOT EXISTS dw.fact_vuelos (
    vuelo_id                     bigint   NOT NULL,
    periodo                      integer  NOT NULL,
    fecha_key                    integer  NOT NULL REFERENCES dw.dim_fecha,
    aerolinea_key                integer  NOT NULL REFERENCES dw.dim_aerolinea,
    aeropuerto_origen_key        integer  NOT NULL REFERENCES dw.dim_aeropuerto,
    aeropuerto_destino_key       integer  NOT NULL REFERENCES dw.dim_aeropuerto,
    ruta_key                     integer  NOT NULL REFERENCES dw.dim_ruta,
    bloque_salida_key            smallint NOT NULL REFERENCES dw.dim_bloque_horario,
    bloque_llegada_key           smallint NOT NULL REFERENCES dw.dim_bloque_horario,
    estado_vuelo_key             smallint NOT NULL REFERENCES dw.dim_estado_vuelo,
    grupo_retraso_llegada_key    smallint NOT NULL REFERENCES dw.dim_grupo_retraso,
    grupo_retraso_salida_key     smallint NOT NULL REFERENCES dw.dim_grupo_retraso,
    grupo_distancia_key          smallint NOT NULL REFERENCES dw.dim_grupo_distancia,
    lote_key                     integer  NOT NULL REFERENCES dw.dim_lote_carga,
    numero_vuelo                 varchar(6),
    matricula                    varchar(10),
    hora_salida_programada       smallint,
    hora_llegada_programada      smallint,
    hora_salida_real             smallint,
    hora_llegada_real            smallint,
    hora_despegue                smallint,
    hora_aterrizaje              smallint,
    hora_primera_salida          smallint,
    elegible_b                   boolean  NOT NULL,
    elegible_r                   boolean  NOT NULL,
    elegible_s                   boolean  NOT NULL,
    motivos_exclusion            text[]   NOT NULL,
    clave_duplicada              boolean  NOT NULL,
    sin_dato_llegada             boolean  NOT NULL,
    cancelado                    smallint,
    desviado                     smallint,
    llegada_retrasada_15         smallint,
    salida_retrasada_15          smallint,
    indicador_puntualidad        smallint,
    vuelos                       smallint NOT NULL DEFAULT 1,
    retraso_salida               smallint,
    retraso_salida_min           smallint,
    retraso_llegada              smallint,
    retraso_llegada_min          smallint,
    retraso_total                smallint,
    taxi_out                     smallint,
    taxi_in                      smallint,
    duracion_programada          smallint,
    duracion_real                smallint,
    tiempo_aire                  smallint,
    diferencia_duracion          smallint,
    recuperacion_en_vuelo        smallint,
    distancia                    smallint,
    velocidad_implicita          numeric(6,1),
    demora_aerolinea             smallint,
    demora_clima                 smallint,
    demora_nas                   smallint,
    demora_seguridad             smallint,
    demora_avion_tardio          smallint,
    causas_evaluables            boolean  NOT NULL,
    retraso_total_causas         smallint,
    causa_principal              varchar(12),
    tiempo_retorno_puerta_total  smallint,
    tiempo_retorno_puerta_max    smallint,
    es_retorno_puerta            smallint NOT NULL,
    conteo_aterrizajes_desvio    smallint,
    indicador_retorno_aereo_cancelado boolean,
    desvio_llego_destino         smallint,
    desvio_duracion_real         smallint,
    desvio_retraso_llegada       smallint,
    desvio_distancia             smallint,
    CONSTRAINT pk_fact_vuelos PRIMARY KEY (vuelo_id),
    CONSTRAINT ck_fact_vuelo_periodo CHECK (vuelo_id / 10000000 = periodo)
) PARTITION BY RANGE (vuelo_id);
COMMENT ON TABLE dw.fact_vuelos IS 'Grano: operación reportada (66,79 M). vuelo_id = periodo*10^7 + ordinal CSV = flight_id del enunciado.';

CREATE TABLE IF NOT EXISTS dw.fact_desvio_aterrizaje (
    vuelo_id             bigint   NOT NULL REFERENCES dw.fact_vuelos,
    secuencia            smallint NOT NULL CHECK (secuencia BETWEEN 1 AND 3),
    periodo              integer  NOT NULL,
    aeropuerto_key       integer  NOT NULL REFERENCES dw.dim_aeropuerto,
    hora_aterrizaje      smallint,
    hora_despegue        smallint,
    tiempo_tierra_total  smallint,
    tiempo_tierra_max    smallint,
    matricula            varchar(10),
    PRIMARY KEY (vuelo_id, secuencia)
);
CREATE INDEX IF NOT EXISTS ix_desvio_periodo ON dw.fact_desvio_aterrizaje (periodo);

-- Agregados: cuatro mensuales con numeradores y denominadores aditivos (las tasas se recalculan como cociente de sumas)
-- y agg_mediana, con medianas de K11 precalculadas por nivel, que no son aditivas.
CREATE TABLE IF NOT EXISTS dw.agg_ruta_mensual (
    mes_key                 integer NOT NULL REFERENCES dw.dim_fecha,
    aerolinea_key           integer NOT NULL REFERENCES dw.dim_aerolinea,
    aeropuerto_origen_key   integer NOT NULL REFERENCES dw.dim_aeropuerto,
    aeropuerto_destino_key  integer NOT NULL REFERENCES dw.dim_aeropuerto,
    n_filas bigint NOT NULL, n_b bigint NOT NULL, n_r bigint NOT NULL, n_p bigint NOT NULL, n_t bigint NOT NULL,
    n_s bigint NOT NULL, n_s_puntual bigint NOT NULL, n_cancelados bigint NOT NULL, n_desviados bigint NOT NULL,
    n_excluidos bigint NOT NULL,
    sum_retraso_llegada bigint NOT NULL, sum_retraso_llegada_min bigint NOT NULL, sum_retraso_retrasados bigint NOT NULL,
    n_anticipados bigint NOT NULL, n_severos bigint NOT NULL,
    sum_retraso_salida_min bigint NOT NULL, n_taxi_out bigint NOT NULL, sum_taxi_out bigint NOT NULL,
    n_duracion_eval bigint NOT NULL, sum_diferencia_duracion bigint NOT NULL,
    n_recuperacion_eval bigint NOT NULL, sum_recuperacion bigint NOT NULL,
    n_cancel_a bigint NOT NULL, n_cancel_b bigint NOT NULL, n_cancel_c bigint NOT NULL, n_cancel_d bigint NOT NULL,
    n_cancel_sin_codigo bigint NOT NULL,
    n_causas_eval bigint NOT NULL, sum_retraso_total_causas bigint NOT NULL,
    n_retorno_puerta bigint NOT NULL, sum_distancia bigint NOT NULL,
    version_datos varchar(30) NOT NULL, version_reglas varchar(10) NOT NULL,
    PRIMARY KEY (mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key)
);

CREATE TABLE IF NOT EXISTS dw.agg_distribucion_mensual (
    mes_key integer NOT NULL REFERENCES dw.dim_fecha,
    aerolinea_key integer NOT NULL REFERENCES dw.dim_aerolinea,
    aeropuerto_origen_key integer NOT NULL REFERENCES dw.dim_aeropuerto,
    aeropuerto_destino_key integer NOT NULL REFERENCES dw.dim_aeropuerto,
    grupo_retraso_key smallint NOT NULL REFERENCES dw.dim_grupo_retraso,
    n_r bigint NOT NULL,
    version_datos varchar(30) NOT NULL, version_reglas varchar(10) NOT NULL,
    PRIMARY KEY (mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key, grupo_retraso_key)
);

-- Sin columna "minutos_total" por fila de causa: el denominador de K16 es SUM(minutos) de las cinco causas
-- del mismo filtro (= SUM(retraso_total_causas)), de modo que nunca se replica ni se suma dos veces.
CREATE TABLE IF NOT EXISTS dw.agg_causas_mensual (
    mes_key integer NOT NULL REFERENCES dw.dim_fecha,
    aerolinea_key integer NOT NULL REFERENCES dw.dim_aerolinea,
    aeropuerto_origen_key integer NOT NULL REFERENCES dw.dim_aeropuerto,
    aeropuerto_destino_key integer NOT NULL REFERENCES dw.dim_aeropuerto,
    causa varchar(12) NOT NULL CHECK (causa IN ('aerolinea','clima','nas','seguridad','avion_tardio')),
    minutos bigint NOT NULL,
    n_causas_eval bigint NOT NULL,          -- vuelos evaluables de la celda (igual en las 5 filas: NO sumar entre causas)
    version_datos varchar(30) NOT NULL, version_reglas varchar(10) NOT NULL,
    PRIMARY KEY (mes_key, aerolinea_key, aeropuerto_origen_key, aeropuerto_destino_key, causa)
);

CREATE TABLE IF NOT EXISTS dw.agg_mediana (
    nivel                       varchar(30) NOT NULL,   -- total | anio | anio_aerolinea | anio_origen | anio_destino | mes
    clave_nivel                 varchar(40) NOT NULL,
    periodo                     varchar(9)  NOT NULL,
    mediana_retraso_retrasados  numeric(8,2),
    n_t                         bigint NOT NULL,
    version_datos varchar(30) NOT NULL, version_reglas varchar(10) NOT NULL,
    PRIMARY KEY (nivel, clave_nivel, periodo)
);

-- Extensión DE: los filtros de página del tablero (festivo, fin de semana/día, franja, distancia) no existen en el
-- grano mes x ruta. Este agregado los conserva (sin destino, para mantener un volumen publicable).
CREATE TABLE IF NOT EXISTS dw.agg_segmentos_mensual (
    mes_key integer NOT NULL REFERENCES dw.dim_fecha,
    aerolinea_key integer NOT NULL REFERENCES dw.dim_aerolinea,
    aeropuerto_origen_key integer NOT NULL REFERENCES dw.dim_aeropuerto,
    dia_semana smallint NOT NULL,
    es_dia_festivo boolean NOT NULL,
    franja varchar(12) NOT NULL,
    rango_distancia varchar(12) NOT NULL,
    n_filas bigint NOT NULL, n_b bigint NOT NULL, n_r bigint NOT NULL, n_p bigint NOT NULL, n_t bigint NOT NULL,
    n_cancelados bigint NOT NULL, n_desviados bigint NOT NULL,
    sum_retraso_llegada bigint NOT NULL, sum_retraso_llegada_min bigint NOT NULL, sum_retraso_retrasados bigint NOT NULL,
    n_s bigint NOT NULL, n_s_puntual bigint NOT NULL, sum_retraso_salida_min bigint NOT NULL,
    n_causas_eval bigint NOT NULL, sum_retraso_total_causas bigint NOT NULL,
    version_datos varchar(30) NOT NULL, version_reglas varchar(10) NOT NULL,
    PRIMARY KEY (mes_key, aerolinea_key, aeropuerto_origen_key, dia_semana, es_dia_festivo, franja, rango_distancia)
);

-- Plantilla NO particionada para construir particiones de hechos sin candados sobre el padre (ver 07_curado.sql).
CREATE TABLE IF NOT EXISTS dw.plantilla_fact_vuelos (LIKE dw.fact_vuelos INCLUDING DEFAULTS INCLUDING CONSTRAINTS);
