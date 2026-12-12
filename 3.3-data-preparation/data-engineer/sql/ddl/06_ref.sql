-- Capa de referencia (versión 3). Datos pequeños, versionados y con procedencia.

-- Catálogos BTS "Get Lookup Table" + Master Coordinate tal como los descargó el BI Analyst
-- (2-bi-analyst/catalogos/raw, manifiesto con SHA-256). Se cargan SIN filtrar.
CREATE TABLE IF NOT EXISTS ref.catalogo_archivo (
    catalogo            text        PRIMARY KEY,
    archivo             text        NOT NULL,
    url                 text,
    filas_datos         integer     NOT NULL,
    bytes               bigint      NOT NULL,
    sha256              char(64)    NOT NULL,
    sha256_verificado   boolean     NOT NULL,           -- recalculado por DE antes de cargar
    fecha_descarga_utc  timestamptz,
    version_catalogos   text        NOT NULL,           -- SHA-256 del manifiesto (versión del conjunto)
    cargado_utc         timestamptz NOT NULL DEFAULT now()
);

-- Tablas Code/Description: una fila por línea del archivo (L_CARRIER_HISTORY repite códigos por tramo).
CREATE TABLE IF NOT EXISTS ref.lookup (
    catalogo     text    NOT NULL REFERENCES ref.catalogo_archivo,
    ordinal      integer NOT NULL,                       -- línea de datos (1 = primera tras la cabecera)
    codigo       text    NOT NULL,
    descripcion  text,
    PRIMARY KEY (catalogo, ordinal)
);
CREATE INDEX IF NOT EXISTS ix_lookup_codigo ON ref.lookup (catalogo, codigo);

-- T_MASTER_CORD: una fila por AIRPORT_SEQ_ID (versión del aeropuerto) con vigencias.
CREATE TABLE IF NOT EXISTS ref.master_cord (
    airport_seq_id                 integer PRIMARY KEY,
    airport_id                     integer NOT NULL,
    airport                        text,
    display_airport_name           text,
    display_airport_city_name_full text,
    airport_wac                    smallint,
    airport_country_name           text,
    airport_country_code_iso       text,
    airport_state_name             text,
    airport_state_code             text,
    airport_state_fips             text,
    city_market_id                 integer,
    display_city_market_name_full  text,
    city_market_wac                smallint,
    latitude                       numeric(12,8),
    longitude                      numeric(12,8),
    utc_local_time_variation       text,
    airport_start_date             date,
    airport_thru_date              date,
    airport_is_closed              smallint,
    airport_is_latest              smallint
);
CREATE INDEX IF NOT EXISTS ix_master_cord_airport ON ref.master_cord (airport_id, airport_start_date);

-- Tramos de L_CARRIER_HISTORY interpretados ("Nombre (AAAA - AAAA)"; fin vacío = vigente).
CREATE TABLE IF NOT EXISTS ref.carrier_tramo (
    codigo        text     NOT NULL,
    ordinal       integer  NOT NULL,          -- línea del catálogo (procedencia)
    nombre        text     NOT NULL,
    anio_inicio   smallint NOT NULL,
    anio_fin      smallint,                   -- NULL = sin fin publicado
    PRIMARY KEY (codigo, ordinal)
);

-- Convenciones del BI Analyst para la dimensión aerolínea (docs/03 §3): tipo de operador y grupo corporativo.
CREATE TABLE IF NOT EXISTS ref.convencion_aerolinea (
    codigo                    text PRIMARY KEY,
    tipo_operador             text NOT NULL CHECK (tipo_operador IN ('red_principal','bajo_costo','regional')),
    grupo_corporativo_actual  text NOT NULL,
    fuente                    text NOT NULL
);

-- Calendario federal (contrato DA v1.1, reglas_calendario_festivos.csv): fechas nominal y observada por evento.
CREATE TABLE IF NOT EXISTS ref.festivo_evento (
    evento             text     NOT NULL,
    anio_nominal       smallint NOT NULL,
    fecha_nominal      date     NOT NULL,
    fecha_observada    date     NOT NULL,
    regla_nominal      text     NOT NULL,
    regla_observancia  text     NOT NULL,
    fuente             text     NOT NULL,
    version            text     NOT NULL,
    PRIMARY KEY (evento, anio_nominal)
);

-- Calendario diario conformado (una fila por fecha, con cobertura validada). Base de dw.dim_fecha y del curado.
CREATE TABLE IF NOT EXISTS ref.calendario_dia (
    fecha                 date     PRIMARY KEY,
    anio                  smallint NOT NULL,
    trimestre             smallint NOT NULL,
    mes                   smallint NOT NULL,
    dia_mes               smallint NOT NULL,
    dia_semana_iso        smallint NOT NULL,      -- 1 = lunes ... 7 = domingo (igual a DayOfWeek de BTS)
    semana_iso            smallint NOT NULL,
    anio_iso              smallint NOT NULL,
    es_fin_de_semana      boolean  NOT NULL,
    es_festivo_nominal    boolean,                -- NULL fuera de la cobertura validada
    es_festivo_observado  boolean,
    nombre_festivo        text,                   -- eventos observados ese día, agregados (unión 1:1)
    nombre_festivo_nominal text,
    cobertura_validada    boolean  NOT NULL,
    version_calendario    text     NOT NULL
);

-- Zona IANA por aeropuerto estable (AirportID) para normalizar horas locales a UTC (P09).
CREATE TABLE IF NOT EXISTS ref.aeropuerto_zona (
    airport_id              integer PRIMARY KEY,
    codigo_aeropuerto       text,
    estado_codigo           text,
    offset_estandar_catalogo text,              -- UTC_LOCAL_TIME_VARIATION de Master Coordinate (±HHMM, hora estándar)
    zona_iana               text,               -- NULL si no se pudo asignar con evidencia
    regla_asignacion        text NOT NULL,
    offset_estandar_zona    text,               -- offset estándar de la zona IANA en enero de 2011 (verificación)
    coincide_offset         boolean,
    version_zonas           text NOT NULL
);

-- Motivos de exclusión de poblaciones (contrato DA v1.1 documento 08 + motivos técnicos de DE).
CREATE TABLE IF NOT EXISTS ref.motivo_exclusion (
    codigo        text PRIMARY KEY,
    poblacion     text NOT NULL CHECK (poblacion IN ('B','R')),
    regla         text NOT NULL,
    clase         text NOT NULL CHECK (clase IN ('error','advertencia','informativo')),
    descripcion   text NOT NULL
);
INSERT INTO ref.motivo_exclusion VALUES
 ('fuera_de_periodo',              'B', 'RD01/Q03', 'error',       'FlightDate fuera del año-mes del archivo de origen'),
 ('fecha_invalida',                'B', 'Q02',      'error',       'FlightDate ausente'),
 ('calendario_inconsistente',      'B', 'Q02',      'error',       'Year/Quarter/Month/DayofMonth/DayOfWeek no concuerdan con FlightDate'),
 ('clave_incompleta',              'B', 'RD09/Q10', 'error',       'Falta algún componente de la clave candidata'),
 ('clave_dominio_invalido',        'B', 'RD09',     'error',       'Componente de la clave fuera de dominio (HHMM inválida, identificador <= 0, número no entero)'),
 ('identidad_no_conciliada',       'B', 'RD04/C07', 'advertencia', 'Clave candidata repetida con contenido distinto (fuera de B/R hasta conciliar)'),
 ('copia_exacta_no_representante', 'B', 'RD04/C06', 'advertencia', 'Copia exacta verificada que no es el representante determinista'),
 ('estado_no_determinado',         'B', 'Q15/Q04',  'error',       'Cancelled o Diverted ausente o fuera de 0/1'),
 ('estado_compuesto',              'B', 'RD08/C01', 'advertencia', 'Cancelled=1 y Diverted=1 (categoría contradictorio)'),
 ('cancelado',                     'R', 'RD07',     'informativo', 'Operación cancelada: se conserva en B, fuera de R'),
 ('desviado',                      'R', 'RD07',     'informativo', 'Operación desviada: se conserva en B, fuera de R'),
 ('sin_dato_llegada',              'R', 'Q12',      'advertencia', 'Regular con alguna medida de la terna de llegada ausente'),
 ('llegada_incoherente',           'R', 'Q07',      'error',       'Terna ArrDelay/ArrDelayMinutes/ArrDel15 presente pero incoherente')
ON CONFLICT (codigo) DO UPDATE SET poblacion = EXCLUDED.poblacion, regla = EXCLUDED.regla, clase = EXCLUDED.clase,
  descripcion = EXCLUDED.descripcion;
