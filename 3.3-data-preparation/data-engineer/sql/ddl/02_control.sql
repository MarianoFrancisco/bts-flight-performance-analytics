-- Control de ejecución y procedencia.

-- Marcador de instancia: el cargador ABORTA si no encuentra uno de los marcadores aceptados en
-- config/pipeline.toml. Lo inserta 90_marcador_docker.sql (contenedor) o `ejecutar.py bd-inicializar
-- --marcar-instancia-docker`. Nunca existe en el PostgreSQL nativo.
CREATE TABLE IF NOT EXISTS control.instancia (
    id          text PRIMARY KEY,
    descripcion text NOT NULL,
    creada_utc  timestamptz NOT NULL DEFAULT now()
);

-- Aserción reutilizable: lanza una excepción (psql termina con código 3 si ON_ERROR_STOP) si la condición no se cumple.
CREATE OR REPLACE FUNCTION control.afirmar(condicion boolean, mensaje text)
RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
    IF condicion IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'FALLO DE VERIFICACIÓN: %', mensaje;
    END IF;
    RAISE NOTICE 'OK: %', mensaje;
    RETURN true;
END $$;

CREATE TABLE IF NOT EXISTS control.archivo_fuente (
    periodo            integer     PRIMARY KEY,            -- AAAAMM: identificador estable del archivo
    anio               smallint    NOT NULL,
    mes                smallint    NOT NULL CHECK (mes BETWEEN 1 AND 12),
    archivo            text        NOT NULL,
    bytes              bigint      NOT NULL,
    sha256             char(64)    NOT NULL UNIQUE,
    lineas_fisicas     bigint,
    cabecera_sha256    char(64),
    fuente             text        NOT NULL,
    registrado_utc     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS control.ejecucion (
    id_ejecucion          text        PRIMARY KEY,         -- AAAAMMDDThhmmssZ-xxxxxx
    comando               text,
    version_codigo        text        NOT NULL,
    sha256_codigo         char(64)    NOT NULL,
    version_reglas        text        NOT NULL,
    version_configuracion text        NOT NULL,
    inicio_utc            timestamptz,
    fin_utc               timestamptz,
    estado                text        NOT NULL,
    detalle               jsonb
);

-- Un registro por cada carga de un periodo (historial; la última es la vigente).
CREATE TABLE IF NOT EXISTS control.carga_periodo (
    id                   bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    periodo              integer     NOT NULL,
    id_ejecucion         text        NOT NULL,             -- corrida que produjo el staging
    sha256_fuente        char(64)    NOT NULL,
    clave_idempotencia   char(64)    NOT NULL,
    filas_esperadas      bigint      NOT NULL,
    filas_cargadas       bigint      NOT NULL,
    hallazgos_esperados  bigint      NOT NULL,
    hallazgos_cargados   bigint      NOT NULL,
    reglas_esperadas     integer     NOT NULL,
    reglas_cargadas      integer     NOT NULL,
    cargado_utc          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_carga_periodo ON control.carga_periodo (periodo, id DESC);

CREATE OR REPLACE VIEW control.v_carga_vigente AS
SELECT DISTINCT ON (periodo) periodo, id_ejecucion, sha256_fuente, filas_esperadas, filas_cargadas,
       hallazgos_esperados, hallazgos_cargados,
       filas_esperadas = filas_cargadas AND hallazgos_esperados = hallazgos_cargados AS cuadra, cargado_utc
FROM control.carga_periodo ORDER BY periodo, id DESC;
