"""Contrato físico de los CSV BTS y tipificación técnica SIN PÉRDIDA para staging.

Las clases de campo replican las del Data Administrator (data_administrator/scripts/catalogo.py)
para que los controles Q01–Q15 sean comparables. La tipificación aquí NO es una regla de negocio:
solo cambia la representación cuando el valor se conserva exactamente (p. ej. "1.00" -> 1).
Si un valor no puede representarse sin pérdida, la fila se rechaza técnicamente y queda registrada.
"""
from datetime import date
from decimal import Decimal, InvalidOperation
import re

# Cabecera física observada en los 132 archivos (diagnóstico inicial: un único hash de cabecera).
COLUMNAS = [
    'Year', 'Quarter', 'Month', 'DayofMonth', 'DayOfWeek', 'FlightDate', 'Reporting_Airline',
    'DOT_ID_Reporting_Airline', 'IATA_CODE_Reporting_Airline', 'Tail_Number',
    'Flight_Number_Reporting_Airline', 'OriginAirportID', 'OriginAirportSeqID', 'OriginCityMarketID',
    'Origin', 'OriginCityName', 'OriginState', 'OriginStateFips', 'OriginStateName', 'OriginWac',
    'DestAirportID', 'DestAirportSeqID', 'DestCityMarketID', 'Dest', 'DestCityName', 'DestState',
    'DestStateFips', 'DestStateName', 'DestWac', 'CRSDepTime', 'DepTime', 'DepDelay',
    'DepDelayMinutes', 'DepDel15', 'DepartureDelayGroups', 'DepTimeBlk', 'TaxiOut', 'WheelsOff',
    'WheelsOn', 'TaxiIn', 'CRSArrTime', 'ArrTime', 'ArrDelay', 'ArrDelayMinutes', 'ArrDel15',
    'ArrivalDelayGroups', 'ArrTimeBlk', 'Cancelled', 'CancellationCode', 'Diverted',
    'CRSElapsedTime', 'ActualElapsedTime', 'AirTime', 'Flights', 'Distance', 'DistanceGroup',
    'CarrierDelay', 'WeatherDelay', 'NASDelay', 'SecurityDelay', 'LateAircraftDelay',
    'FirstDepTime', 'TotalAddGTime', 'LongestAddGTime', 'DivAirportLandings', 'DivReachedDest',
    'DivActualElapsedTime', 'DivArrDelay', 'DivDistance',
] + [f'Div{i}{s}' for i in range(1, 6) for s in (
    'Airport', 'AirportID', 'AirportSeqID', 'WheelsOn', 'TotalGTime', 'LongestGTime', 'WheelsOff', 'TailNum')]
COLUMNA_SIN_NOMBRE = ''            # columna física 110 (coma final)
CABECERA_ESPERADA = COLUMNAS + [COLUMNA_SIN_NOMBRE]
assert len(COLUMNAS) == 109 and len(set(COLUMNAS)) == 109

# --- Clases de campo (alineadas con catalogo.py del DA) ---
FLAGS = {'Cancelled', 'Diverted', 'DepDel15', 'ArrDel15', 'DivReachedDest'}
HORAS = {'CRSDepTime', 'DepTime', 'WheelsOff', 'WheelsOn', 'CRSArrTime', 'ArrTime', 'FirstDepTime'} | {
    f'Div{i}{s}' for i in range(1, 6) for s in ('WheelsOn', 'WheelsOff')}
TEXTO = {'Reporting_Airline', 'IATA_CODE_Reporting_Airline', 'Tail_Number', 'Origin', 'OriginCityName',
         'OriginState', 'OriginStateFips', 'OriginStateName', 'Dest', 'DestCityName', 'DestState',
         'DestStateFips', 'DestStateName', 'DepTimeBlk', 'ArrTimeBlk', 'CancellationCode',
         # Número de vuelo: se conserva como texto para no alterar su representación (DA §6).
         'Flight_Number_Reporting_Airline'} | {
    f'Div{i}{s}' for i in range(1, 6) for s in ('Airport', 'TailNum')}
CON_SIGNO = {'DepDelay', 'ArrDelay', 'DivArrDelay'}
MINUTOS = {'DepDelay', 'DepDelayMinutes', 'TaxiOut', 'TaxiIn', 'ArrDelay', 'ArrDelayMinutes',
           'CRSElapsedTime', 'ActualElapsedTime', 'AirTime', 'CarrierDelay', 'WeatherDelay',
           'NASDelay', 'SecurityDelay', 'LateAircraftDelay', 'TotalAddGTime', 'LongestAddGTime',
           'DivActualElapsedTime', 'DivArrDelay'} | {
    f'Div{i}{s}' for i in range(1, 6) for s in ('TotalGTime', 'LongestGTime')}
MEDIDAS = MINUTOS | {'Distance', 'DivDistance', 'Flights'}
FECHA = {'FlightDate'}
ENTEROS = set(COLUMNAS) - FLAGS - HORAS - TEXTO - MEDIDAS - FECHA   # identificadores y grupos
CAUSAS = ['CarrierDelay', 'WeatherDelay', 'NASDelay', 'SecurityDelay', 'LateAircraftDelay']

# --- Tipos PostgreSQL de staging (técnicos, sin pérdida) ---
def tipo_sql(col):
    if col in FECHA:
        return 'date'
    if col in HORAS:
        return 'char(4)'          # HHMM local original; 2400 se conserva tal cual
    if col in TEXTO:
        return 'text'
    if col in FLAGS:
        return 'smallint'
    if col in MEDIDAS:
        return 'numeric(9,2)'
    if col in {'DOT_ID_Reporting_Airline'} or col.endswith(('AirportID', 'AirportSeqID', 'CityMarketID')):
        return 'integer'
    return 'smallint'             # Year, Quarter, Month, Day*, Wac, grupos, DivAirportLandings


def nombre_sql(col):
    """Nombre de columna en PostgreSQL: snake_case en minúsculas, trazable al original."""
    s = re.sub(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', '_', col).lower()
    return s.replace('__', '_')


COLUMNAS_SQL = [nombre_sql(c) for c in COLUMNAS]
assert len(set(COLUMNAS_SQL)) == 109, 'nombres SQL ambiguos'
TECNICAS_STAGING = ['periodo', 'registro_ordinal', 'huella_fila']   # + col_110_sin_nombre al final


class ValorNoRepresentable(ValueError):
    """El valor no puede pasar al tipo de staging sin perder información."""


_ENTERO = re.compile(r'^[+-]?\d+$')
_DECIMAL = re.compile(r'^[+-]?\d+(?:\.\d+)?$')
_FECHA = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _a_entero(v, lim):
    if _ENTERO.match(v):
        n = int(v)
    elif v.endswith('.00') and _ENTERO.match(v[:-3]):      # camino rápido: "1.00"
        n = int(v[:-3])
    else:
        try:
            d = Decimal(v)
        except InvalidOperation:
            raise ValorNoRepresentable(v)
        if d != d.to_integral_value():
            raise ValorNoRepresentable(v)
        n = int(d)
    if not -lim <= n <= lim:
        raise ValorNoRepresentable(v)
    return str(n)


def normalizar(col, v):
    """Devuelve el texto que COPY cargará sin pérdida, o '' (NULL). Lanza ValorNoRepresentable."""
    if v == '':
        return ''
    t = tipo_sql(col)
    if t == 'text':
        return v
    if t == 'char(4)':
        if len(v) != 4:
            raise ValorNoRepresentable(v)
        return v
    if t == 'date':
        # Formato AAAA-MM-DD y fecha calendario real (2011-02-30 se rechaza aquí, no en el COPY).
        if not _FECHA.match(v):
            raise ValorNoRepresentable(v)
        try:
            date.fromisoformat(v)
        except ValueError:
            raise ValorNoRepresentable(v)
        return v
    if t == 'smallint':
        return _a_entero(v, 32767)
    if t == 'integer':
        return _a_entero(v, 2147483647)
    # numeric(9,2): hasta 7 dígitos enteros y 2 decimales, conservando el texto original
    if not _DECIMAL.match(v):
        raise ValorNoRepresentable(v)
    ent, _, dec = v.lstrip('+-').partition('.')
    if len(dec) > 2 or len(ent.lstrip('0')) > 7:
        raise ValorNoRepresentable(v)
    return v
