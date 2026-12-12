-- Esquemas por capa (versión 3). Una sola base `bts_vuelos`; cada capa en su esquema.
--   control : procedencia, ejecuciones, cargas y transformaciones por periodo (idempotencia y auditoría)
--   calidad : reglas Q01-Q15/C01-C12/CG*, resultados por periodo, hallazgos fila a fila, controles globales
--   staging : 109 campos BTS tipificados sin pérdida + linaje, particionado por mes
--   ref     : catálogos BTS originales (Get Lookup Table), calendario federal, zonas horarias, motivos
--   curado  : base limpia común (RD01-RD14 del contrato DA v1.1, B/R/S, derivadas, horas normalizadas)
--   dw      : modelo dimensional (constelación del BI Analyst) y agregados
--   publica : vistas de consumo (descriptivo, predictivo, BI) y KPIs
--   clima   : enriquecimiento meteorológico opcional (NOAA), separado del flujo principal
CREATE SCHEMA IF NOT EXISTS control;
CREATE SCHEMA IF NOT EXISTS calidad;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS ref;
CREATE SCHEMA IF NOT EXISTS curado;
CREATE SCHEMA IF NOT EXISTS dw;
CREATE SCHEMA IF NOT EXISTS publica;
CREATE SCHEMA IF NOT EXISTS clima;

COMMENT ON SCHEMA curado  IS 'Base limpia común: reglas RD01-RD14 (contrato DA v1.1), poblaciones B/R, derivadas comunes.';
COMMENT ON SCHEMA dw      IS 'Modelo dimensional (diseño del BI Analyst v1.0) implementado por Data Engineering.';
COMMENT ON SCHEMA publica IS 'Capa de consumo: vistas para Data Analysts y BI, KPIs K01-K22.';
COMMENT ON SCHEMA ref     IS 'Datos de referencia versionados: catálogos BTS, calendario federal, zonas IANA.';
COMMENT ON SCHEMA clima   IS 'Enriquecimiento meteorológico NOAA (piloto); no altera B/R ni el grano de los hechos.';
