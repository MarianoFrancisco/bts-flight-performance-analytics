# Diccionario de datos

Este diccionario describe los datos tal como quedaron en la base: el mapeo de los 109 campos de BTS a cada capa y a cada dataset, y las tablas de cada esquema con sus columnas, tipos, nulabilidad y comentarios. Se generó con `herramientas/generar_diccionario.py` desde el catálogo de PostgreSQL (`bts_vuelos`) y las especificaciones de consumo, así que refleja la estructura real y no una descripción aparte.

Unidades: minutos en demoras y duraciones, millas en distancias y HHMM en hora local del aeropuerto en las horas originales. Las horas normalizadas son `timestamptz` en UTC.

| Documento complementario | Contenido |
|---|---|
| `1-data-administrator` (diccionario de 109 campos) | Significado de negocio de cada campo BTS; el paquete de datos lo incluye como `campos_bts_109_data_administrator.csv` |
| Diccionarios del paquete de datos (`descriptivo.csv`, `predictivo.csv`, `modelo_dimensional_*.csv`, `referencia_*.csv`) | Una fila por columna de cada archivo exportado, con tipo, descripción, unidad, origen y tratamiento; el predictivo agrega el uso en el modelo |
| `variables_derivadas_contrato.csv` (paquete de datos) | Definición de cada variable derivada del contrato |
| `datasets.md` | Qué columnas trae cada dataset y qué banderas usa |
| `calidad_de_datos.md` | Reglas aplicadas a cada campo |

## 1. Mapeo de los 109 campos BTS

| # | Campo BTS | Staging (tipo) | Curado (tipo) | Hecho dw | Descriptivo (51) | Predictivo (48) | Tratamiento |
|---|---|---|---|---|---|---|---|
| 1 | Year | year (smallint) | year (smallint) |  | year | filtro |  |
| 2 | Quarter | quarter (smallint) | quarter (smallint) |  | quarter | no usada en el modelo |  |
| 3 | Month | month (smallint) | month (smallint) |  | month | predictor directo |  |
| 4 | DayofMonth | dayof_month (smallint) | day_of_month (smallint) |  | day_of_month | predictor directo |  |
| 5 | DayOfWeek | day_of_week (smallint) | day_of_week (smallint) |  | day_of_week | predictor directo |  |
| 6 | FlightDate | flight_date (date) | flight_date (date) |  | fl_date | base de variable derivada |  |
| 7 | Reporting_Airline | reporting_airline (text) | reporting_airline (text) |  | carrier_code | predictor directo |  |
| 8 | DOT_ID_Reporting_Airline | dot_id_reporting_airline (integer) | dot_id_reporting_airline (integer) |  | airline_id | no usada en el modelo |  |
| 9 | IATA_CODE_Reporting_Airline | iata_code_reporting_airline (text) | iata_code_reporting_airline (text) |  |  |  |  |
| 10 | Tail_Number | tail_number (text) | tail_number (text) | matricula | tail_num | base de variable derivada |  |
| 11 | Flight_Number_Reporting_Airline | flight_number_reporting_airline (text) | flight_number_reporting_airline (text) | numero_vuelo | flight_number | no usada en el modelo |  |
| 12 | OriginAirportID | origin_airport_id (integer) | origin_airport_id (integer) |  | origin_airport_id | no usada en el modelo |  |
| 13 | OriginAirportSeqID | origin_airport_seq_id (integer) | origin_airport_seq_id (integer) |  |  |  |  |
| 14 | OriginCityMarketID | origin_city_market_id (integer) | origin_city_market_id (integer) |  |  |  |  |
| 15 | Origin | origin (text) | origin (text) |  | origin | predictor directo |  |
| 16 | OriginCityName | origin_city_name (text) | origin_city_name (text) |  | origin_city_name | no usada en el modelo |  |
| 17 | OriginState | origin_state (text) | origin_state (text) |  | origin_state | no usada en el modelo |  |
| 18 | OriginStateFips | origin_state_fips (text) | origin_state_fips (text) |  |  |  |  |
| 19 | OriginStateName | origin_state_name (text) | origin_state_name (text) |  | origin_state_name |  |  |
| 20 | OriginWac | origin_wac (smallint) | origin_wac (smallint) |  |  |  |  |
| 21 | DestAirportID | dest_airport_id (integer) | dest_airport_id (integer) |  | dest_airport_id | no usada en el modelo |  |
| 22 | DestAirportSeqID | dest_airport_seq_id (integer) | dest_airport_seq_id (integer) |  |  |  |  |
| 23 | DestCityMarketID | dest_city_market_id (integer) | dest_city_market_id (integer) |  |  |  |  |
| 24 | Dest | dest (text) | dest (text) |  | dest | predictor directo |  |
| 25 | DestCityName | dest_city_name (text) | dest_city_name (text) |  | dest_city_name | no usada en el modelo |  |
| 26 | DestState | dest_state (text) | dest_state (text) |  | dest_state | no usada en el modelo |  |
| 27 | DestStateFips | dest_state_fips (text) | dest_state_fips (text) |  |  |  |  |
| 28 | DestStateName | dest_state_name (text) | dest_state_name (text) |  | dest_state_name |  |  |
| 29 | DestWac | dest_wac (smallint) | dest_wac (smallint) |  |  |  |  |
| 30 | CRSDepTime | crs_dep_time (char(4)) | crs_dep_time (character(4)) | hora_salida_programada | crs_dep_time | base de variable derivada | HHMM local conservado; 2400 = día siguiente (RD12) |
| 31 | DepTime | dep_time (char(4)) | dep_time (character(4)) | hora_salida_real | dep_time | excluida por fuga | HHMM local conservado; 2400 = día siguiente (RD12) |
| 32 | DepDelay | dep_delay (numeric(9,2)) | dep_delay (smallint) | retraso_salida | dep_delay | excluida por fuga | entero verificado → smallint; signo conservado (RD03) |
| 33 | DepDelayMinutes | dep_delay_minutes (numeric(9,2)) | dep_delay_minutes (smallint) | retraso_salida_min |  | excluida por fuga | entero verificado → smallint |
| 34 | DepDel15 | dep_del15 (smallint) | dep_del15 (smallint) | salida_retrasada_15 | dep_del15 | excluida por fuga |  |
| 35 | DepartureDelayGroups | departure_delay_groups (smallint) | departure_delay_groups (smallint) |  |  |  |  |
| 36 | DepTimeBlk | dep_time_blk (text) | dep_time_blk (text) |  | dep_time_blk | no usada en el modelo |  |
| 37 | TaxiOut | taxi_out (numeric(9,2)) | taxi_out (smallint) | taxi_out | taxi_out | excluida por fuga | entero verificado → smallint |
| 38 | WheelsOff | wheels_off (char(4)) | wheels_off (character(4)) | hora_despegue | wheels_off |  | HHMM local conservado; 2400 = día siguiente (RD12) |
| 39 | WheelsOn | wheels_on (char(4)) | wheels_on (character(4)) | hora_aterrizaje | wheels_on |  | HHMM local conservado; 2400 = día siguiente (RD12) |
| 40 | TaxiIn | taxi_in (numeric(9,2)) | taxi_in (smallint) | taxi_in | taxi_in | excluida por fuga | entero verificado → smallint |
| 41 | CRSArrTime | crs_arr_time (char(4)) | crs_arr_time (character(4)) | hora_llegada_programada | crs_arr_time | base de variable derivada | HHMM local conservado; 2400 = día siguiente (RD12) |
| 42 | ArrTime | arr_time (char(4)) | arr_time (character(4)) | hora_llegada_real | arr_time | excluida por fuga | HHMM local conservado; 2400 = día siguiente (RD12) |
| 43 | ArrDelay | arr_delay (numeric(9,2)) | arr_delay (smallint) | retraso_llegada | arr_delay | excluida por fuga | entero verificado → smallint; signo conservado (RD03) |
| 44 | ArrDelayMinutes | arr_delay_minutes (numeric(9,2)) | arr_delay_minutes (smallint) | retraso_llegada_min | arr_delay_minutes | excluida por fuga | entero verificado → smallint |
| 45 | ArrDel15 | arr_del15 (smallint) | arr_del15 (smallint) | llegada_retrasada_15 | arr_del15 | objetivo |  |
| 46 | ArrivalDelayGroups | arrival_delay_groups (smallint) | arrival_delay_groups (smallint) |  |  |  |  |
| 47 | ArrTimeBlk | arr_time_blk (text) | arr_time_blk (text) |  | arr_time_blk | no usada en el modelo |  |
| 48 | Cancelled | cancelled (smallint) | cancelled (smallint) | cancelado | cancelled | filtro |  |
| 49 | CancellationCode | cancellation_code (text) | cancellation_code (text) |  | cancellation_code | excluida por fuga | D = seguridad (contexto COVID-19 2020) |
| 50 | Diverted | diverted (smallint) | diverted (smallint) | desviado | diverted | filtro |  |
| 51 | CRSElapsedTime | crs_elapsed_time (numeric(9,2)) | crs_elapsed_time (smallint) |  | crs_elapsed_time | predictor directo | RD06: crs_elapsed_time_an (> 0); entero verificado → smallint |
| 52 | ActualElapsedTime | actual_elapsed_time (numeric(9,2)) | actual_elapsed_time (smallint) |  | actual_elapsed_time | excluida por fuga | RD06: actual_elapsed_time_an (> 0); entero verificado → smallint |
| 53 | AirTime | air_time (numeric(9,2)) | air_time (smallint) |  | air_time | excluida por fuga | RD06: air_time_an (> 0); entero verificado → smallint |
| 54 | Flights | flights (numeric(9,2)) | flights (smallint) |  |  |  | entero verificado → smallint |
| 55 | Distance | distance (numeric(9,2)) | distance (smallint) | distancia | distance | predictor directo | entero verificado → smallint |
| 56 | DistanceGroup | distance_group (smallint) | distance_group (smallint) |  | distance_group | no usada en el modelo |  |
| 57 | CarrierDelay | carrier_delay (numeric(9,2)) | carrier_delay (smallint) | demora_aerolinea | carrier_delay | excluida por fuga | entero verificado → smallint |
| 58 | WeatherDelay | weather_delay (numeric(9,2)) | weather_delay (smallint) | demora_clima | weather_delay | excluida por fuga | entero verificado → smallint |
| 59 | NASDelay | nas_delay (numeric(9,2)) | nas_delay (smallint) | demora_nas | nas_delay | excluida por fuga | entero verificado → smallint |
| 60 | SecurityDelay | security_delay (numeric(9,2)) | security_delay (smallint) | demora_seguridad | security_delay | excluida por fuga | entero verificado → smallint |
| 61 | LateAircraftDelay | late_aircraft_delay (numeric(9,2)) | late_aircraft_delay (smallint) | demora_avion_tardio | late_aircraft_delay | excluida por fuga | entero verificado → smallint |
| 62 | FirstDepTime | first_dep_time (char(4)) | first_dep_time (character(4)) | hora_primera_salida | first_dep_time | excluida por fuga | HHMM local conservado; 2400 = día siguiente (RD12) |
| 63 | TotalAddGTime | total_add_g_time (numeric(9,2)) | total_add_g_time (smallint) | tiempo_retorno_puerta_total | total_add_gtime | excluida por fuga | entero verificado → smallint |
| 64 | LongestAddGTime | longest_add_g_time (numeric(9,2)) | longest_add_g_time (smallint) | tiempo_retorno_puerta_max | longest_add_gtime | excluida por fuga | entero verificado → smallint |
| 65 | DivAirportLandings | div_airport_landings (smallint) | div_airport_landings (smallint) |  |  |  | 9 = retorno aéreo y cancelación (RD10) |
| 66 | DivReachedDest | div_reached_dest (smallint) | div_reached_dest (smallint) | desvio_llego_destino |  |  |  |
| 67 | DivActualElapsedTime | div_actual_elapsed_time (numeric(9,2)) | div_actual_elapsed_time (smallint) |  |  |  | RD06: div_actual_elapsed_time_an (> 0); entero verificado → smallint |
| 68 | DivArrDelay | div_arr_delay (numeric(9,2)) | div_arr_delay (smallint) | desvio_retraso_llegada |  |  | entero verificado → smallint |
| 69 | DivDistance | div_distance (numeric(9,2)) | div_distance (smallint) | desvio_distancia |  |  | entero verificado → smallint |
| 70 | Div1Airport | div1_airport (text) | div1_airport (text) |  |  |  |  |
| 71 | Div1AirportID | div1_airport_id (integer) | div1_airport_id (integer) |  |  |  |  |
| 72 | Div1AirportSeqID | div1_airport_seq_id (integer) | div1_airport_seq_id (integer) |  |  |  |  |
| 73 | Div1WheelsOn | div1_wheels_on (char(4)) | div1_wheels_on (character(4)) |  |  |  | HHMM local conservado; 2400 = día siguiente (RD12) |
| 74 | Div1TotalGTime | div1_total_g_time (numeric(9,2)) | div1_total_g_time (smallint) |  |  |  | entero verificado → smallint |
| 75 | Div1LongestGTime | div1_longest_g_time (numeric(9,2)) | div1_longest_g_time (smallint) |  |  |  | entero verificado → smallint |
| 76 | Div1WheelsOff | div1_wheels_off (char(4)) | div1_wheels_off (character(4)) |  |  |  | HHMM local conservado; 2400 = día siguiente (RD12) |
| 77 | Div1TailNum | div1_tail_num (text) | div1_tail_num (text) |  |  |  |  |
| 78 | Div2Airport | div2_airport (text) | div2_airport (text) |  |  |  |  |
| 79 | Div2AirportID | div2_airport_id (integer) | div2_airport_id (integer) |  |  |  |  |
| 80 | Div2AirportSeqID | div2_airport_seq_id (integer) | div2_airport_seq_id (integer) |  |  |  |  |
| 81 | Div2WheelsOn | div2_wheels_on (char(4)) | div2_wheels_on (character(4)) |  |  |  | HHMM local conservado; 2400 = día siguiente (RD12) |
| 82 | Div2TotalGTime | div2_total_g_time (numeric(9,2)) | div2_total_g_time (smallint) |  |  |  | entero verificado → smallint |
| 83 | Div2LongestGTime | div2_longest_g_time (numeric(9,2)) | div2_longest_g_time (smallint) |  |  |  | entero verificado → smallint |
| 84 | Div2WheelsOff | div2_wheels_off (char(4)) | div2_wheels_off (character(4)) |  |  |  | HHMM local conservado; 2400 = día siguiente (RD12) |
| 85 | Div2TailNum | div2_tail_num (text) | div2_tail_num (text) |  |  |  |  |
| 86 | Div3Airport | div3_airport (text) | div3_airport (text) |  |  |  |  |
| 87 | Div3AirportID | div3_airport_id (integer) | div3_airport_id (integer) |  |  |  |  |
| 88 | Div3AirportSeqID | div3_airport_seq_id (integer) | div3_airport_seq_id (integer) |  |  |  |  |
| 89 | Div3WheelsOn | div3_wheels_on (char(4)) | div3_wheels_on (character(4)) |  |  |  | HHMM local conservado; 2400 = día siguiente (RD12) |
| 90 | Div3TotalGTime | div3_total_g_time (numeric(9,2)) | div3_total_g_time (smallint) |  |  |  | entero verificado → smallint |
| 91 | Div3LongestGTime | div3_longest_g_time (numeric(9,2)) | div3_longest_g_time (smallint) |  |  |  | entero verificado → smallint |
| 92 | Div3WheelsOff | div3_wheels_off (char(4)) | div3_wheels_off (character(4)) |  |  |  | HHMM local conservado; 2400 = día siguiente (RD12) |
| 93 | Div3TailNum | div3_tail_num (text) | div3_tail_num (text) |  |  |  |  |
| 94 | Div4Airport | div4_airport (text) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses) |
| 95 | Div4AirportID | div4_airport_id (integer) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses) |
| 96 | Div4AirportSeqID | div4_airport_seq_id (integer) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses) |
| 97 | Div4WheelsOn | div4_wheels_on (char(4)) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses); HHMM local conservado; 2400 = día siguiente (RD12) |
| 98 | Div4TotalGTime | div4_total_g_time (numeric(9,2)) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses); entero verificado → smallint |
| 99 | Div4LongestGTime | div4_longest_g_time (numeric(9,2)) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses); entero verificado → smallint |
| 100 | Div4WheelsOff | div4_wheels_off (char(4)) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses); HHMM local conservado; 2400 = día siguiente (RD12) |
| 101 | Div4TailNum | div4_tail_num (text) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses) |
| 102 | Div5Airport | div5_airport (text) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses) |
| 103 | Div5AirportID | div5_airport_id (integer) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses) |
| 104 | Div5AirportSeqID | div5_airport_seq_id (integer) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses) |
| 105 | Div5WheelsOn | div5_wheels_on (char(4)) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses); HHMM local conservado; 2400 = día siguiente (RD12) |
| 106 | Div5TotalGTime | div5_total_g_time (numeric(9,2)) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses); entero verificado → smallint |
| 107 | Div5LongestGTime | div5_longest_g_time (numeric(9,2)) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses); entero verificado → smallint |
| 108 | Div5WheelsOff | div5_wheels_off (char(4)) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses); HHMM local conservado; 2400 = día siguiente (RD12) |
| 109 | Div5TailNum | div5_tail_num (text) | — |  |  |  | excluido de consumo (RD13: vacío en 132 meses) |

Columna física 110 (sin nombre): conservada en staging (`col_110_sin_nombre`), excluida de curado y consumo (RD13).

## 2. Capa curada (`curado`)

### `curado.clave_repetida`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| grupo | text | no |  |
| flight_date | date | no |  |
| reporting_airline | text | no |  |
| flight_number_reporting_airline | text | no |  |
| origin_airport_id | integer | no |  |
| dest_airport_id | integer | no |  |
| crs_dep_time | character(4) | no |  |
| n_filas | integer | no |  |
| n_huellas | integer | no |  |
| filas | jsonb | no |  |
| version_reglas | text | no |  |

### `curado.copia_exacta`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| huella_fila | bytea | no |  |
| n_copias | integer | no |  |
| representante | jsonb | no |  |
| filas | jsonb | no |  |
| version_reglas | text | no |  |

### `curado.identidad_fila`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| periodo | integer | no |  |
| registro_ordinal | integer | no |  |
| clave_duplicada | boolean | no |  |
| copia_exacta | boolean | no |  |
| representante | boolean | no |  |

### `curado.plantilla_vuelo`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| vuelo_id | bigint | no |  |
| periodo | integer | no |  |
| registro_ordinal | integer | no |  |
| huella_fila | bytea | no |  |
| year | smallint | sí |  |
| quarter | smallint | sí |  |
| month | smallint | sí |  |
| day_of_month | smallint | sí |  |
| day_of_week | smallint | sí |  |
| flight_date | date | sí |  |
| reporting_airline | text | sí |  |
| dot_id_reporting_airline | integer | sí |  |
| iata_code_reporting_airline | text | sí |  |
| tail_number | text | sí |  |
| flight_number_reporting_airline | text | sí |  |
| origin_airport_id | integer | sí |  |
| origin_airport_seq_id | integer | sí |  |
| origin_city_market_id | integer | sí |  |
| origin | text | sí |  |
| origin_city_name | text | sí |  |
| origin_state | text | sí |  |
| origin_state_fips | text | sí |  |
| origin_state_name | text | sí |  |
| origin_wac | smallint | sí |  |
| dest_airport_id | integer | sí |  |
| dest_airport_seq_id | integer | sí |  |
| dest_city_market_id | integer | sí |  |
| dest | text | sí |  |
| dest_city_name | text | sí |  |
| dest_state | text | sí |  |
| dest_state_fips | text | sí |  |
| dest_state_name | text | sí |  |
| dest_wac | smallint | sí |  |
| crs_dep_time | character(4) | sí |  |
| dep_time | character(4) | sí |  |
| dep_delay | smallint | sí |  |
| dep_delay_minutes | smallint | sí |  |
| dep_del15 | smallint | sí |  |
| departure_delay_groups | smallint | sí |  |
| dep_time_blk | text | sí |  |
| taxi_out | smallint | sí |  |
| wheels_off | character(4) | sí |  |
| wheels_on | character(4) | sí |  |
| taxi_in | smallint | sí |  |
| crs_arr_time | character(4) | sí |  |
| arr_time | character(4) | sí |  |
| arr_delay | smallint | sí |  |
| arr_delay_minutes | smallint | sí |  |
| arr_del15 | smallint | sí |  |
| arrival_delay_groups | smallint | sí |  |
| arr_time_blk | text | sí |  |
| cancelled | smallint | sí |  |
| cancellation_code | text | sí |  |
| diverted | smallint | sí |  |
| crs_elapsed_time | smallint | sí |  |
| actual_elapsed_time | smallint | sí |  |
| air_time | smallint | sí |  |
| flights | smallint | sí |  |
| distance | smallint | sí |  |
| distance_group | smallint | sí |  |
| carrier_delay | smallint | sí |  |
| weather_delay | smallint | sí |  |
| nas_delay | smallint | sí |  |
| security_delay | smallint | sí |  |
| late_aircraft_delay | smallint | sí |  |
| first_dep_time | character(4) | sí |  |
| total_add_g_time | smallint | sí |  |
| longest_add_g_time | smallint | sí |  |
| div_airport_landings | smallint | sí |  |
| div_reached_dest | smallint | sí |  |
| div_actual_elapsed_time | smallint | sí |  |
| div_arr_delay | smallint | sí |  |
| div_distance | smallint | sí |  |
| div1_airport | text | sí |  |
| div1_airport_id | integer | sí |  |
| div1_airport_seq_id | integer | sí |  |
| div1_wheels_on | character(4) | sí |  |
| div1_total_g_time | smallint | sí |  |
| div1_longest_g_time | smallint | sí |  |
| div1_wheels_off | character(4) | sí |  |
| div1_tail_num | text | sí |  |
| div2_airport | text | sí |  |
| div2_airport_id | integer | sí |  |
| div2_airport_seq_id | integer | sí |  |
| div2_wheels_on | character(4) | sí |  |
| div2_total_g_time | smallint | sí |  |
| div2_longest_g_time | smallint | sí |  |
| div2_wheels_off | character(4) | sí |  |
| div2_tail_num | text | sí |  |
| div3_airport | text | sí |  |
| div3_airport_id | integer | sí |  |
| div3_airport_seq_id | integer | sí |  |
| div3_wheels_on | character(4) | sí |  |
| div3_total_g_time | smallint | sí |  |
| div3_longest_g_time | smallint | sí |  |
| div3_wheels_off | character(4) | sí |  |
| div3_tail_num | text | sí |  |
| crs_elapsed_time_an | smallint | sí |  |
| actual_elapsed_time_an | smallint | sí |  |
| air_time_an | smallint | sí |  |
| div_actual_elapsed_time_an | smallint | sí |  |
| medidas_inhabilitadas | text[] | no |  |
| estado_vuelo | text | no |  |
| clave_incompleta | boolean | no |  |
| clave_duplicada | boolean | no |  |
| copia_exacta | boolean | no |  |
| representante_copia | boolean | no |  |
| sin_dato_llegada | boolean | no |  |
| llegada_incoherente | boolean | no |  |
| elegible_b | boolean | no |  |
| elegible_r | boolean | no |  |
| elegible_s | boolean | no |  |
| motivos_exclusion | text[] | no |  |
| demora_extrema | boolean | no |  |
| categoria_retraso | text | no |  |
| severidad_retraso | text | sí |  |
| retraso_total | smallint | sí |  |
| indicador_puntualidad | smallint | sí |  |
| causas_evaluables | boolean | no |  |
| retraso_total_causas | smallint | sí |  |
| diferencia_causas_llegada | smallint | sí |  |
| causa_principal | text | sí |  |
| semana_iso | smallint | sí |  |
| anio_iso | smallint | sí |  |
| trimestre | smallint | sí |  |
| es_fin_de_semana | boolean | sí |  |
| es_festivo_nominal | boolean | sí |  |
| es_festivo_observado | boolean | sí |  |
| es_dia_festivo | boolean | sí |  |
| ruta_dirigida | text | sí |  |
| velocidad_implicita | numeric(6,1) | sí |  |
| velocidad_elevada | boolean | no |  |
| indicador_retorno_aereo_cancelado | boolean | sí |  |
| conteo_aterrizajes_desvio | smallint | sí |  |
| hora_salida_programada | smallint | sí |  |
| hora_llegada_programada | smallint | sí |  |
| periodo_comparacion | text | no |  |
| es_retorno_puerta | smallint | no |  |
| diferencia_duracion | smallint | sí |  |
| recuperacion_en_vuelo | smallint | sí |  |
| salida_programada_local | timestamp without time zone | sí |  |
| salida_programada_utc | timestamp with time zone | sí |  |
| estado_hora_salida | text | no |  |
| llegada_programada_local | timestamp without time zone | sí |  |
| llegada_programada_utc | timestamp with time zone | sí |  |
| estado_hora_llegada | text | no |  |
| salida_real_utc | timestamp with time zone | sí |  |
| llegada_real_utc | timestamp with time zone | sí |  |

### `curado.vuelo` — Base limpia común BTS 2011-2021 (contrato DA v1.1). Una fila por registro de staging; vuelo_id = periodo*10^7 + ordinal.

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| vuelo_id | bigint | no |  |
| periodo | integer | no |  |
| registro_ordinal | integer | no |  |
| huella_fila | bytea | no |  |
| year | smallint | sí |  |
| quarter | smallint | sí |  |
| month | smallint | sí |  |
| day_of_month | smallint | sí |  |
| day_of_week | smallint | sí |  |
| flight_date | date | sí |  |
| reporting_airline | text | sí |  |
| dot_id_reporting_airline | integer | sí |  |
| iata_code_reporting_airline | text | sí |  |
| tail_number | text | sí |  |
| flight_number_reporting_airline | text | sí |  |
| origin_airport_id | integer | sí |  |
| origin_airport_seq_id | integer | sí |  |
| origin_city_market_id | integer | sí |  |
| origin | text | sí |  |
| origin_city_name | text | sí |  |
| origin_state | text | sí |  |
| origin_state_fips | text | sí |  |
| origin_state_name | text | sí |  |
| origin_wac | smallint | sí |  |
| dest_airport_id | integer | sí |  |
| dest_airport_seq_id | integer | sí |  |
| dest_city_market_id | integer | sí |  |
| dest | text | sí |  |
| dest_city_name | text | sí |  |
| dest_state | text | sí |  |
| dest_state_fips | text | sí |  |
| dest_state_name | text | sí |  |
| dest_wac | smallint | sí |  |
| crs_dep_time | character(4) | sí |  |
| dep_time | character(4) | sí |  |
| dep_delay | smallint | sí |  |
| dep_delay_minutes | smallint | sí |  |
| dep_del15 | smallint | sí |  |
| departure_delay_groups | smallint | sí |  |
| dep_time_blk | text | sí |  |
| taxi_out | smallint | sí |  |
| wheels_off | character(4) | sí |  |
| wheels_on | character(4) | sí |  |
| taxi_in | smallint | sí |  |
| crs_arr_time | character(4) | sí |  |
| arr_time | character(4) | sí |  |
| arr_delay | smallint | sí |  |
| arr_delay_minutes | smallint | sí |  |
| arr_del15 | smallint | sí |  |
| arrival_delay_groups | smallint | sí |  |
| arr_time_blk | text | sí |  |
| cancelled | smallint | sí |  |
| cancellation_code | text | sí |  |
| diverted | smallint | sí |  |
| crs_elapsed_time | smallint | sí |  |
| actual_elapsed_time | smallint | sí |  |
| air_time | smallint | sí |  |
| flights | smallint | sí |  |
| distance | smallint | sí |  |
| distance_group | smallint | sí |  |
| carrier_delay | smallint | sí |  |
| weather_delay | smallint | sí |  |
| nas_delay | smallint | sí |  |
| security_delay | smallint | sí |  |
| late_aircraft_delay | smallint | sí |  |
| first_dep_time | character(4) | sí |  |
| total_add_g_time | smallint | sí |  |
| longest_add_g_time | smallint | sí |  |
| div_airport_landings | smallint | sí |  |
| div_reached_dest | smallint | sí |  |
| div_actual_elapsed_time | smallint | sí |  |
| div_arr_delay | smallint | sí |  |
| div_distance | smallint | sí |  |
| div1_airport | text | sí |  |
| div1_airport_id | integer | sí |  |
| div1_airport_seq_id | integer | sí |  |
| div1_wheels_on | character(4) | sí |  |
| div1_total_g_time | smallint | sí |  |
| div1_longest_g_time | smallint | sí |  |
| div1_wheels_off | character(4) | sí |  |
| div1_tail_num | text | sí |  |
| div2_airport | text | sí |  |
| div2_airport_id | integer | sí |  |
| div2_airport_seq_id | integer | sí |  |
| div2_wheels_on | character(4) | sí |  |
| div2_total_g_time | smallint | sí |  |
| div2_longest_g_time | smallint | sí |  |
| div2_wheels_off | character(4) | sí |  |
| div2_tail_num | text | sí |  |
| div3_airport | text | sí |  |
| div3_airport_id | integer | sí |  |
| div3_airport_seq_id | integer | sí |  |
| div3_wheels_on | character(4) | sí |  |
| div3_total_g_time | smallint | sí |  |
| div3_longest_g_time | smallint | sí |  |
| div3_wheels_off | character(4) | sí |  |
| div3_tail_num | text | sí |  |
| crs_elapsed_time_an | smallint | sí |  |
| actual_elapsed_time_an | smallint | sí |  |
| air_time_an | smallint | sí |  |
| div_actual_elapsed_time_an | smallint | sí |  |
| medidas_inhabilitadas | text[] | no |  |
| estado_vuelo | text | no |  |
| clave_incompleta | boolean | no |  |
| clave_duplicada | boolean | no |  |
| copia_exacta | boolean | no |  |
| representante_copia | boolean | no |  |
| sin_dato_llegada | boolean | no |  |
| llegada_incoherente | boolean | no |  |
| elegible_b | boolean | no |  |
| elegible_r | boolean | no |  |
| elegible_s | boolean | no | Población S: B, no cancelado, terna de salida presente y coherente. Definida por el BI y aceptada por el Data Administrator para validación técnica (revisión 1.2). |
| motivos_exclusion | text[] | no | Todos los motivos aplicables (ref.motivo_exclusion); un registro puede acumular varios. |
| demora_extrema | boolean | no |  |
| categoria_retraso | text | no |  |
| severidad_retraso | text | sí |  |
| retraso_total | smallint | sí |  |
| indicador_puntualidad | smallint | sí |  |
| causas_evaluables | boolean | no |  |
| retraso_total_causas | smallint | sí |  |
| diferencia_causas_llegada | smallint | sí |  |
| causa_principal | text | sí |  |
| semana_iso | smallint | sí |  |
| anio_iso | smallint | sí |  |
| trimestre | smallint | sí |  |
| es_fin_de_semana | boolean | sí |  |
| es_festivo_nominal | boolean | sí |  |
| es_festivo_observado | boolean | sí |  |
| es_dia_festivo | boolean | sí |  |
| ruta_dirigida | text | sí |  |
| velocidad_implicita | numeric(6,1) | sí |  |
| velocidad_elevada | boolean | no |  |
| indicador_retorno_aereo_cancelado | boolean | sí |  |
| conteo_aterrizajes_desvio | smallint | sí |  |
| hora_salida_programada | smallint | sí |  |
| hora_llegada_programada | smallint | sí |  |
| periodo_comparacion | text | no |  |
| es_retorno_puerta | smallint | no |  |
| diferencia_duracion | smallint | sí |  |
| recuperacion_en_vuelo | smallint | sí |  |
| salida_programada_local | timestamp without time zone | sí |  |
| salida_programada_utc | timestamp with time zone | sí |  |
| estado_hora_salida | text | no |  |
| llegada_programada_local | timestamp without time zone | sí |  |
| llegada_programada_utc | timestamp with time zone | sí |  |
| estado_hora_llegada | text | no |  |
| salida_real_utc | timestamp with time zone | sí |  |
| llegada_real_utc | timestamp with time zone | sí |  |

## 3. Modelo dimensional (`dw`)

### `dw.agg_causas_mensual`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| mes_key | integer | no |  |
| aerolinea_key | integer | no |  |
| aeropuerto_origen_key | integer | no |  |
| aeropuerto_destino_key | integer | no |  |
| causa | character varying(12) | no |  |
| minutos | bigint | no |  |
| n_causas_eval | bigint | no |  |
| version_datos | character varying(30) | no |  |
| version_reglas | character varying(10) | no |  |

### `dw.agg_distribucion_mensual`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| mes_key | integer | no |  |
| aerolinea_key | integer | no |  |
| aeropuerto_origen_key | integer | no |  |
| aeropuerto_destino_key | integer | no |  |
| grupo_retraso_key | smallint | no |  |
| n_r | bigint | no |  |
| version_datos | character varying(30) | no |  |
| version_reglas | character varying(10) | no |  |

### `dw.agg_mediana`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| nivel | character varying(30) | no |  |
| clave_nivel | character varying(40) | no |  |
| periodo | character varying(9) | no |  |
| mediana_retraso_retrasados | numeric(8,2) | sí |  |
| n_t | bigint | no |  |
| version_datos | character varying(30) | no |  |
| version_reglas | character varying(10) | no |  |

### `dw.agg_ruta_mensual`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| mes_key | integer | no |  |
| aerolinea_key | integer | no |  |
| aeropuerto_origen_key | integer | no |  |
| aeropuerto_destino_key | integer | no |  |
| n_filas | bigint | no |  |
| n_b | bigint | no |  |
| n_r | bigint | no |  |
| n_p | bigint | no |  |
| n_t | bigint | no |  |
| n_s | bigint | no |  |
| n_s_puntual | bigint | no |  |
| n_cancelados | bigint | no |  |
| n_desviados | bigint | no |  |
| n_excluidos | bigint | no |  |
| sum_retraso_llegada | bigint | no |  |
| sum_retraso_llegada_min | bigint | no |  |
| sum_retraso_retrasados | bigint | no |  |
| n_anticipados | bigint | no |  |
| n_severos | bigint | no |  |
| sum_retraso_salida_min | bigint | no |  |
| n_taxi_out | bigint | no |  |
| sum_taxi_out | bigint | no |  |
| n_duracion_eval | bigint | no |  |
| sum_diferencia_duracion | bigint | no |  |
| n_recuperacion_eval | bigint | no |  |
| sum_recuperacion | bigint | no |  |
| n_cancel_a | bigint | no |  |
| n_cancel_b | bigint | no |  |
| n_cancel_c | bigint | no |  |
| n_cancel_d | bigint | no |  |
| n_cancel_sin_codigo | bigint | no |  |
| n_causas_eval | bigint | no |  |
| sum_retraso_total_causas | bigint | no |  |
| n_retorno_puerta | bigint | no |  |
| sum_distancia | bigint | no |  |
| version_datos | character varying(30) | no |  |
| version_reglas | character varying(10) | no |  |

### `dw.agg_segmentos_mensual`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| mes_key | integer | no |  |
| aerolinea_key | integer | no |  |
| aeropuerto_origen_key | integer | no |  |
| dia_semana | smallint | no |  |
| es_dia_festivo | boolean | no |  |
| franja | character varying(12) | no |  |
| rango_distancia | character varying(12) | no |  |
| n_filas | bigint | no |  |
| n_b | bigint | no |  |
| n_r | bigint | no |  |
| n_p | bigint | no |  |
| n_t | bigint | no |  |
| n_cancelados | bigint | no |  |
| n_desviados | bigint | no |  |
| sum_retraso_llegada | bigint | no |  |
| sum_retraso_llegada_min | bigint | no |  |
| sum_retraso_retrasados | bigint | no |  |
| n_s | bigint | no |  |
| n_s_puntual | bigint | no |  |
| sum_retraso_salida_min | bigint | no |  |
| n_causas_eval | bigint | no |  |
| sum_retraso_total_causas | bigint | no |  |
| version_datos | character varying(30) | no |  |
| version_reglas | character varying(10) | no |  |

### `dw.dim_aerolinea`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| aerolinea_key | integer | no |  |
| dot_id_aerolinea | integer | sí |  |
| codigo_aerolinea | character varying(3) | sí |  |
| codigo_iata | character varying(3) | sí |  |
| nombre_aerolinea | character varying(200) | sí |  |
| nombre_actual | character varying(120) | sí |  |
| nombre_dot | character varying(160) | sí |  |
| tipo_operador | character varying(13) | sí |  |
| grupo_corporativo_actual | character varying(3) | sí |  |
| tramo_catalogo | text | sí |  |
| es_transicion | boolean | no |  |
| fecha_inicio_vigencia | date | sí |  |
| fecha_fin_vigencia | date | sí |  |
| es_vigente | boolean | no |  |
| primera_fecha_observada | date | sí |  |
| ultima_fecha_observada | date | sí |  |
| origen_vigencia | text | sí |  |

### `dw.dim_aeropuerto`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| aeropuerto_key | integer | no |  |
| airport_seq_id | integer | sí |  |
| airport_id | integer | sí |  |
| codigo_aeropuerto | character varying(4) | sí |  |
| nombre_aeropuerto | character varying(160) | sí |  |
| ciudad | character varying(120) | sí |  |
| city_market_id | integer | sí |  |
| nombre_mercado | character varying(120) | sí |  |
| estado_codigo | character varying(2) | sí |  |
| estado_nombre | character varying(60) | sí |  |
| estado_fips | character varying(2) | sí |  |
| estado_iso | character varying(5) | sí |  |
| pais_iso | character varying(2) | sí |  |
| wac | smallint | sí |  |
| latitud | numeric(10,6) | sí |  |
| longitud | numeric(10,6) | sí |  |
| lat_long | character varying(30) | sí |  |
| nombre_actual | character varying(160) | sí |  |
| etiqueta_aeropuerto | character varying(200) | sí |  |
| variacion_utc | character varying(6) | sí |  |
| zona_iana | character varying(40) | sí |  |
| fecha_inicio_vigencia | date | sí |  |
| fecha_fin_vigencia | date | sí |  |
| es_vigente | boolean | no |  |
| esta_cerrado | boolean | no |  |

### `dw.dim_bloque_horario`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| bloque_horario_key | smallint | no |  |
| codigo_bloque | character varying(9) | sí |  |
| descripcion | character varying(40) | sí |  |
| hora_inicio | smallint | sí |  |
| franja | character varying(12) | sí |  |

### `dw.dim_estado_vuelo`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| estado_vuelo_key | smallint | no |  |
| estado_vuelo | character varying(16) | no |  |
| cancelled | smallint | sí |  |
| diverted | smallint | sí |  |
| codigo_cancelacion | character(1) | sí |  |
| descripcion_cancelacion | character varying(60) | sí |  |
| nota | character varying(200) | sí |  |

### `dw.dim_fecha`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| fecha_key | integer | no |  |
| fecha | date | sí |  |
| anio | smallint | sí |  |
| trimestre | smallint | sí |  |
| mes | smallint | sí |  |
| nombre_mes | character varying(12) | sí |  |
| anio_mes | character(7) | sí |  |
| dia_mes | smallint | sí |  |
| dia_semana | smallint | sí |  |
| nombre_dia | character varying(12) | sí |  |
| semana_iso | smallint | sí |  |
| anio_iso | smallint | sí |  |
| es_fin_de_semana | boolean | sí |  |
| es_festivo_nominal | boolean | sí |  |
| es_festivo_observado | boolean | sí |  |
| es_dia_festivo | boolean | sí |  |
| nombre_festivo | character varying(120) | sí |  |
| periodo_comparacion | character varying(9) | sí |  |

### `dw.dim_grupo_distancia`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| grupo_distancia_key | smallint | no |  |
| descripcion | character varying(40) | no |  |
| rango_distancia | character varying(12) | sí |  |

### `dw.dim_grupo_retraso`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| grupo_retraso_key | smallint | no |  |
| descripcion | character varying(60) | no |  |
| limite_inferior_min | smallint | sí |  |
| categoria_retraso | character varying(25) | no |  |
| severidad_retraso | character varying(16) | sí |  |

### `dw.dim_lote_carga`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| lote_key | integer | no |  |
| version_datos | character varying(30) | no |  |
| version_reglas | character varying(10) | no |  |
| archivo_origen | character varying(160) | no |  |
| periodo | character(7) | no |  |
| sha256_origen | character(64) | no |  |
| filas | bigint | no |  |
| id_ejecucion_staging | text | sí |  |
| id_ejecucion_curado | text | sí |  |
| fecha_carga | timestamp with time zone | no |  |

### `dw.dim_ruta`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| ruta_key | integer | no |  |
| origen_airport_id | integer | sí |  |
| destino_airport_id | integer | sí |  |
| codigo_ruta | character varying(20) | sí |  |
| distancia_referencia | smallint | sí |  |
| grupo_distancia_ref | smallint | sí |  |

### `dw.fact_desvio_aterrizaje`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| vuelo_id | bigint | no |  |
| secuencia | smallint | no |  |
| periodo | integer | no |  |
| aeropuerto_key | integer | no |  |
| hora_aterrizaje | smallint | sí |  |
| hora_despegue | smallint | sí |  |
| tiempo_tierra_total | smallint | sí |  |
| tiempo_tierra_max | smallint | sí |  |
| matricula | character varying(10) | sí |  |

### `dw.fact_vuelos` — Grano: operación reportada (66,79 M). vuelo_id = periodo*10^7 + ordinal CSV.

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| vuelo_id | bigint | no |  |
| periodo | integer | no |  |
| fecha_key | integer | no |  |
| aerolinea_key | integer | no |  |
| aeropuerto_origen_key | integer | no |  |
| aeropuerto_destino_key | integer | no |  |
| ruta_key | integer | no |  |
| bloque_salida_key | smallint | no |  |
| bloque_llegada_key | smallint | no |  |
| estado_vuelo_key | smallint | no |  |
| grupo_retraso_llegada_key | smallint | no |  |
| grupo_retraso_salida_key | smallint | no |  |
| grupo_distancia_key | smallint | no |  |
| lote_key | integer | no |  |
| numero_vuelo | character varying(6) | sí |  |
| matricula | character varying(10) | sí |  |
| hora_salida_programada | smallint | sí |  |
| hora_llegada_programada | smallint | sí |  |
| hora_salida_real | smallint | sí |  |
| hora_llegada_real | smallint | sí |  |
| hora_despegue | smallint | sí |  |
| hora_aterrizaje | smallint | sí |  |
| hora_primera_salida | smallint | sí |  |
| elegible_b | boolean | no |  |
| elegible_r | boolean | no |  |
| elegible_s | boolean | no |  |
| motivos_exclusion | text[] | no |  |
| clave_duplicada | boolean | no |  |
| sin_dato_llegada | boolean | no |  |
| cancelado | smallint | sí |  |
| desviado | smallint | sí |  |
| llegada_retrasada_15 | smallint | sí |  |
| salida_retrasada_15 | smallint | sí |  |
| indicador_puntualidad | smallint | sí |  |
| vuelos | smallint | no |  |
| retraso_salida | smallint | sí |  |
| retraso_salida_min | smallint | sí |  |
| retraso_llegada | smallint | sí |  |
| retraso_llegada_min | smallint | sí |  |
| retraso_total | smallint | sí |  |
| taxi_out | smallint | sí |  |
| taxi_in | smallint | sí |  |
| duracion_programada | smallint | sí |  |
| duracion_real | smallint | sí |  |
| tiempo_aire | smallint | sí |  |
| diferencia_duracion | smallint | sí |  |
| recuperacion_en_vuelo | smallint | sí |  |
| distancia | smallint | sí |  |
| velocidad_implicita | numeric(6,1) | sí |  |
| demora_aerolinea | smallint | sí |  |
| demora_clima | smallint | sí |  |
| demora_nas | smallint | sí |  |
| demora_seguridad | smallint | sí |  |
| demora_avion_tardio | smallint | sí |  |
| causas_evaluables | boolean | no |  |
| retraso_total_causas | smallint | sí |  |
| causa_principal | character varying(12) | sí |  |
| tiempo_retorno_puerta_total | smallint | sí |  |
| tiempo_retorno_puerta_max | smallint | sí |  |
| es_retorno_puerta | smallint | no |  |
| conteo_aterrizajes_desvio | smallint | sí |  |
| indicador_retorno_aereo_cancelado | boolean | sí |  |
| desvio_llego_destino | smallint | sí |  |
| desvio_duracion_real | smallint | sí |  |
| desvio_retraso_llegada | smallint | sí |  |
| desvio_distancia | smallint | sí |  |

### `dw.plantilla_fact_vuelos`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| vuelo_id | bigint | no |  |
| periodo | integer | no |  |
| fecha_key | integer | no |  |
| aerolinea_key | integer | no |  |
| aeropuerto_origen_key | integer | no |  |
| aeropuerto_destino_key | integer | no |  |
| ruta_key | integer | no |  |
| bloque_salida_key | smallint | no |  |
| bloque_llegada_key | smallint | no |  |
| estado_vuelo_key | smallint | no |  |
| grupo_retraso_llegada_key | smallint | no |  |
| grupo_retraso_salida_key | smallint | no |  |
| grupo_distancia_key | smallint | no |  |
| lote_key | integer | no |  |
| numero_vuelo | character varying(6) | sí |  |
| matricula | character varying(10) | sí |  |
| hora_salida_programada | smallint | sí |  |
| hora_llegada_programada | smallint | sí |  |
| hora_salida_real | smallint | sí |  |
| hora_llegada_real | smallint | sí |  |
| hora_despegue | smallint | sí |  |
| hora_aterrizaje | smallint | sí |  |
| hora_primera_salida | smallint | sí |  |
| elegible_b | boolean | no |  |
| elegible_r | boolean | no |  |
| elegible_s | boolean | no |  |
| motivos_exclusion | text[] | no |  |
| clave_duplicada | boolean | no |  |
| sin_dato_llegada | boolean | no |  |
| cancelado | smallint | sí |  |
| desviado | smallint | sí |  |
| llegada_retrasada_15 | smallint | sí |  |
| salida_retrasada_15 | smallint | sí |  |
| indicador_puntualidad | smallint | sí |  |
| vuelos | smallint | no |  |
| retraso_salida | smallint | sí |  |
| retraso_salida_min | smallint | sí |  |
| retraso_llegada | smallint | sí |  |
| retraso_llegada_min | smallint | sí |  |
| retraso_total | smallint | sí |  |
| taxi_out | smallint | sí |  |
| taxi_in | smallint | sí |  |
| duracion_programada | smallint | sí |  |
| duracion_real | smallint | sí |  |
| tiempo_aire | smallint | sí |  |
| diferencia_duracion | smallint | sí |  |
| recuperacion_en_vuelo | smallint | sí |  |
| distancia | smallint | sí |  |
| velocidad_implicita | numeric(6,1) | sí |  |
| demora_aerolinea | smallint | sí |  |
| demora_clima | smallint | sí |  |
| demora_nas | smallint | sí |  |
| demora_seguridad | smallint | sí |  |
| demora_avion_tardio | smallint | sí |  |
| causas_evaluables | boolean | no |  |
| retraso_total_causas | smallint | sí |  |
| causa_principal | character varying(12) | sí |  |
| tiempo_retorno_puerta_total | smallint | sí |  |
| tiempo_retorno_puerta_max | smallint | sí |  |
| es_retorno_puerta | smallint | no |  |
| conteo_aterrizajes_desvio | smallint | sí |  |
| indicador_retorno_aereo_cancelado | boolean | sí |  |
| desvio_llego_destino | smallint | sí |  |
| desvio_duracion_real | smallint | sí |  |
| desvio_retraso_llegada | smallint | sí |  |
| desvio_distancia | smallint | sí |  |

## 4. Referencias (`ref`)

### `ref.aeropuerto_zona`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| airport_id | integer | no |  |
| codigo_aeropuerto | text | sí |  |
| estado_codigo | text | sí |  |
| offset_estandar_catalogo | text | sí |  |
| zona_iana | text | sí |  |
| regla_asignacion | text | no |  |
| offset_estandar_zona | text | sí |  |
| coincide_offset | boolean | sí |  |
| version_zonas | text | no |  |

### `ref.calendario_dia`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| fecha | date | no |  |
| anio | smallint | no |  |
| trimestre | smallint | no |  |
| mes | smallint | no |  |
| dia_mes | smallint | no |  |
| dia_semana_iso | smallint | no |  |
| semana_iso | smallint | no |  |
| anio_iso | smallint | no |  |
| es_fin_de_semana | boolean | no |  |
| es_festivo_nominal | boolean | sí |  |
| es_festivo_observado | boolean | sí |  |
| nombre_festivo | text | sí |  |
| nombre_festivo_nominal | text | sí |  |
| cobertura_validada | boolean | no |  |
| version_calendario | text | no |  |

### `ref.carrier_tramo`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| codigo | text | no |  |
| ordinal | integer | no |  |
| nombre | text | no |  |
| anio_inicio | smallint | no |  |
| anio_fin | smallint | sí |  |

### `ref.catalogo_archivo`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| catalogo | text | no |  |
| archivo | text | no |  |
| url | text | sí |  |
| filas_datos | integer | no |  |
| bytes | bigint | no |  |
| sha256 | character(64) | no |  |
| sha256_verificado | boolean | no |  |
| fecha_descarga_utc | timestamp with time zone | sí |  |
| version_catalogos | text | no |  |
| cargado_utc | timestamp with time zone | no |  |

### `ref.convencion_aerolinea`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| codigo | text | no |  |
| tipo_operador | text | no |  |
| grupo_corporativo_actual | text | no |  |
| fuente | text | no |  |

### `ref.festivo_evento`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| evento | text | no |  |
| anio_nominal | smallint | no |  |
| fecha_nominal | date | no |  |
| fecha_observada | date | no |  |
| regla_nominal | text | no |  |
| regla_observancia | text | no |  |
| fuente | text | no |  |
| version | text | no |  |

### `ref.lookup`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| catalogo | text | no |  |
| ordinal | integer | no |  |
| codigo | text | no |  |
| descripcion | text | sí |  |

### `ref.master_cord`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| airport_seq_id | integer | no |  |
| airport_id | integer | no |  |
| airport | text | sí |  |
| display_airport_name | text | sí |  |
| display_airport_city_name_full | text | sí |  |
| airport_wac | smallint | sí |  |
| airport_country_name | text | sí |  |
| airport_country_code_iso | text | sí |  |
| airport_state_name | text | sí |  |
| airport_state_code | text | sí |  |
| airport_state_fips | text | sí |  |
| city_market_id | integer | sí |  |
| display_city_market_name_full | text | sí |  |
| city_market_wac | smallint | sí |  |
| latitude | numeric(12,8) | sí |  |
| longitude | numeric(12,8) | sí |  |
| utc_local_time_variation | text | sí |  |
| airport_start_date | date | sí |  |
| airport_thru_date | date | sí |  |
| airport_is_closed | smallint | sí |  |
| airport_is_latest | smallint | sí |  |

### `ref.motivo_exclusion`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| codigo | text | no |  |
| poblacion | text | no |  |
| regla | text | no |  |
| clase | text | no |  |
| descripcion | text | no |  |

## 5. Control (`control`)

### `control.archivo_fuente`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| periodo | integer | no |  |
| anio | smallint | no |  |
| mes | smallint | no |  |
| archivo | text | no |  |
| bytes | bigint | no |  |
| sha256 | character(64) | no |  |
| lineas_fisicas | bigint | sí |  |
| cabecera_sha256 | character(64) | sí |  |
| fuente | text | no |  |
| registrado_utc | timestamp with time zone | no |  |

### `control.carga_periodo`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| id | bigint | no |  |
| periodo | integer | no |  |
| id_ejecucion | text | no |  |
| sha256_fuente | character(64) | no |  |
| clave_idempotencia | character(64) | no |  |
| filas_esperadas | bigint | no |  |
| filas_cargadas | bigint | no |  |
| hallazgos_esperados | bigint | no |  |
| hallazgos_cargados | bigint | no |  |
| reglas_esperadas | integer | no |  |
| reglas_cargadas | integer | no |  |
| cargado_utc | timestamp with time zone | no |  |

### `control.ejecucion`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| id_ejecucion | text | no |  |
| comando | text | sí |  |
| version_codigo | text | no |  |
| sha256_codigo | character(64) | no |  |
| version_reglas | text | no |  |
| version_configuracion | text | no |  |
| inicio_utc | timestamp with time zone | sí |  |
| fin_utc | timestamp with time zone | sí |  |
| estado | text | no |  |
| detalle | jsonb | sí |  |

### `control.instancia`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| id | text | no |  |
| descripcion | text | no |  |
| creada_utc | timestamp with time zone | no |  |

### `control.transformacion_periodo`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| id | bigint | no |  |
| capa | text | no |  |
| periodo | integer | no |  |
| id_ejecucion | text | no |  |
| version_codigo | text | no |  |
| version_reglas | text | no |  |
| filas_entrada | bigint | no |  |
| filas_salida | bigint | no |  |
| segundos | numeric(10,2) | sí |  |
| detalle | jsonb | sí |  |
| registrado_utc | timestamp with time zone | no |  |
| huella_dependencias | text | sí |  |

## 6. Calidad (`calidad`)

### `calidad.control_global`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| id_ejecucion | text | no |  |
| control | text | no |  |
| descripcion | text | no |  |
| clase | text | no |  |
| estado | text | no |  |
| resultado | jsonb | no |  |
| registrado_utc | timestamp with time zone | no |  |

### `calidad.hallazgo`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| periodo | integer | no |  |
| registro_ordinal | integer | no |  |
| regla | text | no |  |
| columna | text | no |  |
| valor | text | sí |  |

### `calidad.regla`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| regla | text | no |  |
| area | text | no |  |
| descripcion | text | no |  |
| severidad | text | no |  |
| origen | text | no |  |
| unidad | text | no |  |

### `calidad.resultado_regla`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| periodo | integer | no |  |
| regla | text | no |  |
| columna | text | no |  |
| evaluados | bigint | no |  |
| incumplimientos | bigint | no |  |
| hallazgos_escritos | bigint | no |  |
| version_reglas | text | no |  |
| id_ejecucion | text | no |  |

### `calidad.resumen_periodo`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| periodo | integer | no |  |
| id_ejecucion | text | no |  |
| contenido | jsonb | no |  |

## 7. Clima (piloto) (`clima`)

### `clima.aeropuerto_estacion`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| airport_id | integer | no |  |
| codigo | text | sí |  |
| estacion_id | text | sí |  |
| metodo | text | no |  |
| distancia_km | numeric(8,2) | sí |  |
| cubre_periodo | boolean | sí |  |

### `clima.archivo`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| archivo | text | no |  |
| url | text | no |  |
| bytes | bigint | no |  |
| sha256 | character(64) | no |  |
| filas | integer | no |  |
| descargado_utc | timestamp with time zone | no |  |

### `clima.estacion`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| estacion_id | text | no |  |
| usaf | text | no |  |
| wban | text | no |  |
| nombre | text | sí |  |
| pais | text | sí |  |
| estado | text | sí |  |
| icao | text | sí |  |
| latitud | numeric(9,5) | sí |  |
| longitud | numeric(9,5) | sí |  |
| elevacion_m | numeric(8,1) | sí |  |
| inicio | date | sí |  |
| fin | date | sí |  |
| fuente | text | no |  |
| sha256_fuente | character(64) | no |  |

### `clima.observacion`

| Columna | Tipo | Nulo | Comentario |
|---|---|---|---|
| estacion_id | text | no |  |
| ts_utc | timestamp with time zone | no |  |
| tipo_reporte | text | no |  |
| temperatura_c | numeric(5,1) | sí |  |
| punto_rocio_c | numeric(5,1) | sí |  |
| viento_dir_grados | smallint | sí |  |
| viento_ms | numeric(5,1) | sí |  |
| visibilidad_m | integer | sí |  |
| techo_m | integer | sí |  |
| presion_hpa | numeric(6,1) | sí |  |
| precip_mm | numeric(6,1) | sí |  |
| precip_horas | smallint | sí |  |
| archivo_fuente | text | no |  |

## 8. Vistas de consumo (`publica`)

- `publica.v_aeropuerto_destino` (16 columnas)
- `publica.v_aeropuerto_origen` (16 columnas)
- `publica.v_bi_ruta_mensual` (59 columnas)
- `publica.v_kpi_anual` (33 columnas)
- `publica.v_kpi_anual_aerolinea` (35 columnas)
- `publica.v_kpi_anual_origen` (35 columnas)
- `publica.v_kpi_causas_anual` (4 columnas)
- `publica.v_kpi_global` (32 columnas)
- `publica.v_kpi_global_detalle` (20 columnas)
- `publica.v_kpi_mediana` (5 columnas)
- `publica.v_kpi_mensual` (33 columnas)
- `publica.v_kpi_periodo_comparacion` (33 columnas)
- `publica.v_vuelos_descriptivo` (101 columnas)
- `publica.v_vuelos_predictivo` (68 columnas)
