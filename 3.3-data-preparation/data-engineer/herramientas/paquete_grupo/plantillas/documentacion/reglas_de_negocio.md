# Reglas de negocio aplicadas (RD01–RD14)

Las reglas son las del contrato del Data Administrator, versión 1.1, y en los datos aparecen como `version_reglas = RD-1.1`. La idea general es no perder ni corregir a ciegas: cada registro original se conserva y lo que no sirve para un análisis se marca, en lugar de borrarse o rellenarse.

| Regla | Qué resuelve | Cómo quedó en los datos | Casos en 2011–2021 |
|---|---|---|---|
| RD01 Conservación y trazabilidad | Poder volver siempre al archivo y la línea original | `vuelo_id`, `periodo`, `registro_ordinal`; SHA-256 de cada CSV y de cada fila | 132/132 archivos verificados |
| RD02 Faltantes por contexto | Un vacío no significa cero | Vacío → NULL; textos como `NA` o `#N/A` se conservan tal cual | — |
| RD03 Anticipaciones | Las demoras negativas son llegadas o salidas adelantadas | Se conservan con signo; `ArrDelayMinutes` = max(ArrDelay, 0) se verifica, no se recalcula | — |
| RD04 Duplicados e identidad | Distinguir una copia exacta de dos vuelos distintos con la misma clave | Copia exacta: un representante y las demás fuera de B. Clave repetida con contenido distinto: todas las filas fuera de B/R (`identidad_no_conciliada`) | 0 copias exactas; 4 claves repetidas (8 filas) |
| RD05 Extremos | Demoras muy largas pueden ser reales | `demora_extrema` (> 1.440 min) y `velocidad_elevada` (> 700 mph) como advertencias, sin recorte | 1.020 y 319 filas |
| RD06 Duraciones imposibles | Una duración negativa no puede usarse en cálculos | Original intacto; la versión analítica `*_an` es NULL y `medidas_inhabilitadas` lo explica | 8 CRSElapsedTime y 9 DivActualElapsedTime negativas |
| RD07 Cancelados y desviados | Son operaciones reales, pero no tienen llegada normal | Siguen en B y quedan fuera de R; no se inventan llegadas | 1.291.819 cancelados, 155.466 desviados |
| RD08 Estado 1/1 | Cancelled = 1 y Diverted = 1 a la vez | `estado_vuelo = contradictorio`, fuera de B/R | 13 filas |
| RD09 Identidad incompleta | Falta un componente de la clave | Fuera de B/R; no se reconstruye la hora programada | 1 fila (2012-07-12, WN 935) |
| RD10 Códigos especiales | Significado correcto de códigos de BTS | CancellationCode D = seguridad (en 2020 incluye cancelaciones ligadas a medidas COVID-19); DivAirportLandings 9 = retorno al origen y cancelación, no nueve aterrizajes | 238.705 códigos D (237.189 en 2020); 8.761 códigos 9 |
| RD11 Rechazo técnico frente a exclusión | No perder filas por estar fuera de una población | Solo se rechazaría una fila ilegible; las exclusiones son banderas | 0 rechazos técnicos |
| RD12 Horario local y 2400 | Las horas BTS son HHMM locales | Se conservan; 2400 = 00:00 del día siguiente; UTC solo con zona IANA y verificación | 99,998 % de llegadas programadas normalizadas |
| RD13 Selección de columnas | Quitar lo que nunca tiene datos | Se excluyen de consumo la columna física vacía y los 16 campos Div4/Div5 vacíos | 93 campos BTS en la capa curada |
| RD14 Sin imputación general | No inventar operaciones ni etiquetas | `ArrDel15` y demás indicadores se verifican, no se recalculan; causas sin rellenar con cero | — |

## Normalización de horarios

Cada aeropuerto tiene asignada una zona IANA (por ejemplo `America/Chicago` o `America/Phoenix`, que no usa horario de verano). La hora de salida programada se pasa a UTC con esa zona y con las reglas de horario de verano de cada fecha. La llegada se acepta solo si la salida UTC más `CRSElapsedTime` reproduce exactamente el `CRSArrTime` publicado en la zona del destino. Si no hay duración válida, si la hora no existe (salto de primavera) o si es ambigua y no se puede resolver, el valor UTC queda nulo con su estado en `estado_hora_salida` o `estado_hora_llegada`. Así ninguna fecha de llegada se inventa.

## Variables derivadas

Las definiciones exactas de las derivadas comunes (estado_vuelo, categoria_retraso, severidad_retraso, retraso_total, indicador_puntualidad, causas_evaluables, retraso_total_causas, causa_principal, semana_iso, trimestre, es_fin_de_semana, festivos, ruta_dirigida, velocidad_implicita…) están en `diccionarios/variables_derivadas_contrato.csv`, y su ubicación en cada dataset, en los diccionarios correspondientes. El calendario de festivos es el federal de EE. UU.: se conservan la fecha nominal y la observada, Juneteenth cuenta desde 2021 y `es_dia_festivo` usa la observada.
