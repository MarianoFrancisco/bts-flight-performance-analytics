-- Resultados de calidad. Registran; no corrigen ni excluyen.
CREATE TABLE IF NOT EXISTS calidad.regla (
    regla        text PRIMARY KEY,              -- Q01..Q15 (Data Administrator), C01..C12 (Data Engineering)
    area         text NOT NULL,
    descripcion  text NOT NULL,
    severidad    text NOT NULL,
    origen       text NOT NULL CHECK (origen IN ('DA','DE')),
    unidad       text NOT NULL CHECK (unidad IN ('registro','celda'))
);

-- Evaluados / incumplimientos por periodo, regla y columna (reglas_AAAAMM.csv).
CREATE TABLE IF NOT EXISTS calidad.resultado_regla (
    periodo            integer NOT NULL,
    regla              text    NOT NULL REFERENCES calidad.regla,
    columna            text    NOT NULL DEFAULT '',
    evaluados          bigint  NOT NULL,
    incumplimientos    bigint  NOT NULL,
    hallazgos_escritos bigint  NOT NULL,
    version_reglas     text    NOT NULL,
    id_ejecucion       text    NOT NULL,
    PRIMARY KEY (periodo, regla, columna)
);

-- Hallazgos fila a fila (hallazgos_AAAAMM.csv.gz). Referencia al registro: (periodo, registro_ordinal).
CREATE TABLE IF NOT EXISTS calidad.hallazgo (
    periodo          integer NOT NULL,
    registro_ordinal integer NOT NULL,
    regla            text    NOT NULL,
    columna          text    NOT NULL DEFAULT '',
    valor            text
) PARTITION BY LIST (periodo);
CREATE INDEX IF NOT EXISTS ix_hallazgo_registro ON calidad.hallazgo (periodo, registro_ordinal);
CREATE INDEX IF NOT EXISTS ix_hallazgo_regla ON calidad.hallazgo (regla);

-- Resumen completo de calidad por periodo (calidad_AAAAMM.json): contextos, conciliación,
-- identificación (grupos, filas, duplicados exactos, colisiones), ausencias por contexto.
CREATE TABLE IF NOT EXISTS calidad.resumen_periodo (
    periodo       integer PRIMARY KEY,
    id_ejecucion  text    NOT NULL,
    contenido     jsonb   NOT NULL
);

-- Controles globales de la versión 3 (CG01-CG20): resultados por ejecución, con estado y evidencia en JSON.
CREATE TABLE IF NOT EXISTS calidad.control_global (
    id_ejecucion  text        NOT NULL,
    control       text        NOT NULL,
    descripcion   text        NOT NULL,
    clase         text        NOT NULL CHECK (clase IN ('error','advertencia','informativo')),
    estado        text        NOT NULL CHECK (estado IN ('ok','incumple','informativo')),
    resultado     jsonb       NOT NULL,
    registrado_utc timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (id_ejecucion, control)
);
