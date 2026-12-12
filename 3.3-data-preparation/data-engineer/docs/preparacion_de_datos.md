# Preparación de datos: ETL y transformaciones

Este documento describe cómo pasamos de los 132 archivos mensuales de BTS a la base central y a las estructuras de consumo del equipo: selección de campos, limpieza, tipificación, identidad, reglas, variables derivadas, calendario, zonas horarias, catálogos e integración externa. Las reglas de negocio vienen del contrato del Data Administrator (versión 1.1 de B y R), el modelo dimensional sigue el diseño del BI Analyst y las necesidades de cada analista se tomaron como contratos de consumo. Las decisiones físicas son de Data Engineering. Los controles y sus resultados están en `calidad_de_datos.md`.

## 1. Flujo general

[Arquitectura](../../diagramas/arquitectura.mmd)

El flujo combina dos estilos. Hasta el staging es un ETL clásico, porque Python extrae, valida y tipifica cada archivo antes de cargarlo. Desde ahí el trabajo sigue dentro de PostgreSQL, al estilo ELT: los datos ya cargados se transforman con SQL versionado capa por capa. Elegimos esta división porque leer CSV por lotes con memoria acotada es más cómodo en Python, mientras que reglas conjuntistas como la identidad entre archivos, las poblaciones o las agregaciones se expresan mejor y se auditan más fácil en SQL.

| Paso | Herramienta | Qué hace | Resultado |
|---|---|---|---|
| Extracción y validación | Python (`src/bts_etl/pipeline.py`, `extraccion.py`, `calidad.py`) | Lee cada CSV por lotes, valida estructura y tipos sin perder información y evalúa los controles Q01–Q15 y C01–C12 | Staging comprimido por mes con la línea original y una huella SHA-256 de cada fila; 0 rechazos |
| Carga | `psql` + `COPY` (`cargador_pg.py`) | Verifica de nuevo el SHA-256 del staging y lo carga en `staging.vuelos`, un mes por transacción | 66.794.677 filas, conciliadas mes a mes |
| Identidad global | SQL (`10_identidad_global.sql`) | Busca copias exactas y claves repetidas entre los 132 archivos | 0 copias exactas; 4 claves repetidas con contenido distinto (8 filas) |
| Curado | SQL (`20_curado_periodo.sql`) | Aplica RD01–RD14, poblaciones, motivos de exclusión, derivadas, calendario, catálogos y horas UTC | `curado.vuelo` con las 66.794.677 filas |
| Dimensiones | SQL (`30_dimensiones.sql`) | Construye las 9 dimensiones desde los catálogos originales de BTS | SCD2 en aerolínea y aeropuerto, miembro desconocido en las dimensiones de catálogo |
| Hechos | SQL (`40_hechos_periodo.sql`) | Resuelve las claves y carga `fact_vuelos` y `fact_desvio_aterrizaje` por mes | 66.794.677 hechos y 165.854 aterrizajes de desvío |
| Agregados | SQL (`50_agregados.sql`) | Calcula numeradores y denominadores mensuales y las medianas | 5 agregados |
| Controles globales | SQL (`60_calidad_global.sql`) | 20 controles entre capas | Todos los de clase error cumplen |
| Exportación | Python con pyarrow (`exportar.py`) | Publica los datasets y el modelo en Parquet y CSV.gz con manifiestos | Descriptivo, predictivo y modelo dimensional |

El orden exacto de los scripts y los comandos que los ejecutan están en el manual técnico (sección 7).

## 2. Selección de datos

Se conservan los 132 meses completos, incluido 2020, y todas las operaciones reportadas: ninguna fila se elimina. Lo que no sirve para un análisis queda con su bandera y su motivo (sección 6), y cada consumidor aplica el filtro que corresponde a su pregunta.

En cuanto a los campos, el staging conserva los 109 campos de BTS más la columna final sin nombre, para que la carga sea reversible. La capa curada y el consumo excluyen esa columna y los 16 campos de los desvíos 4 y 5, vacíos en los 132 meses (RD13): quedan 93 campos BTS en la base analítica. Sobre esa base, el dataset descriptivo toma los 51 campos que pidió el Data Analyst descriptivo (`mapeo_descriptivo.csv`) y el predictivo las 48 columnas que pidió el Data Analyst predictivo (`columnas_seleccionadas.csv`); la justificación analítica de esas selecciones es de cada analista.

## 3. Staging y tipificación

Cada campo se lee con el tipo que corresponde a su significado (enteros, decimales, fechas, horas HHMM como texto de 4 caracteres) y la conversión se verifica: si un valor no se puede convertir sin perder información queda registrado como hallazgo, no se fuerza. Un vacío se convierte en NULL, pero un texto como `NA` o `#N/A` se conserva tal cual, porque no sabemos si es un código o un faltante (RD02). La conciliación de cada mes exige que filas leídas = filas en staging + filas rechazadas; en los 132 meses no hubo rechazos.

Los minutos y las millas vienen como decimales (`15.00`), pero el control Q13 comprobó que todos son enteros. Antes de pasarlos a `smallint` en la capa curada, una afirmación SQL lo verifica de nuevo y aborta la transacción si encontrara un decimal, así que la conversión nunca pierde información.

## 4. Identidad y duplicados

La clave candidata del vuelo es fecha + aerolínea + número de vuelo + origen + destino + hora programada de salida. Como no es única en los datos, no la usamos como clave primaria. Cada fila recibe un identificador técnico `vuelo_id = periodo × 10⁷ + número de línea del CSV`, que es estable, se reconstruye siempre igual y permite volver al archivo y la línea de origen.

Con la huella SHA-256 de los 110 campos de cada fila se distinguen dos situaciones que no deben tratarse igual (RD04). Una copia exacta es la misma fila repetida: se conservaría una y las demás quedarían fuera de B; en el periodo no hay ninguna. Una clave repetida con contenido distinto son dos vuelos que dicen ser el mismo y no sabemos cuál es el correcto: las 8 filas de las 4 claves en esa situación (F9 170 del 21/05/2017, AS 608 del 05/07/2017, OO 4529 del 16/11/2017 y YX 3624 del 21/06/2018) quedan fuera de B y R con el motivo `identidad_no_conciliada`. Hay además una fila sin hora programada de salida (WN 935 del 12/07/2012), que no completa la clave y queda fuera con `clave_incompleta`.

## 5. Limpieza y reglas de negocio

El criterio general del contrato es conservar y marcar en lugar de borrar o corregir a ciegas. La tabla resume el tratamiento de cada regla; la condición exacta, la clase y la evidencia de cada una están en `calidad_de_datos.md`.

| Regla | Tratamiento | Casos |
|---|---|---|
| RD01 Conservación y trazabilidad | `vuelo_id`, periodo y línea; SHA-256 de archivos y filas | 132/132 archivos |
| RD02 Faltantes por contexto | Vacío = NULL; un retraso nulo en un cancelado es «no aplica», no puntualidad | — |
| RD03 Anticipaciones | Demoras negativas conservadas con signo | — |
| RD04 Duplicados e identidad | Copia exacta frente a clave repetida distinta | 0 / 8 filas |
| RD05 Extremos | Advertencia sin recorte (> 1.440 min, > 700 mph) | 1.020 y 319 filas |
| RD06 Duraciones imposibles | Original intacto; versión analítica `*_an` nula | 8 + 9 duraciones negativas |
| RD07 Cancelados y desviados | En B, fuera de R; sin inventar llegadas | 1.291.819 y 155.466 |
| RD08 Estado 1/1 | Cancelado y desviado a la vez: fuera de B | 13 |
| RD09 Identidad incompleta | Fuera de B; sin reconstruir la hora | 1 |
| RD10 Códigos especiales | CancellationCode D = seguridad; DivAirportLandings 9 = retorno y cancelación | 238.705 D (237.189 en 2020); 8.761 códigos 9 |
| RD11 Rechazo frente a exclusión | Solo se rechaza lo ilegible; las exclusiones son banderas | 0 rechazos |
| RD12 Horario local y 2400 | HHMM local conservado; 2400 = 00:00 del día siguiente | 62.085 horas 2400 |
| RD13 Selección de columnas | Fuera de consumo la columna vacía y los 16 campos Div4/Div5 vacíos | 93 campos BTS en curado |
| RD14 Sin imputación general | `ArrDel15` y demás indicadores se verifican, no se recalculan | — |

No se imputa ningún valor: una hora, demora, causa o etiqueta ausente sigue ausente, y las versiones analíticas de una medida inválida quedan nulas con el original conservado.

## 6. Poblaciones analíticas

| Población | Filas | Definición |
|---|---|---|
| Todas | 66.794.677 | Cada operación reportada |
| B | 66.794.655 | Identidad conciliada, fecha y estados válidos (sale de 8 claves repetidas, 1 clave incompleta y 13 estados 1/1) |
| R | 65.347.021 | B que voló normalmente y con la terna de llegada coherente (sin 1.291.817 cancelados, 155.464 desviados y 353 sin dato de llegada) |
| S | 65.502.198 | B no cancelada con la terna de salida presente y coherente; incluye los desviados que la cumplen |

Las tres poblaciones están materializadas como banderas en cada fila (`elegible_b`, `elegible_r`, `elegible_s`), junto con la lista `motivos_exclusion`. B y R son las del contrato 1.1 del Data Administrator. S se definió para los indicadores de salida del BI y el Data Administrator la incorporó al contrato en la revisión 1.2 para su validación técnica; su implementación coincide con esa definición. Los denominadores de cada indicador, la superposición de motivos y el SQL de referencia están en `poblaciones_e_indicadores.md`.

Estas cifras coinciden con las que obtuvieron por su cuenta el Data Administrator (identidad y controles) y el Data Analyst predictivo (R = 65.347.021 y R con horario programado completo = 65.347.019). Los 2 registros de diferencia entre esas dos cifras están en R pero no tienen completo el horario programado: el F9 618 PHX–DEN del 04/01/2011 no trae `CRSElapsedTime` y el VX 1315 SFO–LAX del 01/07/2012 no trae `CRSArrTime`.

## 7. Variables derivadas

En la capa curada calculamos las variables derivadas comunes: estado del vuelo, retraso total, categoría y severidad del retraso, indicador de puntualidad, causas evaluables y causa principal, semana ISO, trimestre, fin de semana, día festivo, ruta dirigida y velocidad implícita. `retraso_total_causas` solo tiene valor cuando la fila está en R, llegó con 15 minutos o más de retraso, las cinco causas están presentes y no son negativas, y su suma coincide con `ArrDelayMinutes` con una tolerancia de 0,5 minutos; no se completan causas con cero. La definición de cada derivada está en el diccionario del paquete de datos (`variables_derivadas_contrato.csv`) y en `diccionario_de_datos.md`.

Para el modelo predictivo se agregan variables que se conocen al publicar el horario: semana ISO, trimestre, festivo nominal y observado, hora de salida y de llegada programadas y la duración programada analítica. Las variables de congestión y de rotación de aeronaves, el muestreo y la partición temporal le corresponden al Data Analyst predictivo; el dataset trae los insumos para calcularlas antes de filtrar cancelados y desviados.

## 8. Calendario, zonas horarias e integración externa

### Calendario federal

`ref.festivo_evento` tiene una fila por evento y año (112 eventos de 2011 a 2021), con la fecha nominal y la observada según las reglas del Data Administrator: los once festivos federales de OPM, con Juneteenth desde 2021. Las fechas fijas que caen en sábado se observan el viernes anterior y las que caen en domingo, el lunes siguiente; Año Nuevo 2022 se incluye porque se observó el 31/12/2021. `ref.calendario_dia` tiene una fila por fecha (01/12/2010–31/01/2022) con año, trimestre, mes, día, semana y año ISO, fin de semana y las dos banderas de festivo, que son nulas fuera de 2011–2021. Si dos eventos coincidieran en una fecha, sus nombres se agregan en la misma fila, de modo que la unión por fecha es 1:1 y no multiplica vuelos. `es_dia_festivo` usa la fecha observada, como fija el contrato. Las pruebas cubren, entre otros, MLK 17/01/2011, Juneteenth 2021 (nominal el sábado 19/06 y observado el 18/06), Año Nuevo 2022 observado el 31/12/2021 y la semana ISO 53 de 2020.

### Zonas horarias

BTS publica las horas como HHMM en hora local de cada aeropuerto y solo la fecha de salida. Origen y destino pueden estar en zonas distintas (incluidos Hawái, Alaska, Puerto Rico, Guam y Samoa), con o sin horario de verano, y la llegada puede caer en otra fecha, así que un desplazamiento fijo no representa el histórico.

1. A cada aeropuerto se le asigna una zona IANA (`ref.aeropuerto_zona`, 452 aeropuertos) a partir del desfase estándar que publica BTS en Master Coordinate y del estado, con excepciones explícitas (Arizona sin horario de verano, Indiana y Kentucky orientales, Idaho de montaña, Aleutianas y territorios). La carga aborta si el desfase estándar de la zona no coincide con el de Master Coordinate (control CG19), y un aeropuerto con desfases distintos dentro del periodo no recibe zona.
2. La salida programada se convierte a UTC con las reglas de horario de verano de cada fecha (`AT TIME ZONE`). `2400` es las 00:00 del día siguiente. Una hora inexistente por el salto de primavera queda nula; una hora ambigua de otoño se resuelve solo si una de las dos interpretaciones reproduce la llegada programada.
3. La llegada programada se acepta solo si la salida UTC más la duración programada, expresada en la zona del destino, reproduce exactamente la hora de llegada publicada. Así la fecha de llegada (cruce de medianoche o de zona) se deduce con evidencia y nunca se inventa.
4. Las horas reales UTC se calculan con la demora y se aceptan solo si reproducen la hora real publicada.

Quedaron normalizadas 66.793.087 llegadas programadas (99,998 %). En las 1.590 restantes (1.395 con una duración que no reproduce la llegada, 192 sin duración válida y 3 con una hora inexistente o ausente) la hora UTC queda nula con su motivo. Se conservan siempre los HHMM originales y las horas locales derivadas, que son las que usan el EDA y el modelo. Una zona mal asignada o un horario de verano mal aplicado producirían diferencias de una hora o más, por eso la reproducción exacta del HHMM publicado sirve como validación. Las horas de rueda y de desvíos se conservan en HHMM local sin normalizar.

### Catálogos BTS

Las dimensiones se construyen con los 20 catálogos originales de BTS, verificados con su SHA-256. Los nombres de aerolíneas y aeropuertos cambian en el tiempo, por eso usamos versiones con vigencia (SCD2):

- **Aerolínea.** La clave natural es DOT_ID + código, porque el código se reutiliza (OH fue Comair y luego PSA). Cada tramo de L_CARRIER_HISTORY es una versión con la vigencia anual que publica el catálogo; en los años en que dos tramos del mismo código se superponen (EV en 2019, 9E en 2013) los vuelos van a una versión de transición que muestra ambos nombres, porque el catálogo no publica la fecha exacta del cambio. Por ejemplo, EV fue Atlantic Southeast Airlines en 2011 y ExpressJet en 2015.
- **Aeropuerto.** Una versión por AirportSeqID con sus fechas de Master Coordinate; el vuelo usa la versión exacta que informa BTS. Los mapas agrupan por `airport_id` y nunca se une por el código IATA, que es reutilizable.
- **Códigos especiales (RD10).** `CancellationCode = D` significa seguridad y, desde la orientación del DOT del 17/04/2020, incluye cancelaciones por medidas gubernamentales contra el COVID-19; no equivale a «COVID» en todos los casos. `DivAirportLandings = 9` significa retorno aéreo al origen con cancelación final, no nueve aterrizajes: se marca `indicador_retorno_aereo_cancelado` y el conteo de aterrizajes queda nulo.

Los catálogos mezclan UTF-8 y Windows-1252 (L_AIRPORT); el lector detecta y registra la codificación sin perder caracteres.

### Datos climatológicos (piloto)

La integración de observaciones meteorológicas utiliza un componente (`src/bts_etl/clima.py`, esquema `clima`) que no altera las poblaciones ni los hechos:

| Aspecto | Estado |
|---|---|
| Fuente evaluada | NOAA Global Hourly (ISD), observaciones horarias de la estación del aeropuerto; se descartaron GHCN-Daily (diaria) y LCD (pedidos manuales); los pronósticos históricos no están disponibles de forma gratuita y sencilla |
| Correspondencia aeropuerto–estación | Ejecutada para todos los aeropuertos: 398 de 453 tienen una estación propia a 15 km o menos, que cubriría el 98,2 % de las salidas |
| Integración con vuelos | Piloto: los 10 aeropuertos con más salidas en enero de 2011 (177.924 vuelos), todos con una observación en las 3 horas previas a la salida programada, con antigüedad media de 29,1 minutos |
| Cobertura completa 2011–2021 | No implementada: serían unos 30 GB de descarga y unos 100 millones de observaciones, sin necesidad declarada por los consumidores. El mismo comando admite ampliar años y aeropuertos |

La vista `clima.v_vuelo_clima_origen` toma, para cada vuelo, la observación más reciente en el origen a la hora programada de salida o antes (máximo 3 horas), con una fila por vuelo. Una observación no es un pronóstico: para usarla como predictor habría que respetar el horizonte de la predicción. `WeatherDelay` son minutos atribuidos al clima por la aerolínea y no sustituye una observación meteorológica.

## 9. Integración, modelo dimensional y publicación

La integración usa claves estables: los vuelos se unen con el calendario por fecha, con las zonas y con Master Coordinate por AirportSeqID, y con las aerolíneas por DOT_ID, código y fecha; cada unión se valida con la cardinalidad (ninguna multiplica ni pierde filas: CG01 y TC13). Con la capa curada se cargan las dimensiones, las dos tablas de hechos y los agregados (detalle en `modelo_dimensional.md`). Los agregados guardan numeradores y denominadores, de modo que las tasas se calculan como cociente de sumas en cualquier corte, y el control CG16 comprueba que los KPIs calculados desde el detalle y desde los agregados son iguales.

Las salidas para el equipo se exportan desde las mismas tablas y vistas, con el mismo `vuelo_id`, y cada una lleva un manifiesto con filas, SHA-256 y la huella de las dependencias de las que salió. El detalle de cada dataset y de los paquetes publicados está en `datasets.md`.
