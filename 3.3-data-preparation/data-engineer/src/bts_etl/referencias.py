"""Datos de referencia: catálogos BTS originales, calendario federal y zonas IANA por aeropuerto.

Todo se genera con la biblioteca estándar y se carga en el esquema `ref` con COPY.
  * Catálogos: 2-bi-analyst/catalogos/raw (Get Lookup Table + T_MASTER_CORD) SIN filtrar; el SHA-256 de cada
    archivo se recalcula y debe coincidir con manifiesto_catalogos.json antes de cargar.
  * Calendario: reglas_calendario_festivos.csv del contrato DA v1.1 (fechas nominal y observada, OPM).
  * Zonas: (estado, offset estándar de Master Coordinate) -> zona IANA; la asignación se verifica en SQL contra
    el offset estándar de la zona en enero de 2011 y, empíricamente, con la coherencia de CRSElapsedTime.
"""
from datetime import date, datetime, timedelta
from pathlib import Path
import calendar
import csv
import hashlib
import io
import json
import re

VERSION_CALENDARIO = 'CAL-1.1'          # reglas del contrato DA v1.1
VERSION_ZONAS = 'ZONAS-1.0'
FUENTE_CALENDARIO = ('OPM Federal Holidays (https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/) '
                     '+ 5 U.S.C. 6103; reglas tabulares del contrato DA v1.1')

# ---------------------------------------------------------------- catálogos
def _sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def leer_texto(p):
    """Los catálogos BTS mezclan UTF-8 y Windows-1252 (p. ej. L_AIRPORT). Devuelve (texto, codificación)."""
    b = Path(p).read_bytes()
    try:
        return b.decode('utf-8-sig'), 'utf-8'
    except UnicodeDecodeError:
        return b.decode('cp1252'), 'cp1252'


def verificar_catalogos(dir_raw):
    dir_raw = Path(dir_raw)
    man_path = dir_raw / 'manifiesto_catalogos.json'
    man = json.loads(man_path.read_text(encoding='utf-8'))
    version = _sha(man_path)
    filas = []
    for a in man['archivos']:
        real = _sha(dir_raw / a['archivo'])
        filas.append({**a, 'sha256_real': real, 'verificado': real == a['sha256']})
    return man, version, filas


def parsear_tramo(descripcion):
    m = re.match(r'^(.*) \((\d{4}) - (\d{4})?\)\s*$', descripcion)
    if not m:
        return None
    return m.group(1).strip(), int(m.group(2)), (int(m.group(3)) if m.group(3) else None)


def fecha_bts(v):
    """'7/1/2007 12:00:00 AM' -> '2007-07-01'; vacío -> ''."""
    v = (v or '').strip()
    if not v:
        return ''
    return datetime.strptime(v.split(' ')[0], '%m/%d/%Y').date().isoformat()


def csv_catalogos(dir_raw, man, version, verif):
    """Devuelve dict nombre_tabla -> texto CSV listo para COPY (sin cabecera)."""
    dir_raw = Path(dir_raw)
    out = {k: io.StringIO() for k in ('catalogo_archivo', 'lookup', 'master_cord', 'carrier_tramo')}
    w = {k: csv.writer(v, lineterminator='\n') for k, v in out.items()}
    for a in verif:
        w['catalogo_archivo'].writerow([a['catalogo'], a['archivo'], a.get('url', ''), a['filas_datos'], a['bytes'],
                                        a['sha256'], 't' if a['verificado'] else 'f', man.get('fecha_descarga_utc', ''),
                                        version])
        texto, _ = leer_texto(dir_raw / a['archivo'])
        lector = csv.reader(io.StringIO(texto))
        cab = next(lector)
        if a['catalogo'] == 'T_MASTER_CORD':
            idx = {c: i for i, c in enumerate(cab)}
            for fila in lector:
                if not fila:
                    continue
                g = lambda c: fila[idx[c]]
                w['master_cord'].writerow([g('AIRPORT_SEQ_ID'), g('AIRPORT_ID'), g('AIRPORT'), g('DISPLAY_AIRPORT_NAME'),
                    g('DISPLAY_AIRPORT_CITY_NAME_FULL'), g('AIRPORT_WAC'), g('AIRPORT_COUNTRY_NAME'),
                    g('AIRPORT_COUNTRY_CODE_ISO'), g('AIRPORT_STATE_NAME'), g('AIRPORT_STATE_CODE'),
                    g('AIRPORT_STATE_FIPS'), g('CITY_MARKET_ID'), g('DISPLAY_CITY_MARKET_NAME_FULL'),
                    g('CITY_MARKET_WAC'), g('LATITUDE'), g('LONGITUDE'), g('UTC_LOCAL_TIME_VARIATION'),
                    fecha_bts(g('AIRPORT_START_DATE')), fecha_bts(g('AIRPORT_THRU_DATE')),
                    g('AIRPORT_IS_CLOSED'), g('AIRPORT_IS_LATEST')])
            continue
        if cab[:2] != ['Code', 'Description']:
            raise ValueError(f'{a["archivo"]}: cabecera inesperada {cab}')
        for i, fila in enumerate(lector, 1):
            if not fila:
                continue
            w['lookup'].writerow([a['catalogo'], i, fila[0], fila[1] if len(fila) > 1 else ''])
            if a['catalogo'] == 'L_CARRIER_HISTORY':
                t = parsear_tramo(fila[1])
                if t is None:
                    raise ValueError(f'L_CARRIER_HISTORY línea {i} no interpretable: {fila}')
                w['carrier_tramo'].writerow([fila[0], i, t[0], t[1], '' if t[2] is None else t[2]])
    return {k: v.getvalue() for k, v in out.items()}


# Convenciones del BI Analyst (2-bi-analyst/docs/03_kpis_y_variables.md §3).
CONVENCION_AEROLINEA = {
    'red_principal': ['AA', 'AS', 'CO', 'DL', 'HA', 'UA', 'US', 'VX'],
    'bajo_costo': ['B6', 'F9', 'FL', 'G4', 'NK', 'WN'],
    'regional': ['9E', 'EV', 'MQ', 'OH', 'OO', 'QX', 'XE', 'YV', 'YX'],
}
GRUPO_CORPORATIVO = {'CO': 'UA', 'US': 'AA', 'FL': 'WN', 'VX': 'AS'}


def csv_convencion_aerolinea():
    s = io.StringIO(); w = csv.writer(s, lineterminator='\n')
    for tipo, cods in CONVENCION_AEROLINEA.items():
        for c in cods:
            w.writerow([c, tipo, GRUPO_CORPORATIVO.get(c, c), 'BI Analyst, docs/03_kpis_y_variables.md §3 (convención)'])
    return s.getvalue()


# ---------------------------------------------------------------- calendario federal
_ORD = {'primer': 1, 'segundo': 2, 'tercer': 3, 'cuarto': 4}
_MES = {'enero': 1, 'febrero': 2, 'mayo': 5, 'septiembre': 9, 'octubre': 10, 'noviembre': 11}
_DIA = {'lunes': 0, 'jueves': 3}


def fecha_nominal(regla, anio):
    if re.fullmatch(r'\d{2}-\d{2}', regla):
        return date(anio, int(regla[:2]), int(regla[3:]))
    partes = regla.split('_')                          # p. ej. tercer_lunes_enero / ultimo_lunes_mayo
    ordinal, dia, mes = partes[0], _DIA[partes[1]], _MES[partes[2]]
    if ordinal == 'ultimo':
        d = date(anio, mes, calendar.monthrange(anio, mes)[1])
        return d - timedelta(days=(d.weekday() - dia) % 7)
    d = date(anio, mes, 1)
    d += timedelta(days=(dia - d.weekday()) % 7)
    return d + timedelta(weeks=_ORD[ordinal] - 1)


def fecha_observada(nominal, regla):
    if regla == 'misma_fecha':
        return nominal
    if regla == 'sabado_viernes_anterior_domingo_lunes_siguiente':
        if nominal.weekday() == 5:
            return nominal - timedelta(days=1)
        if nominal.weekday() == 6:
            return nominal + timedelta(days=1)
        return nominal
    raise ValueError(f'Regla de observancia desconocida: {regla}')


def eventos_festivos(reglas_csv):
    eventos = []
    with open(reglas_csv, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            for anio in range(int(r['anio_inicio_en_proyecto']), int(r['anio_fin_en_proyecto']) + 1):
                n = fecha_nominal(r['regla_fecha_nominal'], anio)
                eventos.append({'evento': r['evento'], 'anio_nominal': anio, 'fecha_nominal': n,
                                'fecha_observada': fecha_observada(n, r['regla_observancia']),
                                'regla_nominal': r['regla_fecha_nominal'], 'regla_observancia': r['regla_observancia']})
    return eventos


def calendario(eventos, inicio=date(2010, 12, 1), fin=date(2022, 1, 31),
               cobertura=(date(2011, 1, 1), date(2021, 12, 31))):
    """Una fila por fecha. Las banderas de festivo son NULL fuera de la cobertura validada (contrato 08)."""
    obs, nom = {}, {}
    for e in eventos:
        obs.setdefault(e['fecha_observada'], []).append(e['evento'])
        nom.setdefault(e['fecha_nominal'], []).append(e['evento'])
    filas, d = [], inicio
    while d <= fin:
        iso = d.isocalendar()
        cub = cobertura[0] <= d <= cobertura[1]
        filas.append({'fecha': d, 'anio': d.year, 'trimestre': 1 + (d.month - 1) // 3, 'mes': d.month, 'dia_mes': d.day,
                      'dia_semana_iso': iso[2], 'semana_iso': iso[1], 'anio_iso': iso[0], 'es_fin_de_semana': iso[2] >= 6,
                      'es_festivo_nominal': (d in nom) if cub else None,
                      'es_festivo_observado': (d in obs) if cub else None,
                      'nombre_festivo': '; '.join(sorted(obs[d])) if d in obs else None,
                      'nombre_festivo_nominal': '; '.join(sorted(nom[d])) if d in nom else None,
                      'cobertura_validada': cub})
        d += timedelta(days=1)
    return filas


def _b(v):
    return '' if v is None else ('t' if v else 'f')


def csv_calendario(eventos, filas):
    e = io.StringIO(); we = csv.writer(e, lineterminator='\n')
    for x in eventos:
        we.writerow([x['evento'], x['anio_nominal'], x['fecha_nominal'], x['fecha_observada'], x['regla_nominal'],
                     x['regla_observancia'], FUENTE_CALENDARIO, VERSION_CALENDARIO])
    c = io.StringIO(); wc = csv.writer(c, lineterminator='\n')
    for x in filas:
        wc.writerow([x['fecha'], x['anio'], x['trimestre'], x['mes'], x['dia_mes'], x['dia_semana_iso'], x['semana_iso'],
                     x['anio_iso'], _b(x['es_fin_de_semana']), _b(x['es_festivo_nominal']), _b(x['es_festivo_observado']),
                     x['nombre_festivo'] or '', x['nombre_festivo_nominal'] or '', _b(x['cobertura_validada']),
                     VERSION_CALENDARIO])
    return e.getvalue(), c.getvalue()


# ---------------------------------------------------------------- zonas horarias
# Reglas (estado, offset estándar ±HHMM) -> zona IANA. Entre 2011 y 2021 todas las zonas de EE. UU. continental,
# Alaska y Hawái siguen las reglas federales de DST vigentes desde 2007 (o no observan DST: AZ, HI, territorios).
ZONA_POR_OFFSET = {
    '-0500': 'America/New_York', '-0600': 'America/Chicago', '-0700': 'America/Denver',
    '-0800': 'America/Los_Angeles', '-0900': 'America/Anchorage', '-1000': 'Pacific/Honolulu',
    '-0400': 'America/Puerto_Rico', '+1000': 'Pacific/Guam', '-1100': 'Pacific/Pago_Pago',
}
ZONA_POR_ESTADO_OFFSET = {
    ('AZ', '-0700'): 'America/Phoenix',            # Arizona no observa DST (salvo Nación Navajo)
    ('IN', '-0500'): 'America/Indiana/Indianapolis',
    ('KY', '-0500'): 'America/Kentucky/Louisville',
    ('MI', '-0500'): 'America/Detroit',
    ('ID', '-0700'): 'America/Boise',
    ('AK', '-1000'): 'America/Adak',               # Aleutianas occidentales (HST con DST)
    ('VI', '-0400'): 'America/St_Thomas',
    ('ND', '-0600'): 'America/Chicago',
}
ZONA_POR_CODIGO = {'SPN': 'Pacific/Saipan', 'GUM': 'Pacific/Guam', 'PPG': 'Pacific/Pago_Pago',
                   'ROP': 'Pacific/Saipan', 'TIQ': 'Pacific/Saipan'}


def asignar_zona(codigo, estado, offset):
    if codigo in ZONA_POR_CODIGO:
        return ZONA_POR_CODIGO[codigo], 'codigo_territorio'
    if (estado, offset) in ZONA_POR_ESTADO_OFFSET:
        return ZONA_POR_ESTADO_OFFSET[(estado, offset)], 'estado+offset'
    if offset in ZONA_POR_OFFSET:
        return ZONA_POR_OFFSET[offset], 'offset'
    return None, 'sin_regla'
