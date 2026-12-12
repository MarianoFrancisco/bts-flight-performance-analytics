# Selección y exclusión de columnas

## Conservación y selección por capa

RAW conserva los 109 campos con nombre y la columna física adicional. Staging mantiene los 109 campos tipificados y la procedencia. La selección analítica utiliza pertinencia respecto a O1–O4, granularidad, significado, nulabilidad contextual y disponibilidad temporal. No se elimina un campo solo por un porcentaje alto de ausencias.

La versión analítica excluye la columna sin nombre y las **16 columnas de Div4/Div5**, sin valores presentes en los 66.794.677 registros. La exclusión queda definida y no depende de una futura confirmación del vacío. Las columnas se conservan en origen/staging con nombre cuando corresponda; la columna física sin nombre solo pertenece al origen y su control.

Los campos retirados son Div4Airport, Div4AirportID, Div4AirportSeqID, Div4WheelsOn, Div4TotalGTime, Div4LongestGTime, Div4WheelsOff, Div4TailNum y sus ocho equivalentes Div5. La salida base conserva 93 campos BTS con información y metadatos técnicos; cada consumidor puede usar una selección menor. El valor 93 resulta de 109 menos 16, no de una transformación ya ejecutada.

Los campos Div3 se mantienen aunque su porcentaje redondeado de ausencia parezca 100 %: sí contienen valores. La decisión utiliza presentes=0, no el porcentaje presentado. Una nueva versión que incorpore información en campos retirados revisará la exclusión.

## Justificación por grupo

| Grupo | Campos principales | Uso |
| --- | --- | --- |
| Calendario | FlightDate, Year, Quarter, Month, DayofMonth, DayOfWeek | Cobertura, segmentación O1–O4, semana/año ISO. |
| Aerolínea e identidad | Reporting_Airline, DOT_ID_Reporting_Airline, Flight_Number_Reporting_Airline | Comparación y clave candidata; IATA no se impone como identidad histórica única. |
| Origen y destino | AirportID, AirportSeqID, códigos, ciudad/estado y mercado | Ruta dirigida, roles de aeropuerto, dimensiones y vigencias. |
| Programación | CRSDepTime, CRSArrTime, CRSElapsedTime, DepTimeBlk, ArrTimeBlk | Planificación y candidatos predictivos sujetos a disponibilidad. |
| Desempeño real | DepTime, ArrTime, DepDelay/Minutes/Del15, ArrDelay/Minutes/Del15 | Descripción, calidad y etiqueta; llegada y datos posteriores fuera de predictores pre-salida. |
| Estado | Cancelled, CancellationCode, Diverted | B/R, cancelación y desvío; códigos originales y etiquetas documentadas. |
| Duración y distancia | ActualElapsedTime, AirTime, Distance, DistanceGroup, Flights | Estadísticas, unidades, consistencia y granularidad. |
| Causas | CarrierDelay, WeatherDelay, NASDelay, SecurityDelay, LateAircraftDelay | Suma evaluable y atribución; no sustituyen meteorología externa. |
| Retorno y desvíos con información | FirstDepTime, TotalAddGTime, LongestAddGTime, DivAirportLandings, DivReachedDest, Div1–Div3 y medidas Div* | Operaciones excepcionales; el código 9 no representa nueve aterrizajes. |

## Contratos de consumo

La salida descriptiva identifica 50 campos conocidos y añade ArrDelayMinutes para R: el [mapeo de 51 campos](mapeo_descriptivo.csv) queda documentado. DepDelayMinutes y otros campos necesarios para controles se mantienen en validación aunque no formen parte de esa vista.

La [selección predictiva de 48 campos](columnas_predictivo.csv) identifica predictores, etiqueta, validación y procedencia. El [contrato predictivo](../../3.3-data-preparation/contratos/09_contratos_analiticos.md#análisis-predictivo) recoge el horizonte y el supuesto de disponibilidad de `Tail_Number`. Horas y resultados reales, causas y estados finales quedan fuera de los predictores anteriores a la salida.

La unión de necesidades de BI y análisis puede ampliar las vistas particulares sin modificar la conservación en staging. El diseño físico, las claves de catálogos y los atributos dimensionales requieren sus especificaciones. La selección se registra en el [diccionario definitivo](diccionario_datos_definitivo.csv) y el [registro por uso](seleccion_campos_por_uso.csv).

Los catálogos de festivos conservan fechas nominales/observadas con indicador común observado. Su definición queda cerrada; su tabla materializada y su unión se documentarán con versión, cobertura y cardinalidad.
