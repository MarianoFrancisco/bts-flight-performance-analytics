-- GENERADO por bts_etl.ddl (no editar a mano). Staging técnico: 109 columnas BTS tipificadas
-- sin pérdida + columnas técnicas de linaje. NO es el modelo dimensional.
CREATE TABLE IF NOT EXISTS staging.vuelos (
    periodo              integer  NOT NULL,
    registro_ordinal     integer  NOT NULL,
    huella_fila          bytea    NOT NULL,
    year                             smallint,
    quarter                          smallint,
    month                            smallint,
    dayof_month                      smallint,
    day_of_week                      smallint,
    flight_date                      date,
    reporting_airline                text,
    dot_id_reporting_airline         integer,
    iata_code_reporting_airline      text,
    tail_number                      text,
    flight_number_reporting_airline  text,
    origin_airport_id                integer,
    origin_airport_seq_id            integer,
    origin_city_market_id            integer,
    origin                           text,
    origin_city_name                 text,
    origin_state                     text,
    origin_state_fips                text,
    origin_state_name                text,
    origin_wac                       smallint,
    dest_airport_id                  integer,
    dest_airport_seq_id              integer,
    dest_city_market_id              integer,
    dest                             text,
    dest_city_name                   text,
    dest_state                       text,
    dest_state_fips                  text,
    dest_state_name                  text,
    dest_wac                         smallint,
    crs_dep_time                     char(4),
    dep_time                         char(4),
    dep_delay                        numeric(9,2),
    dep_delay_minutes                numeric(9,2),
    dep_del15                        smallint,
    departure_delay_groups           smallint,
    dep_time_blk                     text,
    taxi_out                         numeric(9,2),
    wheels_off                       char(4),
    wheels_on                        char(4),
    taxi_in                          numeric(9,2),
    crs_arr_time                     char(4),
    arr_time                         char(4),
    arr_delay                        numeric(9,2),
    arr_delay_minutes                numeric(9,2),
    arr_del15                        smallint,
    arrival_delay_groups             smallint,
    arr_time_blk                     text,
    cancelled                        smallint,
    cancellation_code                text,
    diverted                         smallint,
    crs_elapsed_time                 numeric(9,2),
    actual_elapsed_time              numeric(9,2),
    air_time                         numeric(9,2),
    flights                          numeric(9,2),
    distance                         numeric(9,2),
    distance_group                   smallint,
    carrier_delay                    numeric(9,2),
    weather_delay                    numeric(9,2),
    nas_delay                        numeric(9,2),
    security_delay                   numeric(9,2),
    late_aircraft_delay              numeric(9,2),
    first_dep_time                   char(4),
    total_add_g_time                 numeric(9,2),
    longest_add_g_time               numeric(9,2),
    div_airport_landings             smallint,
    div_reached_dest                 smallint,
    div_actual_elapsed_time          numeric(9,2),
    div_arr_delay                    numeric(9,2),
    div_distance                     numeric(9,2),
    div1_airport                     text,
    div1_airport_id                  integer,
    div1_airport_seq_id              integer,
    div1_wheels_on                   char(4),
    div1_total_g_time                numeric(9,2),
    div1_longest_g_time              numeric(9,2),
    div1_wheels_off                  char(4),
    div1_tail_num                    text,
    div2_airport                     text,
    div2_airport_id                  integer,
    div2_airport_seq_id              integer,
    div2_wheels_on                   char(4),
    div2_total_g_time                numeric(9,2),
    div2_longest_g_time              numeric(9,2),
    div2_wheels_off                  char(4),
    div2_tail_num                    text,
    div3_airport                     text,
    div3_airport_id                  integer,
    div3_airport_seq_id              integer,
    div3_wheels_on                   char(4),
    div3_total_g_time                numeric(9,2),
    div3_longest_g_time              numeric(9,2),
    div3_wheels_off                  char(4),
    div3_tail_num                    text,
    div4_airport                     text,
    div4_airport_id                  integer,
    div4_airport_seq_id              integer,
    div4_wheels_on                   char(4),
    div4_total_g_time                numeric(9,2),
    div4_longest_g_time              numeric(9,2),
    div4_wheels_off                  char(4),
    div4_tail_num                    text,
    div5_airport                     text,
    div5_airport_id                  integer,
    div5_airport_seq_id              integer,
    div5_wheels_on                   char(4),
    div5_total_g_time                numeric(9,2),
    div5_longest_g_time              numeric(9,2),
    div5_wheels_off                  char(4),
    div5_tail_num                    text,
    col_110_sin_nombre   text,
    CONSTRAINT pk_staging_vuelos PRIMARY KEY (periodo, registro_ordinal)
) PARTITION BY LIST (periodo);

COMMENT ON TABLE staging.vuelos IS 'Staging técnico BTS On-Time 2011-2021. Una partición por mes (AAAAMM). Referencia de linaje: (periodo, registro_ordinal) = archivo mensual + ordinal CSV tras la cabecera.';
COMMENT ON COLUMN staging.vuelos.huella_fila IS 'SHA-256 del registro original interpretado (misma función canónica que el diagnóstico del Data Administrator).';
COMMENT ON COLUMN staging.vuelos.col_110_sin_nombre IS 'Columna física 110 sin nombre (coma final); se conserva hasta que se apruebe su retirada.';
COMMENT ON COLUMN staging.vuelos.year IS 'BTS: Year';
COMMENT ON COLUMN staging.vuelos.quarter IS 'BTS: Quarter';
COMMENT ON COLUMN staging.vuelos.month IS 'BTS: Month';
COMMENT ON COLUMN staging.vuelos.dayof_month IS 'BTS: DayofMonth';
COMMENT ON COLUMN staging.vuelos.day_of_week IS 'BTS: DayOfWeek';
COMMENT ON COLUMN staging.vuelos.flight_date IS 'BTS: FlightDate';
COMMENT ON COLUMN staging.vuelos.reporting_airline IS 'BTS: Reporting_Airline';
COMMENT ON COLUMN staging.vuelos.dot_id_reporting_airline IS 'BTS: DOT_ID_Reporting_Airline';
COMMENT ON COLUMN staging.vuelos.iata_code_reporting_airline IS 'BTS: IATA_CODE_Reporting_Airline';
COMMENT ON COLUMN staging.vuelos.tail_number IS 'BTS: Tail_Number';
COMMENT ON COLUMN staging.vuelos.flight_number_reporting_airline IS 'BTS: Flight_Number_Reporting_Airline';
COMMENT ON COLUMN staging.vuelos.origin_airport_id IS 'BTS: OriginAirportID';
COMMENT ON COLUMN staging.vuelos.origin_airport_seq_id IS 'BTS: OriginAirportSeqID';
COMMENT ON COLUMN staging.vuelos.origin_city_market_id IS 'BTS: OriginCityMarketID';
COMMENT ON COLUMN staging.vuelos.origin IS 'BTS: Origin';
COMMENT ON COLUMN staging.vuelos.origin_city_name IS 'BTS: OriginCityName';
COMMENT ON COLUMN staging.vuelos.origin_state IS 'BTS: OriginState';
COMMENT ON COLUMN staging.vuelos.origin_state_fips IS 'BTS: OriginStateFips';
COMMENT ON COLUMN staging.vuelos.origin_state_name IS 'BTS: OriginStateName';
COMMENT ON COLUMN staging.vuelos.origin_wac IS 'BTS: OriginWac';
COMMENT ON COLUMN staging.vuelos.dest_airport_id IS 'BTS: DestAirportID';
COMMENT ON COLUMN staging.vuelos.dest_airport_seq_id IS 'BTS: DestAirportSeqID';
COMMENT ON COLUMN staging.vuelos.dest_city_market_id IS 'BTS: DestCityMarketID';
COMMENT ON COLUMN staging.vuelos.dest IS 'BTS: Dest';
COMMENT ON COLUMN staging.vuelos.dest_city_name IS 'BTS: DestCityName';
COMMENT ON COLUMN staging.vuelos.dest_state IS 'BTS: DestState';
COMMENT ON COLUMN staging.vuelos.dest_state_fips IS 'BTS: DestStateFips';
COMMENT ON COLUMN staging.vuelos.dest_state_name IS 'BTS: DestStateName';
COMMENT ON COLUMN staging.vuelos.dest_wac IS 'BTS: DestWac';
COMMENT ON COLUMN staging.vuelos.crs_dep_time IS 'BTS: CRSDepTime';
COMMENT ON COLUMN staging.vuelos.dep_time IS 'BTS: DepTime';
COMMENT ON COLUMN staging.vuelos.dep_delay IS 'BTS: DepDelay';
COMMENT ON COLUMN staging.vuelos.dep_delay_minutes IS 'BTS: DepDelayMinutes';
COMMENT ON COLUMN staging.vuelos.dep_del15 IS 'BTS: DepDel15';
COMMENT ON COLUMN staging.vuelos.departure_delay_groups IS 'BTS: DepartureDelayGroups';
COMMENT ON COLUMN staging.vuelos.dep_time_blk IS 'BTS: DepTimeBlk';
COMMENT ON COLUMN staging.vuelos.taxi_out IS 'BTS: TaxiOut';
COMMENT ON COLUMN staging.vuelos.wheels_off IS 'BTS: WheelsOff';
COMMENT ON COLUMN staging.vuelos.wheels_on IS 'BTS: WheelsOn';
COMMENT ON COLUMN staging.vuelos.taxi_in IS 'BTS: TaxiIn';
COMMENT ON COLUMN staging.vuelos.crs_arr_time IS 'BTS: CRSArrTime';
COMMENT ON COLUMN staging.vuelos.arr_time IS 'BTS: ArrTime';
COMMENT ON COLUMN staging.vuelos.arr_delay IS 'BTS: ArrDelay';
COMMENT ON COLUMN staging.vuelos.arr_delay_minutes IS 'BTS: ArrDelayMinutes';
COMMENT ON COLUMN staging.vuelos.arr_del15 IS 'BTS: ArrDel15';
COMMENT ON COLUMN staging.vuelos.arrival_delay_groups IS 'BTS: ArrivalDelayGroups';
COMMENT ON COLUMN staging.vuelos.arr_time_blk IS 'BTS: ArrTimeBlk';
COMMENT ON COLUMN staging.vuelos.cancelled IS 'BTS: Cancelled';
COMMENT ON COLUMN staging.vuelos.cancellation_code IS 'BTS: CancellationCode';
COMMENT ON COLUMN staging.vuelos.diverted IS 'BTS: Diverted';
COMMENT ON COLUMN staging.vuelos.crs_elapsed_time IS 'BTS: CRSElapsedTime';
COMMENT ON COLUMN staging.vuelos.actual_elapsed_time IS 'BTS: ActualElapsedTime';
COMMENT ON COLUMN staging.vuelos.air_time IS 'BTS: AirTime';
COMMENT ON COLUMN staging.vuelos.flights IS 'BTS: Flights';
COMMENT ON COLUMN staging.vuelos.distance IS 'BTS: Distance';
COMMENT ON COLUMN staging.vuelos.distance_group IS 'BTS: DistanceGroup';
COMMENT ON COLUMN staging.vuelos.carrier_delay IS 'BTS: CarrierDelay';
COMMENT ON COLUMN staging.vuelos.weather_delay IS 'BTS: WeatherDelay';
COMMENT ON COLUMN staging.vuelos.nas_delay IS 'BTS: NASDelay';
COMMENT ON COLUMN staging.vuelos.security_delay IS 'BTS: SecurityDelay';
COMMENT ON COLUMN staging.vuelos.late_aircraft_delay IS 'BTS: LateAircraftDelay';
COMMENT ON COLUMN staging.vuelos.first_dep_time IS 'BTS: FirstDepTime';
COMMENT ON COLUMN staging.vuelos.total_add_g_time IS 'BTS: TotalAddGTime';
COMMENT ON COLUMN staging.vuelos.longest_add_g_time IS 'BTS: LongestAddGTime';
COMMENT ON COLUMN staging.vuelos.div_airport_landings IS 'BTS: DivAirportLandings';
COMMENT ON COLUMN staging.vuelos.div_reached_dest IS 'BTS: DivReachedDest';
COMMENT ON COLUMN staging.vuelos.div_actual_elapsed_time IS 'BTS: DivActualElapsedTime';
COMMENT ON COLUMN staging.vuelos.div_arr_delay IS 'BTS: DivArrDelay';
COMMENT ON COLUMN staging.vuelos.div_distance IS 'BTS: DivDistance';
COMMENT ON COLUMN staging.vuelos.div1_airport IS 'BTS: Div1Airport';
COMMENT ON COLUMN staging.vuelos.div1_airport_id IS 'BTS: Div1AirportID';
COMMENT ON COLUMN staging.vuelos.div1_airport_seq_id IS 'BTS: Div1AirportSeqID';
COMMENT ON COLUMN staging.vuelos.div1_wheels_on IS 'BTS: Div1WheelsOn';
COMMENT ON COLUMN staging.vuelos.div1_total_g_time IS 'BTS: Div1TotalGTime';
COMMENT ON COLUMN staging.vuelos.div1_longest_g_time IS 'BTS: Div1LongestGTime';
COMMENT ON COLUMN staging.vuelos.div1_wheels_off IS 'BTS: Div1WheelsOff';
COMMENT ON COLUMN staging.vuelos.div1_tail_num IS 'BTS: Div1TailNum';
COMMENT ON COLUMN staging.vuelos.div2_airport IS 'BTS: Div2Airport';
COMMENT ON COLUMN staging.vuelos.div2_airport_id IS 'BTS: Div2AirportID';
COMMENT ON COLUMN staging.vuelos.div2_airport_seq_id IS 'BTS: Div2AirportSeqID';
COMMENT ON COLUMN staging.vuelos.div2_wheels_on IS 'BTS: Div2WheelsOn';
COMMENT ON COLUMN staging.vuelos.div2_total_g_time IS 'BTS: Div2TotalGTime';
COMMENT ON COLUMN staging.vuelos.div2_longest_g_time IS 'BTS: Div2LongestGTime';
COMMENT ON COLUMN staging.vuelos.div2_wheels_off IS 'BTS: Div2WheelsOff';
COMMENT ON COLUMN staging.vuelos.div2_tail_num IS 'BTS: Div2TailNum';
COMMENT ON COLUMN staging.vuelos.div3_airport IS 'BTS: Div3Airport';
COMMENT ON COLUMN staging.vuelos.div3_airport_id IS 'BTS: Div3AirportID';
COMMENT ON COLUMN staging.vuelos.div3_airport_seq_id IS 'BTS: Div3AirportSeqID';
COMMENT ON COLUMN staging.vuelos.div3_wheels_on IS 'BTS: Div3WheelsOn';
COMMENT ON COLUMN staging.vuelos.div3_total_g_time IS 'BTS: Div3TotalGTime';
COMMENT ON COLUMN staging.vuelos.div3_longest_g_time IS 'BTS: Div3LongestGTime';
COMMENT ON COLUMN staging.vuelos.div3_wheels_off IS 'BTS: Div3WheelsOff';
COMMENT ON COLUMN staging.vuelos.div3_tail_num IS 'BTS: Div3TailNum';
COMMENT ON COLUMN staging.vuelos.div4_airport IS 'BTS: Div4Airport';
COMMENT ON COLUMN staging.vuelos.div4_airport_id IS 'BTS: Div4AirportID';
COMMENT ON COLUMN staging.vuelos.div4_airport_seq_id IS 'BTS: Div4AirportSeqID';
COMMENT ON COLUMN staging.vuelos.div4_wheels_on IS 'BTS: Div4WheelsOn';
COMMENT ON COLUMN staging.vuelos.div4_total_g_time IS 'BTS: Div4TotalGTime';
COMMENT ON COLUMN staging.vuelos.div4_longest_g_time IS 'BTS: Div4LongestGTime';
COMMENT ON COLUMN staging.vuelos.div4_wheels_off IS 'BTS: Div4WheelsOff';
COMMENT ON COLUMN staging.vuelos.div4_tail_num IS 'BTS: Div4TailNum';
COMMENT ON COLUMN staging.vuelos.div5_airport IS 'BTS: Div5Airport';
COMMENT ON COLUMN staging.vuelos.div5_airport_id IS 'BTS: Div5AirportID';
COMMENT ON COLUMN staging.vuelos.div5_airport_seq_id IS 'BTS: Div5AirportSeqID';
COMMENT ON COLUMN staging.vuelos.div5_wheels_on IS 'BTS: Div5WheelsOn';
COMMENT ON COLUMN staging.vuelos.div5_total_g_time IS 'BTS: Div5TotalGTime';
COMMENT ON COLUMN staging.vuelos.div5_longest_g_time IS 'BTS: Div5LongestGTime';
COMMENT ON COLUMN staging.vuelos.div5_wheels_off IS 'BTS: Div5WheelsOff';
COMMENT ON COLUMN staging.vuelos.div5_tail_num IS 'BTS: Div5TailNum';
