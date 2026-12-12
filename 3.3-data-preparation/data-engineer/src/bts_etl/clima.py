"""Piloto de enriquecimiento meteorológico con NOAA (biblioteca estándar; datos abiertos y gratuitos).

Fuentes oficiales (NOAA NCEI):
  * isd-history.csv  https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv  (catálogo de estaciones ISD)
  * Global Hourly    https://noaa-global-hourly-pds.s3.amazonaws.com/<año>/<USAF><WBAN>.csv  (NOAA Open Data
    Dissemination en AWS; un archivo por estación y año, ~7 MB para un aeropuerto grande)
Alcance deliberadamente acotado: correspondencia aeropuerto-estación para TODOS los aeropuertos observados y
descarga solo de un piloto (N aeropuertos con más salidas, un año). La cobertura completa (≈ 380 aeropuertos ×
11 años ≈ 30 GB) queda documentada como trabajo pendiente; no se descarga indiscriminadamente.
"""
from datetime import date, datetime, timezone
from pathlib import Path
import csv
import hashlib
import io
import json
import math
import time
import urllib.request

from .bd import psql, consultar, copiar_desde

URL_HISTORIA = 'https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv'
URL_HORARIO = 'https://noaa-global-hourly-pds.s3.amazonaws.com/{anio}/{estacion}.csv'
AGENTE = 'bts-etl-academico/1.0'
CALIDAD_OK = set('014569ACIMPRU')


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def descargar(url, destino):
    destino = Path(destino)
    if destino.exists():
        return destino.read_bytes(), False
    req = urllib.request.Request(url, headers={'User-Agent': AGENTE})
    with urllib.request.urlopen(req, timeout=300) as r:
        datos = r.read()
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(destino.suffix + '.tmp')
    tmp.write_bytes(datos); tmp.replace(destino)
    return datos, True


def _f(s):
    return datetime.strptime(s, '%Y%m%d').date() if s and s.strip() else None


def haversine_km(la1, lo1, la2, lo2):
    p1, p2 = math.radians(la1), math.radians(la2)
    dp, dl = p2 - p1, math.radians(lo2 - lo1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def icao_candidatos(codigo, estado):
    c = {'K' + codigo}
    if estado == 'AK':
        c |= {'PA' + codigo[-2:], 'PA' + codigo, 'PF' + codigo, 'PO' + codigo, 'PP' + codigo}
    if estado == 'HI':
        c |= {'PH' + codigo[-2:], 'PH' + codigo}
    if estado == 'PR':
        c |= {'TJ' + codigo[-2:], 'TJ' + codigo}
    if estado == 'VI':
        c |= {'TI' + codigo[-2:], 'TI' + codigo}
    c |= {'PGUM'} if codigo == 'GUM' else set()
    c |= {'PGSN'} if codigo == 'SPN' else set()
    c |= {'NSTU'} if codigo == 'PPG' else set()
    return c


def mapear(estaciones, aeropuertos, radio_km=15.0):
    por_icao = {}
    for e in estaciones:
        if e['icao']:
            por_icao.setdefault(e['icao'], []).append(e)
    out = []
    for a in aeropuertos:
        mejor = None
        for icao in icao_candidatos(a['codigo'], a['estado']):
            for e in por_icao.get(icao, []):
                if e['lat'] is None or a['lat'] is None:
                    continue
                d = haversine_km(a['lat'], a['lon'], e['lat'], e['lon'])
                cubre = bool(e['inicio'] and e['fin'] and e['inicio'] <= date(2011, 1, 1) and e['fin'] >= date(2021, 12, 31))
                clave = (not cubre, d)
                if d <= radio_km and (mejor is None or clave < mejor[0]):
                    mejor = (clave, e, d, cubre)
        if mejor:
            out.append({'airport_id': a['airport_id'], 'codigo': a['codigo'], 'estacion_id': mejor[1]['estacion_id'],
                        'metodo': 'icao_y_distancia', 'distancia_km': round(mejor[2], 2), 'cubre': mejor[3]})
        else:
            out.append({'airport_id': a['airport_id'], 'codigo': a['codigo'], 'estacion_id': None,
                        'metodo': 'sin_estacion', 'distancia_km': None, 'cubre': False})
    return out


def leer_historia(datos):
    est = []
    for r in csv.DictReader(io.StringIO(datos.decode('utf-8', errors='replace'))):
        try:
            lat, lon = float(r['LAT']), float(r['LON'])
        except ValueError:
            lat = lon = None
        est.append({'estacion_id': r['USAF'] + r['WBAN'], 'usaf': r['USAF'], 'wban': r['WBAN'], 'nombre': r['STATION NAME'],
                    'pais': r['CTRY'], 'estado': r['STATE'], 'icao': r['ICAO'].strip(), 'lat': lat, 'lon': lon,
                    'elev': r['ELEV(M)'], 'inicio': _f(r['BEGIN']), 'fin': _f(r['END'])})
    return est


def _num(campo, i, faltante, escala=1.0, calidad_i=None):
    partes = (campo or '').split(',')
    if len(partes) <= i or not partes[i]:
        return None
    if calidad_i is not None and (len(partes) <= calidad_i or partes[calidad_i] not in CALIDAD_OK):
        return None
    try:
        v = int(partes[i])
    except ValueError:
        return None
    if abs(v) == faltante:
        return None
    return round(v / escala, 1) if escala != 1.0 else v


def parsear_horario(datos, archivo, desde, hasta):
    """METAR/SPECI entre desde y hasta (fechas UTC, inclusive) -> filas para clima.observacion."""
    filas = []
    for r in csv.DictReader(io.StringIO(datos.decode('utf-8', errors='replace'))):
        tipo = r['REPORT_TYPE'].strip()
        if tipo not in ('FM-15', 'FM-16'):
            continue
        ts = datetime.strptime(r['DATE'], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc)
        if not (desde <= ts.date() <= hasta):
            continue
        aa = (r.get('AA1') or '').split(',')
        precip_h = int(aa[0]) if len(aa) > 1 and aa[0].isdigit() and aa[0] != '99' else None
        precip = _num(r.get('AA1'), 1, 9999, 10.0) if precip_h else None
        filas.append([r['STATION'], ts.isoformat(), tipo,
                      _num(r['TMP'], 0, 9999, 10.0, 1), _num(r['DEW'], 0, 9999, 10.0, 1),
                      _num(r['WND'], 0, 999, 1.0, 1), _num(r['WND'], 3, 9999, 10.0, 4),
                      _num(r['VIS'], 0, 999999, 1.0, 1), _num(r['CIG'], 0, 99999, 1.0, 1),
                      _num(r['SLP'], 0, 99999, 10.0, 1), precip, precip_h, archivo])
    return filas


def _csv(filas):
    s = io.StringIO(); w = csv.writer(s, lineterminator='\n')
    for f in filas:
        w.writerow(['' if v is None else v for v in f])
    return s.getvalue().encode('utf-8')


def cargar_estaciones(pg, dir_datos):
    datos, _ = descargar(URL_HISTORIA, Path(dir_datos) / 'isd-history.csv')
    sha = _sha(datos)
    est = [e for e in leer_historia(datos) if e['pais'] == 'US' or e['icao'][:2] in ('PG', 'TJ', 'TI', 'NS')]
    filas = [[e['estacion_id'], e['usaf'], e['wban'], e['nombre'], e['pais'], e['estado'], e['icao'] or None,
              e['lat'], e['lon'], e['elev'] if e['elev'] not in ('', '-0999.0', '-999.0') else None,
              e['inicio'], e['fin'], URL_HISTORIA, sha] for e in est]
    aer = consultar(pg, """SELECT z.airport_id, z.codigo_aeropuerto, z.estado_codigo, u.latitude, u.longitude
        FROM ref.aeropuerto_zona z CROSS JOIN LATERAL (SELECT latitude, longitude FROM ref.master_cord m
        WHERE m.airport_id = z.airport_id ORDER BY airport_is_latest DESC, airport_start_date DESC LIMIT 1) u""")
    aeropuertos = [{'airport_id': int(a[0]), 'codigo': a[1], 'estado': a[2], 'lat': float(a[3]) if a[3] else None,
                    'lon': float(a[4]) if a[4] else None} for a in aer]
    mapa = mapear(est, aeropuertos)
    filas_m = [[m['airport_id'], m['codigo'], m['estacion_id'], m['metodo'], m['distancia_km'], 't' if m['cubre'] else 'f']
               for m in mapa]
    script = """TRUNCATE clima.observacion, clima.aeropuerto_estacion; DELETE FROM clima.estacion;
CREATE TEMP TABLE t_e (LIKE clima.estacion) ON COMMIT DROP;
\\copy t_e FROM pstdin WITH (FORMAT csv)
INSERT INTO clima.estacion SELECT DISTINCT ON (estacion_id) * FROM t_e ORDER BY estacion_id, fin DESC NULLS LAST;"""
    copiar_desde(pg, script, io.BytesIO(_csv(filas)))
    copiar_desde(pg, "CREATE TEMP TABLE t_m (LIKE clima.aeropuerto_estacion) ON COMMIT DROP;\n"
                     "\\copy t_m FROM pstdin WITH (FORMAT csv)\nINSERT INTO clima.aeropuerto_estacion SELECT * FROM t_m;",
                 io.BytesIO(_csv(filas_m)))
    con = sum(1 for m in mapa if m['estacion_id'])
    cubre = sum(1 for m in mapa if m['cubre'])
    vuelos = consultar(pg, """SELECT count(*), count(*) FILTER (WHERE ae.estacion_id IS NOT NULL)
        FROM curado.vuelo v LEFT JOIN clima.aeropuerto_estacion ae ON ae.airport_id = v.origin_airport_id""")[0]
    return {'estaciones_cargadas': len(filas), 'aeropuertos': len(mapa), 'con_estacion': con, 'estacion_cubre_2011_2021': cubre,
            'vuelos_curados': int(vuelos[0]), 'vuelos_con_estacion_origen': int(vuelos[1]), 'sha256_isd_history': sha}


def piloto(pg, dir_datos, anio, mes, n_aeropuertos):
    top = consultar(pg, f"""SELECT v.origin_airport_id, ae.estacion_id, count(*) n FROM curado.vuelo v
        JOIN clima.aeropuerto_estacion ae ON ae.airport_id = v.origin_airport_id AND ae.estacion_id IS NOT NULL
        WHERE v.periodo = {anio * 100 + mes} GROUP BY 1, 2 ORDER BY 3 DESC LIMIT {n_aeropuertos}""")
    desde = date(anio, mes, 1) if mes > 1 else date(anio, 1, 1)
    hasta = date(anio + (mes == 12), mes % 12 + 1, 2)
    res, todas = [], []
    for aid, est, n in top:
        url = URL_HORARIO.format(anio=anio, estacion=est)
        t0 = time.monotonic()
        datos, nuevo = descargar(url, Path(dir_datos) / str(anio) / f'{est}.csv')
        filas = parsear_horario(datos, f'{anio}/{est}.csv', desde, hasta)
        todas += filas
        res.append({'airport_id': int(aid), 'estacion': est, 'vuelos_mes': int(n), 'bytes': len(datos), 'sha256': _sha(datos),
                    'descargado': nuevo, 'observaciones_mes': len(filas), 'segundos': round(time.monotonic() - t0, 1)})
        psql(pg, f"INSERT INTO clima.archivo VALUES ('{anio}/{est}.csv', '{url}', {len(datos)}, '{_sha(datos)}', "
                 f"{datos.count(b'\n') - 1}, now()) ON CONFLICT (archivo) DO UPDATE SET sha256 = EXCLUDED.sha256;")
    script = """CREATE TEMP TABLE t_o (LIKE clima.observacion) ON COMMIT DROP;
\\copy t_o FROM pstdin WITH (FORMAT csv)
DELETE FROM clima.observacion o USING (SELECT DISTINCT estacion_id FROM t_o) e WHERE o.estacion_id = e.estacion_id;
INSERT INTO clima.observacion SELECT DISTINCT ON (estacion_id, ts_utc, tipo_reporte) * FROM t_o;"""
    copiar_desde(pg, script, io.BytesIO(_csv(todas)))
    p = anio * 100 + mes
    integ = consultar(pg, f"""SELECT count(*), count(c.observacion_utc), round(avg(c.antiguedad_min), 1),
        (SELECT count(*) FROM curado.vuelo v JOIN clima.aeropuerto_estacion ae ON ae.airport_id = v.origin_airport_id
          WHERE v.periodo = {p} AND ae.estacion_id IN ({','.join("'" + r['estacion'] + "'" for r in res)}) AND v.salida_programada_utc IS NOT NULL)
        FROM clima.v_vuelo_clima_origen c WHERE c.periodo = {p}
          AND c.estacion_id IN ({','.join("'" + r['estacion'] + "'" for r in res)})""")[0]
    return {'archivos': res, 'observaciones_cargadas': len(todas),
            'integracion': {'filas_vista': int(integ[0]), 'con_observacion_3h': int(integ[1]), 'antiguedad_media_min': integ[2],
                            'vuelos_esperados': int(integ[3]), 'uno_a_uno': int(integ[0]) == int(integ[3])}}
