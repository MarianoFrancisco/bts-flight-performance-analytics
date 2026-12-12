"""Generador de CSV sintéticos con el contrato BTS (110 campos). Ningún dato real."""
from pathlib import Path
import csv
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'src'))
from bts_etl.esquema import COLUMNAS, CABECERA_ESPERADA  # noqa: E402

NOMBRE = 'On_Time_Reporting_Carrier_On_Time_Performance_(1987_present)_{a}_{m}.csv'


def vuelo(**cambios):
    """Vuelo regular válido del 2011-01-03 (lunes). `cambios` sobrescribe columnas."""
    f = {c: '' for c in COLUMNAS}
    f.update({
        'Year': '2011', 'Quarter': '1', 'Month': '1', 'DayofMonth': '3', 'DayOfWeek': '1',
        'FlightDate': '2011-01-03', 'Reporting_Airline': 'AA', 'DOT_ID_Reporting_Airline': '19805',
        'IATA_CODE_Reporting_Airline': 'AA', 'Tail_Number': 'N329AA', 'Flight_Number_Reporting_Airline': '1',
        'OriginAirportID': '12478', 'OriginAirportSeqID': '1247801', 'OriginCityMarketID': '31703',
        'Origin': 'JFK', 'OriginCityName': 'New York, NY', 'OriginState': 'NY', 'OriginStateFips': '36',
        'OriginStateName': 'New York', 'OriginWac': '22', 'DestAirportID': '12892',
        'DestAirportSeqID': '1289201', 'DestCityMarketID': '32575', 'Dest': 'LAX',
        'DestCityName': 'Los Angeles, CA', 'DestState': 'CA', 'DestStateFips': '06',
        'DestStateName': 'California', 'DestWac': '91', 'CRSDepTime': '0910', 'DepTime': '0906',
        'DepDelay': '-4.00', 'DepDelayMinutes': '0.00', 'DepDel15': '0.00', 'DepartureDelayGroups': '-1',
        'DepTimeBlk': '0900-0959', 'TaxiOut': '16.00', 'WheelsOff': '0922', 'WheelsOn': '1156',
        'TaxiIn': '13.00', 'CRSArrTime': '1235', 'ArrTime': '1209', 'ArrDelay': '-26.00',
        'ArrDelayMinutes': '0.00', 'ArrDel15': '0.00', 'ArrivalDelayGroups': '-2', 'ArrTimeBlk': '1200-1259',
        'Cancelled': '0.00', 'Diverted': '0.00', 'CRSElapsedTime': '385.00', 'ActualElapsedTime': '363.00',
        'AirTime': '334.00', 'Flights': '1.00', 'Distance': '2475.00', 'DistanceGroup': '10',
        'DivAirportLandings': '0',
    })
    f.update(cambios)
    return [f[c] for c in COLUMNAS] + ['']


def cancelado(**c):
    base = dict(Cancelled='1.00', CancellationCode='B', DepTime='', DepDelay='', DepDelayMinutes='',
                DepDel15='', DepartureDelayGroups='', TaxiOut='', WheelsOff='', WheelsOn='', TaxiIn='',
                ArrTime='', ArrDelay='', ArrDelayMinutes='', ArrDel15='', ArrivalDelayGroups='',
                ActualElapsedTime='', AirTime='')
    base.update(c)
    return vuelo(**base)


def desviado(**c):
    base = dict(Diverted='1.00', ArrTime='', ArrDelay='', ArrDelayMinutes='', ArrDel15='',
                ArrivalDelayGroups='', ActualElapsedTime='', AirTime='', WheelsOn='', TaxiIn='',
                DivAirportLandings='1', DivReachedDest='1.00', DivActualElapsedTime='420.00',
                DivArrDelay='35.00', DivDistance='0.00', Div1Airport='ONT', Div1AirportID='13891')
    base.update(c)
    return vuelo(**base)


def escribir_csv(directorio, filas, anio=2011, mes=1, cabecera=None):
    ruta = Path(directorio) / NOMBRE.format(a=anio, m=mes)
    with open(ruta, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')
        w.writerow(cabecera if cabecera is not None else CABECERA_ESPERADA)
        w.writerows(filas)
    return ruta
