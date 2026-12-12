"""Semántica de los campos de BTS y contrato del diagnóstico."""

from html.parser import HTMLParser
from pathlib import Path
import re

KEY_FIELDS = ('FlightDate', 'Reporting_Airline', 'Flight_Number_Reporting_Airline',
              'OriginAirportID', 'DestAirportID', 'CRSDepTime')
FLAGS = {'Cancelled', 'Diverted', 'DepDel15', 'ArrDel15', 'DivReachedDest'}
HOURS = {'CRSDepTime', 'DepTime', 'WheelsOff', 'WheelsOn', 'CRSArrTime',
         'ArrTime', 'FirstDepTime'} | {
    f'Div{i}{s}' for i in range(1, 6) for s in ('WheelsOn', 'WheelsOff')}
TEXT = {'Reporting_Airline', 'IATA_CODE_Reporting_Airline', 'Tail_Number',
        'Origin', 'OriginCityName', 'OriginState', 'OriginStateFips',
        'OriginStateName', 'Dest', 'DestCityName', 'DestState', 'DestStateFips',
        'DestStateName', 'DepTimeBlk', 'ArrTimeBlk', 'CancellationCode'} | {
    f'Div{i}{s}' for i in range(1, 6) for s in ('Airport', 'TailNum')}
SIGNED = {'DepDelay', 'ArrDelay', 'DivArrDelay'}
MINUTES = {'DepDelay', 'DepDelayMinutes', 'TaxiOut', 'TaxiIn', 'ArrDelay',
           'ArrDelayMinutes', 'CRSElapsedTime', 'ActualElapsedTime', 'AirTime',
           'CarrierDelay', 'WeatherDelay', 'NASDelay', 'SecurityDelay',
           'LateAircraftDelay', 'TotalAddGTime', 'LongestAddGTime',
           'DivActualElapsedTime', 'DivArrDelay'} | {
    f'Div{i}{s}' for i in range(1, 6) for s in ('TotalGTime', 'LongestGTime')}
MEASURES = MINUTES | {'Distance', 'DivDistance'}
SPANISH = {
    'Year': 'Año de la operación.',
    'Quarter': 'Trimestre calendario, de 1 a 4.',
    'Month': 'Mes calendario, de 1 a 12.',
    'DayofMonth': 'Día del mes.',
    'DayOfWeek': 'Día de la semana; su correspondencia se contrasta con la fecha.',
    'FlightDate': 'Fecha del vuelo.',
    'Reporting_Airline': 'Código único de la aerolínea informante; permite diferenciar reutilizaciones históricas mediante sufijos.',
    'DOT_ID_Reporting_Airline': 'Identificador DOT de la aerolínea que informa bajo un mismo certificado.',
    'IATA_CODE_Reporting_Airline': 'Código IATA de la aerolínea; puede reutilizarse a lo largo del tiempo.',
    'Tail_Number': 'Matrícula de la aeronave.',
    'Flight_Number_Reporting_Airline': 'Número de vuelo informado por la aerolínea; no es único por sí solo.',
    'CRSDepTime': 'Hora local programada de salida.',
    'DepTime': 'Hora local real de salida.',
    'DepDelay': 'Diferencia entre salida real y programada; conserva valores negativos para salidas anticipadas.',
    'DepDelayMinutes': 'Demora de salida; las salidas anticipadas se representan con cero.',
    'DepDel15': 'Indicador de demora de salida de 15 minutos o más.',
    'DepartureDelayGroups': 'Grupo de demora de salida en intervalos de 15 minutos, con grupos extremos.',
    'DepTimeBlk': 'Bloque horario de la salida programada.',
    'TaxiOut': 'Tiempo de rodaje de salida.',
    'WheelsOff': 'Hora local de despegue.',
    'WheelsOn': 'Hora local de aterrizaje.',
    'TaxiIn': 'Tiempo de rodaje de llegada.',
    'CRSArrTime': 'Hora local programada de llegada.',
    'ArrTime': 'Hora local real de llegada.',
    'ArrDelay': 'Diferencia entre llegada real y programada; conserva valores negativos para llegadas anticipadas.',
    'ArrDelayMinutes': 'Demora de llegada; las llegadas anticipadas se representan con cero.',
    'ArrDel15': 'Indicador de demora de llegada de 15 minutos o más.',
    'ArrivalDelayGroups': 'Grupo de demora de llegada en intervalos de 15 minutos, con grupos extremos.',
    'ArrTimeBlk': 'Bloque horario de la llegada programada.',
    'Cancelled': 'Indicador de vuelo cancelado.',
    'CancellationCode': 'Código del motivo de cancelación; las etiquetas requieren un catálogo de referencia.',
    'Diverted': 'Indicador de vuelo desviado.',
    'CRSElapsedTime': 'Duración programada del vuelo.',
    'ActualElapsedTime': 'Duración real del vuelo; el README señala su ausencia en vuelos desviados.',
    'AirTime': 'Tiempo en vuelo.',
    'Flights': 'Número de vuelos representados por el registro.',
    'Distance': 'Distancia entre los aeropuertos de origen y destino.',
    'DistanceGroup': 'Grupo de distancia del segmento en intervalos de 250 millas.',
    'CarrierDelay': 'Minutos de demora atribuidos a la aerolínea.',
    'WeatherDelay': 'Minutos de demora atribuidos al clima; no constituye una observación meteorológica externa.',
    'NASDelay': 'Minutos de demora atribuidos al sistema nacional del espacio aéreo.',
    'SecurityDelay': 'Minutos de demora atribuidos a seguridad.',
    'LateAircraftDelay': 'Minutos de demora atribuidos a la llegada tardía de la aeronave.',
    'FirstDepTime': 'Primera hora de salida de puerta en el aeropuerto de origen.',
    'TotalAddGTime': 'Tiempo total adicional fuera de puerta en retornos a puerta o vuelos cancelados.',
    'LongestAddGTime': 'Mayor tiempo adicional fuera de puerta en retornos a puerta o vuelos cancelados.',
    'DivAirportLandings': 'Número de aterrizajes en aeropuertos de desvío.',
    'DivReachedDest': 'Indicador de llegada al destino programado después de un desvío.',
    'DivActualElapsedTime': 'Duración del vuelo desviado que alcanza el destino programado.',
    'DivArrDelay': 'Diferencia entre llegada programada y real del vuelo desviado que alcanza el destino.',
    'DivDistance': 'Distancia entre el destino programado y el aeropuerto final de desvío; cero si se alcanza el destino programado.',
}
for prefix, label in [('Origin', 'origen'), ('Dest', 'destino')]:
    for suffix, description in {
        'AirportID': f'Identificador DOT del aeropuerto de {label}, adecuado para seguimiento entre años.',
        'AirportSeqID': f'Identificador de la versión temporal de los atributos del aeropuerto de {label}.',
        'CityMarketID': f'Identificador del mercado urbano del aeropuerto de {label}.',
        '': f'Código del aeropuerto de {label}.',
        'CityName': f'Nombre de la ciudad del aeropuerto de {label}.',
        'State': f'Código del estado del aeropuerto de {label}.',
        'StateFips': f'Código FIPS del estado de {label}; se conserva como texto para mantener ceros iniciales.',
        'StateName': f'Nombre del estado del aeropuerto de {label}.',
        'Wac': f'Código de área mundial del aeropuerto de {label}.',
    }.items():
        SPANISH[prefix + suffix] = description
for i in range(1, 6):
    for suffix, description in {
        'Airport': 'Código del aeropuerto', 'AirportID': 'Identificador DOT del aeropuerto',
        'AirportSeqID': 'Identificador temporal del aeropuerto',
        'WheelsOn': 'Hora local de aterrizaje', 'TotalGTime': 'Tiempo total en tierra',
        'LongestGTime': 'Mayor tiempo en tierra', 'WheelsOff': 'Hora local de despegue',
        'TailNum': 'Matrícula de la aeronave',
    }.items():
        SPANISH[f'Div{i}{suffix}'] = f'{description} en la escala de desvío {i}.'


class ReadmeParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.cells = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() == 'tr':
            self.cells = []
        if tag.lower() == 'td':
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == 'td' and self.cell is not None:
            self.cells.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        if tag.lower() == 'tr' and len(self.cells) == 2:
            self.rows.append(tuple(self.cells))


def read_definitions(path):
    parser = ReadmeParser()
    parser.feed(Path(path).read_text(encoding='utf-8-sig'))
    return dict(parser.rows)


def category(name):
    if not name:
        return 'Columna técnica sin nombre'
    if name in ('Year', 'Quarter', 'Month', 'DayofMonth', 'DayOfWeek', 'FlightDate'):
        return 'Tiempo'
    if name.startswith(('Reporting', 'DOT_', 'IATA_', 'Tail_', 'Flight_Number')):
        return 'Aerolínea y vuelo'
    if name.startswith(('Origin', 'Dest')) and not name.startswith('Departure'):
        return 'Origen y destino'
    if name.startswith('Div') and name != 'Diverted':
        return 'Detalle de desvíos'
    if name in {'Cancelled', 'CancellationCode', 'Diverted'}:
        return 'Cancelaciones y desvíos'
    if name in {'FirstDepTime', 'TotalAddGTime', 'LongestAddGTime'}:
        return 'Retorno a puerta'
    if name in {'CarrierDelay', 'WeatherDelay', 'NASDelay', 'SecurityDelay', 'LateAircraftDelay'}:
        return 'Causas de demora'
    if name in {'Flights', 'Distance', 'DistanceGroup', 'CRSElapsedTime', 'ActualElapsedTime', 'AirTime'}:
        return 'Resumen del vuelo'
    return 'Desempeño de salida y llegada'


def logical_type(name):
    if name == 'FlightDate':
        return 'Fecha'
    if name in HOURS:
        return 'Texto HHMM local'
    if name in FLAGS:
        return 'Indicador 0/1'
    if name in TEXT or not name:
        return 'Texto'
    if name in MEASURES or name == 'Flights':
        return 'Decimal'
    return 'Entero / identificador'


def unit(name):
    if name in MINUTES:
        return 'minutos'
    if name in {'Distance', 'DivDistance'}:
        return 'millas'
    if name in HOURS:
        return 'hora local HHMM, sin zona ni fecha completa'
    return 'no corresponde'


def null_policy(name):
    if name in KEY_FIELDS:
        return 'Campo de la clave candidata; faltantes sujetos a revisión, sin imputación automática.'
    if name == 'CancellationCode':
        return 'Ausencia esperable sin cancelación; con cancelación requiere revisión.'
    if name.startswith('Div') and name not in {'Diverted', 'DivAirportLandings'}:
        return 'Aplicación condicionada al desvío y a la escala; no se exige completitud global.'
    if name in {'ArrDelay', 'ActualElapsedTime'}:
        return 'Ausencia contextual en cancelaciones/desvíos; se evalúa por estado del vuelo.'
    if name in {'CarrierDelay', 'WeatherDelay', 'NASDelay', 'SecurityDelay', 'LateAircraftDelay'}:
        return 'Se informa ausencia por contexto; la condición de reporte requiere validación de la fuente.'
    if name in {'FirstDepTime', 'TotalAddGTime', 'LongestAddGTime'}:
        return 'Aplicación condicionada a retorno a puerta u operación excepcional.'
    if name in {'Cancelled', 'Diverted'}:
        return 'Estado necesario para interpretar ausencias; cualquier faltante requiere revisión.'
    return 'Se cuantifica por archivo y estado; no se sustituye por cero ni se elimina automáticamente.'


def available_when(name):
    if name.startswith('CRS') or name in {'Year', 'Quarter', 'Month', 'DayofMonth', 'DayOfWeek',
            'FlightDate', 'Reporting_Airline', 'DOT_ID_Reporting_Airline', 'IATA_CODE_Reporting_Airline',
            'Flight_Number_Reporting_Airline', 'Distance', 'DistanceGroup'} or name.startswith(('Origin', 'Dest')):
        return 'Planificación o referencia; disponibilidad histórica exacta pendiente de confirmación.'
    return 'Operación, cierre del vuelo o reporte posterior; no se presupone disponible antes de la salida.'


def objectives(name):
    c = category(name)
    if c == 'Tiempo':
        return 'O1, O2, O3, O4'
    if c == 'Aerolínea y vuelo':
        return 'O1, O4; trazabilidad'
    if c == 'Origen y destino':
        return 'O2, O4'
    if c in {'Cancelaciones y desvíos', 'Detalle de desvíos'}:
        return 'O4; denominadores de O1 y O2'
    if c == 'Desempeño de salida y llegada':
        return 'O1, O2, O3'
    return 'Contexto y controles; utilidad final sujeta al análisis del equipo'
