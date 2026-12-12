-- Enriquecimiento meteorológico (piloto NOAA Global Hourly / ISD). Componente INDEPENDIENTE:
-- no modifica curado.vuelo, B/R ni el grano de los hechos; se une 1:1 (LATERAL ... LIMIT 1) en una vista.
CREATE TABLE IF NOT EXISTS clima.estacion (
    estacion_id   text PRIMARY KEY,            -- USAF+WBAN (11 caracteres, identificador del archivo Global Hourly)
    usaf          text NOT NULL,
    wban          text NOT NULL,
    nombre        text,
    pais          text,
    estado        text,
    icao          text,
    latitud       numeric(9,5),
    longitud      numeric(9,5),
    elevacion_m   numeric(8,1),
    inicio        date,
    fin           date,
    fuente        text NOT NULL,
    sha256_fuente char(64) NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_estacion_icao ON clima.estacion (icao);

-- Correspondencia aeropuerto (AirportID estable) -> estación, con método y distancia verificable.
CREATE TABLE IF NOT EXISTS clima.aeropuerto_estacion (
    airport_id     integer PRIMARY KEY,
    codigo         text,
    estacion_id    text REFERENCES clima.estacion,
    metodo         text NOT NULL,              -- icao_y_distancia | sin_estacion
    distancia_km   numeric(8,2),
    cubre_periodo  boolean
);

-- Observaciones horarias (METAR FM-15 y SPECI FM-16). Unidades SI; NULL si el valor es faltante (9999) o de mala calidad.
CREATE TABLE IF NOT EXISTS clima.observacion (
    estacion_id    text        NOT NULL REFERENCES clima.estacion,
    ts_utc         timestamptz NOT NULL,
    tipo_reporte   text        NOT NULL,
    temperatura_c  numeric(5,1),
    punto_rocio_c  numeric(5,1),
    viento_dir_grados smallint,
    viento_ms      numeric(5,1),
    visibilidad_m  integer,
    techo_m        integer,
    presion_hpa    numeric(6,1),
    precip_mm      numeric(6,1),
    precip_horas   smallint,
    archivo_fuente text        NOT NULL,
    PRIMARY KEY (estacion_id, ts_utc, tipo_reporte)
);

CREATE TABLE IF NOT EXISTS clima.archivo (
    archivo       text PRIMARY KEY,
    url           text NOT NULL,
    bytes         bigint NOT NULL,
    sha256        char(64) NOT NULL,
    filas         integer NOT NULL,
    descargado_utc timestamptz NOT NULL
);

-- Observación más reciente en el aeropuerto de ORIGEN a la hora programada de salida o antes (máx. 3 h).
-- Es una OBSERVACIÓN (lo que ocurrió), no un pronóstico disponible con antelación: su uso predictivo exige
-- respetar el horizonte de predicción del Data Analyst predictivo.
CREATE OR REPLACE VIEW clima.v_vuelo_clima_origen AS
SELECT v.vuelo_id, v.periodo, v.origin_airport_id, ae.estacion_id, o.ts_utc AS observacion_utc,
       extract(epoch FROM (v.salida_programada_utc - o.ts_utc)) / 60 AS antiguedad_min,
       o.temperatura_c, o.punto_rocio_c, o.viento_dir_grados, o.viento_ms, o.visibilidad_m, o.techo_m, o.presion_hpa,
       o.precip_mm, o.precip_horas
FROM curado.vuelo v
JOIN clima.aeropuerto_estacion ae ON ae.airport_id = v.origin_airport_id AND ae.estacion_id IS NOT NULL
LEFT JOIN LATERAL (SELECT * FROM clima.observacion ob
                   WHERE ob.estacion_id = ae.estacion_id AND ob.ts_utc <= v.salida_programada_utc
                     AND ob.ts_utc > v.salida_programada_utc - interval '3 hours'
                   ORDER BY ob.ts_utc DESC, ob.tipo_reporte LIMIT 1) o ON true
WHERE v.salida_programada_utc IS NOT NULL;
