# Diccionario de datos

## Criterios de descripción

El diccionario documenta los **109 campos con nombre** de la fuente. Las definiciones en español se elaboraron a partir del README, cuya descripción original se conserva en el CSV del diccionario. El tipo observado describe la representación en CSV; el tipo lógico propuesto expresa la semántica y no constituye un DDL para una base de datos específica.

Los identificadores no se tratan como medidas. Los códigos FIPS y las horas conservan su representación textual para preservar ceros iniciales. Las horas son locales y no constituyen instantes UTC. El formato observado de `FlightDate` se contrasta con el formato descrito por el README en el informe de calidad.

Una ausencia corresponde a una cadena vacía o compuesta solo por espacios. Los marcadores textuales como `NA`, `NULL` o `NaN` se cuantifican por separado y no se convierten automáticamente. Los porcentajes siguientes utilizan como denominador los 66,794,677 registros con estructura válida; los registros de estructura inválida, si existen, se informan por separado.

## Catálogo de campos

| Campo | Descripción | Tipo lógico propuesto | Unidad | Ausentes | % ausencia |
| --- | --- | --- | --- | --- | --- |
| `Year` | Año de la operación. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `Quarter` | Trimestre calendario, de 1 a 4. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `Month` | Mes calendario, de 1 a 12. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `DayofMonth` | Día del mes. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `DayOfWeek` | Día de la semana; su correspondencia se contrasta con la fecha. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `FlightDate` | Fecha del vuelo. | Fecha | no corresponde | 0 | 0.0000% |
| `Reporting_Airline` | Código único de la aerolínea informante; permite diferenciar reutilizaciones históricas mediante sufijos. | Texto | no corresponde | 0 | 0.0000% |
| `DOT_ID_Reporting_Airline` | Identificador DOT de la aerolínea que informa bajo un mismo certificado. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `IATA_CODE_Reporting_Airline` | Código IATA de la aerolínea; puede reutilizarse a lo largo del tiempo. | Texto | no corresponde | 0 | 0.0000% |
| `Tail_Number` | Matrícula de la aeronave. | Texto | no corresponde | 311,864 | 0.4669% |
| `Flight_Number_Reporting_Airline` | Número de vuelo informado por la aerolínea; no es único por sí solo. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `OriginAirportID` | Identificador DOT del aeropuerto de origen, adecuado para seguimiento entre años. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `OriginAirportSeqID` | Identificador de la versión temporal de los atributos del aeropuerto de origen. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `OriginCityMarketID` | Identificador del mercado urbano del aeropuerto de origen. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `Origin` | Código del aeropuerto de origen. | Texto | no corresponde | 0 | 0.0000% |
| `OriginCityName` | Nombre de la ciudad del aeropuerto de origen. | Texto | no corresponde | 0 | 0.0000% |
| `OriginState` | Código del estado del aeropuerto de origen. | Texto | no corresponde | 0 | 0.0000% |
| `OriginStateFips` | Código FIPS del estado de origen; se conserva como texto para mantener ceros iniciales. | Texto | no corresponde | 0 | 0.0000% |
| `OriginStateName` | Nombre del estado del aeropuerto de origen. | Texto | no corresponde | 0 | 0.0000% |
| `OriginWac` | Código de área mundial del aeropuerto de origen. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `DestAirportID` | Identificador DOT del aeropuerto de destino, adecuado para seguimiento entre años. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `DestAirportSeqID` | Identificador de la versión temporal de los atributos del aeropuerto de destino. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `DestCityMarketID` | Identificador del mercado urbano del aeropuerto de destino. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `Dest` | Código del aeropuerto de destino. | Texto | no corresponde | 0 | 0.0000% |
| `DestCityName` | Nombre de la ciudad del aeropuerto de destino. | Texto | no corresponde | 0 | 0.0000% |
| `DestState` | Código del estado del aeropuerto de destino. | Texto | no corresponde | 0 | 0.0000% |
| `DestStateFips` | Código FIPS del estado de destino; se conserva como texto para mantener ceros iniciales. | Texto | no corresponde | 0 | 0.0000% |
| `DestStateName` | Nombre del estado del aeropuerto de destino. | Texto | no corresponde | 0 | 0.0000% |
| `DestWac` | Código de área mundial del aeropuerto de destino. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `CRSDepTime` | Hora local programada de salida. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 1 | 0.0000% |
| `DepTime` | Hora local real de salida. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 1,254,672 | 1.8784% |
| `DepDelay` | Diferencia entre salida real y programada; conserva valores negativos para salidas anticipadas. | Decimal | minutos | 1,255,692 | 1.8799% |
| `DepDelayMinutes` | Demora de salida; las salidas anticipadas se representan con cero. | Decimal | minutos | 1,255,692 | 1.8799% |
| `DepDel15` | Indicador de demora de salida de 15 minutos o más. | Indicador 0/1 | no corresponde | 1,255,692 | 1.8799% |
| `DepartureDelayGroups` | Grupo de demora de salida en intervalos de 15 minutos, con grupos extremos. | Entero / identificador | no corresponde | 1,255,692 | 1.8799% |
| `DepTimeBlk` | Bloque horario de la salida programada. | Texto | no corresponde | 1 | 0.0000% |
| `TaxiOut` | Tiempo de rodaje de salida. | Decimal | minutos | 1,283,071 | 1.9209% |
| `WheelsOff` | Hora local de despegue. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 1,283,067 | 1.9209% |
| `WheelsOn` | Hora local de aterrizaje. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 1,315,391 | 1.9693% |
| `TaxiIn` | Tiempo de rodaje de llegada. | Decimal | minutos | 1,315,391 | 1.9693% |
| `CRSArrTime` | Hora local programada de llegada. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 2 | 0.0000% |
| `ArrTime` | Hora local real de llegada. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 1,315,370 | 1.9693% |
| `ArrDelay` | Diferencia entre llegada real y programada; conserva valores negativos para llegadas anticipadas. | Decimal | minutos | 1,447,651 | 2.1673% |
| `ArrDelayMinutes` | Demora de llegada; las llegadas anticipadas se representan con cero. | Decimal | minutos | 1,447,651 | 2.1673% |
| `ArrDel15` | Indicador de demora de llegada de 15 minutos o más. | Indicador 0/1 | no corresponde | 1,447,651 | 2.1673% |
| `ArrivalDelayGroups` | Grupo de demora de llegada en intervalos de 15 minutos, con grupos extremos. | Entero / identificador | no corresponde | 1,447,651 | 2.1673% |
| `ArrTimeBlk` | Bloque horario de la llegada programada. | Texto | no corresponde | 2 | 0.0000% |
| `Cancelled` | Indicador de vuelo cancelado. | Indicador 0/1 | no corresponde | 0 | 0.0000% |
| `CancellationCode` | Código de cancelación: A aerolínea; B clima; C sistema nacional del espacio aéreo; D seguridad, con contexto de reporte COVID-19 documentado para 2020. | Texto | no corresponde | 65,502,845 | 98.0660% |
| `Diverted` | Indicador de vuelo desviado. | Indicador 0/1 | no corresponde | 0 | 0.0000% |
| `CRSElapsedTime` | Duración programada del vuelo. | Decimal | minutos | 185 | 0.0003% |
| `ActualElapsedTime` | Duración real del vuelo; el README señala su ausencia en vuelos desviados. | Decimal | minutos | 1,447,302 | 2.1668% |
| `AirTime` | Tiempo en vuelo. | Decimal | minutos | 1,447,302 | 2.1668% |
| `Flights` | Número de vuelos representados por el registro. | Decimal | no corresponde | 0 | 0.0000% |
| `Distance` | Distancia entre los aeropuertos de origen y destino. | Decimal | millas | 0 | 0.0000% |
| `DistanceGroup` | Grupo de distancia del segmento en intervalos de 250 millas. | Entero / identificador | no corresponde | 0 | 0.0000% |
| `CarrierDelay` | Minutos de demora atribuidos a la aerolínea. | Decimal | minutos | 54,919,022 | 82.2207% |
| `WeatherDelay` | Minutos de demora atribuidos al clima; no constituye una observación meteorológica externa. | Decimal | minutos | 54,919,022 | 82.2207% |
| `NASDelay` | Minutos de demora atribuidos al sistema nacional del espacio aéreo. | Decimal | minutos | 54,919,022 | 82.2207% |
| `SecurityDelay` | Minutos de demora atribuidos a seguridad. | Decimal | minutos | 54,919,022 | 82.2207% |
| `LateAircraftDelay` | Minutos de demora atribuidos a la llegada tardía de la aeronave. | Decimal | minutos | 54,919,022 | 82.2207% |
| `FirstDepTime` | Primera hora de salida de puerta en el aeropuerto de origen. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,392,930 | 99.3985% |
| `TotalAddGTime` | Tiempo total adicional fuera de puerta en retornos a puerta o vuelos cancelados. | Decimal | minutos | 66,392,945 | 99.3986% |
| `LongestAddGTime` | Mayor tiempo adicional fuera de puerta en retornos a puerta o vuelos cancelados. | Decimal | minutos | 66,392,946 | 99.3986% |
| `DivAirportLandings` | Campo de cantidad/código de aterrizajes de desvío; 9 identifica retorno aéreo al origen con cancelación final y no representa nueve aterrizajes. | Entero / identificador | no corresponde | 92 | 0.0001% |
| `DivReachedDest` | Indicador de llegada al destino programado después de un desvío. | Indicador 0/1 | no corresponde | 66,639,198 | 99.7672% |
| `DivActualElapsedTime` | Duración del vuelo desviado que alcanza el destino programado. | Decimal | minutos | 66,662,805 | 99.8026% |
| `DivArrDelay` | Diferencia entre llegada programada y real del vuelo desviado que alcanza el destino. | Decimal | minutos | 66,662,748 | 99.8025% |
| `DivDistance` | Distancia entre el destino programado y el aeropuerto final de desvío; cero si se alcanza el destino programado. | Decimal | millas | 66,639,219 | 99.7673% |
| `Div1Airport` | Código del aeropuerto en la escala de desvío 1. | Texto | no corresponde | 66,630,345 | 99.7540% |
| `Div1AirportID` | Identificador DOT del aeropuerto en la escala de desvío 1. | Entero / identificador | no corresponde | 66,630,346 | 99.7540% |
| `Div1AirportSeqID` | Identificador temporal del aeropuerto en la escala de desvío 1. | Entero / identificador | no corresponde | 66,630,346 | 99.7540% |
| `Div1WheelsOn` | Hora local de aterrizaje en la escala de desvío 1. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,630,347 | 99.7540% |
| `Div1TotalGTime` | Tiempo total en tierra en la escala de desvío 1. | Decimal | minutos | 66,630,345 | 99.7540% |
| `Div1LongestGTime` | Mayor tiempo en tierra en la escala de desvío 1. | Decimal | minutos | 66,630,345 | 99.7540% |
| `Div1WheelsOff` | Hora local de despegue en la escala de desvío 1. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,661,772 | 99.8010% |
| `Div1TailNum` | Matrícula de la aeronave en la escala de desvío 1. | Texto | no corresponde | 66,661,773 | 99.8010% |
| `Div2Airport` | Código del aeropuerto en la escala de desvío 2. | Texto | no corresponde | 66,793,176 | 99.9978% |
| `Div2AirportID` | Identificador DOT del aeropuerto en la escala de desvío 2. | Entero / identificador | no corresponde | 66,793,169 | 99.9977% |
| `Div2AirportSeqID` | Identificador temporal del aeropuerto en la escala de desvío 2. | Entero / identificador | no corresponde | 66,793,169 | 99.9977% |
| `Div2WheelsOn` | Hora local de aterrizaje en la escala de desvío 2. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,793,176 | 99.9978% |
| `Div2TotalGTime` | Tiempo total en tierra en la escala de desvío 2. | Decimal | minutos | 66,793,176 | 99.9978% |
| `Div2LongestGTime` | Mayor tiempo en tierra en la escala de desvío 2. | Decimal | minutos | 66,793,176 | 99.9978% |
| `Div2WheelsOff` | Hora local de despegue en la escala de desvío 2. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,794,159 | 99.9992% |
| `Div2TailNum` | Matrícula de la aeronave en la escala de desvío 2. | Texto | no corresponde | 66,794,159 | 99.9992% |
| `Div3Airport` | Código del aeropuerto en la escala de desvío 3. | Texto | no corresponde | 66,794,663 | 100.0000% |
| `Div3AirportID` | Identificador DOT del aeropuerto en la escala de desvío 3. | Entero / identificador | no corresponde | 66,794,663 | 100.0000% |
| `Div3AirportSeqID` | Identificador temporal del aeropuerto en la escala de desvío 3. | Entero / identificador | no corresponde | 66,794,663 | 100.0000% |
| `Div3WheelsOn` | Hora local de aterrizaje en la escala de desvío 3. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,794,663 | 100.0000% |
| `Div3TotalGTime` | Tiempo total en tierra en la escala de desvío 3. | Decimal | minutos | 66,794,663 | 100.0000% |
| `Div3LongestGTime` | Mayor tiempo en tierra en la escala de desvío 3. | Decimal | minutos | 66,794,663 | 100.0000% |
| `Div3WheelsOff` | Hora local de despegue en la escala de desvío 3. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,794,676 | 100.0000% |
| `Div3TailNum` | Matrícula de la aeronave en la escala de desvío 3. | Texto | no corresponde | 66,794,676 | 100.0000% |
| `Div4Airport` | Código del aeropuerto en la escala de desvío 4. | Texto | no corresponde | 66,794,677 | 100.0000% |
| `Div4AirportID` | Identificador DOT del aeropuerto en la escala de desvío 4. | Entero / identificador | no corresponde | 66,794,677 | 100.0000% |
| `Div4AirportSeqID` | Identificador temporal del aeropuerto en la escala de desvío 4. | Entero / identificador | no corresponde | 66,794,677 | 100.0000% |
| `Div4WheelsOn` | Hora local de aterrizaje en la escala de desvío 4. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,794,677 | 100.0000% |
| `Div4TotalGTime` | Tiempo total en tierra en la escala de desvío 4. | Decimal | minutos | 66,794,677 | 100.0000% |
| `Div4LongestGTime` | Mayor tiempo en tierra en la escala de desvío 4. | Decimal | minutos | 66,794,677 | 100.0000% |
| `Div4WheelsOff` | Hora local de despegue en la escala de desvío 4. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,794,677 | 100.0000% |
| `Div4TailNum` | Matrícula de la aeronave en la escala de desvío 4. | Texto | no corresponde | 66,794,677 | 100.0000% |
| `Div5Airport` | Código del aeropuerto en la escala de desvío 5. | Texto | no corresponde | 66,794,677 | 100.0000% |
| `Div5AirportID` | Identificador DOT del aeropuerto en la escala de desvío 5. | Entero / identificador | no corresponde | 66,794,677 | 100.0000% |
| `Div5AirportSeqID` | Identificador temporal del aeropuerto en la escala de desvío 5. | Entero / identificador | no corresponde | 66,794,677 | 100.0000% |
| `Div5WheelsOn` | Hora local de aterrizaje en la escala de desvío 5. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,794,677 | 100.0000% |
| `Div5TotalGTime` | Tiempo total en tierra en la escala de desvío 5. | Decimal | minutos | 66,794,677 | 100.0000% |
| `Div5LongestGTime` | Mayor tiempo en tierra en la escala de desvío 5. | Decimal | minutos | 66,794,677 | 100.0000% |
| `Div5WheelsOff` | Hora local de despegue en la escala de desvío 5. | Texto HHMM local | hora local HHMM, sin zona ni fecha completa | 66,794,677 | 100.0000% |
| `Div5TailNum` | Matrícula de la aeronave en la escala de desvío 5. | Texto | no corresponde | 66,794,677 | 100.0000% |

## Claves, relaciones y contexto

La clave candidata comprende `FlightDate, Reporting_Airline, Flight_Number_Reporting_Airline, OriginAirportID, DestAirportID, CRSDepTime`. Se comprobó una clave incompleta y cuatro grupos repetidos: no se adopta como clave única. Las ocho filas coincidentes y la incompleta permanecen fuera de B/R hasta conciliar identidad. `Reporting_Airline` y `DOT_ID_Reporting_Airline` permiten rastrear la aerolínea; el código IATA puede reutilizarse históricamente. `OriginAirportID` y `DestAirportID` identifican los aeropuertos; los campos Sequence ID representan versiones temporales de sus atributos. El número de vuelo por sí solo no identifica una operación.

Las relaciones propuestas con las futuras dimensiones corresponden a fecha, aerolínea y aeropuerto en sus papeles de origen y destino. Las PK/FK físicas, las cardinalidades efectivas y las vigencias de las dimensiones no se declaran implementadas en esta entrega. Su definición se contrastará con el esquema que construya el equipo.

Las ausencias se interpretan según cancelaciones, desvíos y aplicación de campos excepcionales. La falta de `ArrDelay` y `ActualElapsedTime` en vuelos desviados se encuentra descrita explícitamente en el README. Los campos de desvíos y retorno a puerta no requieren completitud global. Las causas son evaluables solo en R retrasada con cinco medidas válidas y diferencia máxima de 0,5 minutos respecto a ArrDelayMinutes; no se suman causas parciales ni se imputan ceros.

## Versión tabular ampliada

[diccionario_datos.csv](../calidad/diagnostico_132_meses/diccionario_datos.csv) incorpora categoría, descripción original, tipo observado, tipo lógico, unidad, política de ausencias, disponibilidad temporal, relación con objetivos y cardinalidad. [perfil_por_archivo.csv](../calidad/diagnostico_132_meses/perfil_por_archivo.csv) permite revisar diferencias entre años. La columna adicional sin nombre se perfila en el diagnóstico, pero no se presenta como un campo semántico documentado por BTS.

## Políticas definitivas y diccionarios de consumo

El [diccionario definitivo CSV](diccionario_datos_definitivo.csv) conserva los 109 campos y las cifras del diagnóstico completo, amplía dominios, tratamiento, selección y papel predictivo, y mantiene la descripción original de BTS. El CSV histórico de resultados permanece inalterado; su política genérica no sustituye el contrato versión 1.1.

| Campos | Definición definitiva |
| --- | --- |
| ArrDelay, ArrDelayMinutes, ArrDel15 | Terna completa, finita y coherente para R; sin etiqueta imputada ni conversión de faltante a puntual. |
| DepDelay, ArrDelay, DivArrDelay | Signo negativo permitido; >1.440 minutos es advertencia, sin recorte. |
| CRSElapsedTime, ActualElapsedTime, AirTime, DivActualElapsedTime | Valor analítico solo si finito y >0. Negativo o cero se inhabilita por campo, conservando original y operación. |
| Causas de demora | Cinco valores finitos no negativos, R retrasada y conciliación <=0,5 minutos para la suma común. Cero explícito válido; ausencia no se completa. |
| Cancelled/Diverted | Dominios 0/1; estado compuesto 1/1 conservado fuera de B/R, sin prioridad ni corrección inferida. |
| CancellationCode/DivAirportLandings | D y 9 tienen significados documentados en el documento de códigos; el 9 no se agrega como cantidad. |
| HHMM y CRSDepTime | Horas locales, 2400 contextual; sin reconstrucción de la hora ausente. |
| Div4/Div5 | 16 campos vacíos excluidos de consumo versión 1.1, conservados en RAW/staging. Div3 se mantiene por contener información. |

El [diccionario de variables derivadas](diccionario_variables_derivadas.csv) especifica tipos, fórmulas, nulos y estado de materialización. Las condiciones de B/R/S, KPIs, causas y festivos se fijan en [variables comunes](../../3.3-data-preparation/contratos/08_poblaciones_kpis_variables.md). El [diccionario del modelo BI](../../3.4-modeling/diseno_bi/modelo/diccionario_modelo.csv) documenta las tablas y claves que debe implementar el DDL. La selección predictiva especifica sus [48 campos](columnas_predictivo.csv).

Las etiquetas oficiales de los [códigos especiales](../inventario/17_codigos_y_referencias.md) amplían el README sin cambiar sus bytes ni atribuir a este una descripción que no contiene.
