-- Criterios de aceptación de la carga de UN periodo. Cada criterio es una aserción: si falla,
-- control.afirmar lanza una excepción y psql (ON_ERROR_STOP) termina con código distinto de 0.
-- Normalmente lo invoca `python -I ejecutar.py verificar --periodos AAAAMM`, que pasa las variables desde
-- _EXITO.json y calidad_AAAAMM.json:
--   periodo esperadas regulares cancelados desviados contradictorios exactos grupos_clave
\set ON_ERROR_STOP on

SELECT control.afirmar(EXISTS (SELECT 1 FROM control.instancia
                               WHERE id = 'bts-grupo3-docker'),
                       'P0 instancia del proyecto (contenedor Docker)');

-- A1 Conciliación de filas
SELECT control.afirmar(count(*) = :esperadas, 'A1 filas en staging = ' || :esperadas)
FROM staging.vuelos WHERE periodo = :periodo;

-- A2 Linaje: ordinales 1..n sin huecos ni repetidos; huellas de 32 bytes
SELECT control.afirmar(min(registro_ordinal) = 1 AND max(registro_ordinal) = count(*)
                       AND count(DISTINCT registro_ordinal) = count(*), 'A2 ordinales 1..n completos'),
       control.afirmar(count(*) FILTER (WHERE octet_length(huella_fila) <> 32) = 0, 'A2 huellas SHA-256 válidas')
FROM staging.vuelos WHERE periodo = :periodo;

-- A3 Cobertura temporal (registros fuera de su periodo se admiten pero deben estar declarados en calidad)
SELECT control.afirmar(
         count(*) FILTER (WHERE to_char(flight_date, 'YYYYMM')::int <> :periodo)
         = (SELECT (contenido->>'registros_fuera_de_periodo')::bigint FROM calidad.resumen_periodo WHERE periodo = :periodo),
         'A3 registros fuera de periodo = los declarados por calidad')
FROM staging.vuelos WHERE periodo = :periodo;

-- A4 Contextos técnicos = los calculados en Python antes de cargar
SELECT control.afirmar(count(*) FILTER (WHERE cancelled = 0 AND diverted = 0) = :regulares, 'A4 regulares'),
       control.afirmar(count(*) FILTER (WHERE cancelled = 1 AND diverted = 0) = :cancelados, 'A4 cancelados'),
       control.afirmar(count(*) FILTER (WHERE cancelled = 0 AND diverted = 1) = :desviados, 'A4 desviados'),
       control.afirmar(count(*) FILTER (WHERE cancelled = 1 AND diverted = 1) = :contradictorios, 'A4 contradictorios')
FROM staging.vuelos WHERE periodo = :periodo;

-- A5 Duplicados exactos y grupos de clave repetida = los detectados en Python
SELECT control.afirmar(count(*) - count(DISTINCT huella_fila) = :exactos, 'A5 duplicados exactos excedentes')
FROM staging.vuelos WHERE periodo = :periodo;
SELECT control.afirmar(count(*) = :grupos_clave, 'A5 grupos de clave candidata repetida')
FROM (SELECT 1 FROM staging.vuelos
      WHERE periodo = :periodo AND crs_dep_time IS NOT NULL AND flight_date IS NOT NULL
        AND reporting_airline IS NOT NULL AND flight_number_reporting_airline IS NOT NULL
        AND origin_airport_id IS NOT NULL AND dest_airport_id IS NOT NULL
      GROUP BY flight_date, reporting_airline, flight_number_reporting_airline,
               origin_airport_id, dest_airport_id, crs_dep_time
      HAVING count(*) > 1) g;

-- A6 Calidad cargada y coherente con el historial vigente
SELECT control.afirmar(cuadra, 'A6 historial vigente cuadra (filas y hallazgos)')
FROM control.v_carga_vigente WHERE periodo = :periodo;
SELECT control.afirmar(count(*) > 0, 'A6 resultados de reglas cargados')
FROM calidad.resultado_regla WHERE periodo = :periodo;
SELECT control.afirmar(count(*) = 0, 'A6 todos los hallazgos referencian una fila existente de staging')
FROM calidad.hallazgo h
WHERE h.periodo = :periodo
  AND NOT EXISTS (SELECT 1 FROM staging.vuelos s WHERE s.periodo = h.periodo AND s.registro_ordinal = h.registro_ordinal);

-- A7 Procedencia: el SHA de la carga vigente es el del archivo fuente registrado
SELECT control.afirmar(c.sha256_fuente = a.sha256, 'A7 procedencia: SHA de la carga = SHA del archivo fuente')
FROM control.v_carga_vigente c JOIN control.archivo_fuente a USING (periodo) WHERE periodo = :periodo;

\echo 'VERIFICACIÓN SUPERADA'
