"""Inventario y procedencia de la capa RAW (solo lectura).

Para cada CSV mensual: identificador estable (periodo AAAAMM), año, mes, tamaño, SHA-256,
líneas físicas, hash de cabecera y procedencia. El identificador NO depende del orden de los
archivos en el directorio (a diferencia de los alias F001… del diagnóstico del DA, que cambian
si se agregan meses).
"""
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import csv
import hashlib
import json
import os
import re

PATRON = re.compile(r'^On_Time_Reporting_Carrier_On_Time_Performance_\(1987_present\)_(\d{4})_(\d{1,2})\.csv$')
FUENTE = 'BTS TranStats — Reporting Carrier On-Time Performance (1987-present)'
BLOQUE = 8 * 1024 * 1024


def periodo_de(nombre):
    m = PATRON.match(nombre)
    if not m:
        return None
    anio, mes = int(m.group(1)), int(m.group(2))
    return anio, mes, anio * 100 + mes


def huella_archivo(ruta):
    """SHA-256, bytes y líneas físicas en una sola lectura secuencial por bloques."""
    h = hashlib.sha256()
    lineas = 0
    tam = 0
    with open(ruta, 'rb') as f:
        primera = f.readline()
        h.update(primera); lineas += primera.endswith(b'\n'); tam += len(primera)
        ultimo = primera[-1:]
        for bloque in iter(lambda: f.read(BLOQUE), b''):
            h.update(bloque)
            lineas += bloque.count(b'\n')
            tam += len(bloque)
            ultimo = bloque[-1:]
    termina_lf = ultimo == b'\n'
    cab = primera.decode('utf-8-sig').rstrip('\r\n')
    cabecera = next(csv.reader([cab]))
    return {
        'sha256': h.hexdigest(), 'bytes': tam,
        'lineas_fisicas': lineas + (0 if termina_lf or tam == 0 else 1),
        'termina_en_lf': termina_lf,
        'cabecera_campos': len(cabecera),
        'cabecera_sha256': hashlib.sha256(json.dumps(cabecera, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest(),
        'bom_utf8': primera.startswith(b'\xef\xbb\xbf'),
    }


def _uno(ruta):
    ruta = Path(ruta)
    st = ruta.stat()
    p = periodo_de(ruta.name)
    reg = {'periodo': p[2] if p else None, 'anio': p[0] if p else None, 'mes': p[1] if p else None,
           'archivo': ruta.name, 'ruta': str(ruta.resolve()), 'fuente': FUENTE,
           'modificacion_utc': datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat()}
    reg.update(huella_archivo(ruta))
    if reg['bytes'] != st.st_size:
        raise RuntimeError(f'El archivo cambió durante la lectura: {ruta}')
    # Registros CSV esperados = líneas físicas - cabecera (válido si no hay saltos de línea
    # dentro de campos entrecomillados; la extracción lo verifica con el lector CSV real).
    reg['registros_estimados'] = reg['lineas_fisicas'] - 1
    return reg


def construir_manifiesto(dir_raw, procesos=4):
    dir_raw = Path(dir_raw)
    rutas = sorted(p for p in dir_raw.iterdir() if p.is_file() and p.suffix.lower() == '.csv')
    ajenos = sorted(p.name for p in dir_raw.iterdir() if p.is_file() and p.suffix.lower() != '.csv')
    with ProcessPoolExecutor(max_workers=procesos) as ex:
        registros = list(ex.map(_uno, rutas))
    registros.sort(key=lambda r: (r['periodo'] is None, r['periodo'] or 0, r['archivo']))
    readme = dir_raw / 'readme.html'
    return {
        'generado_utc': datetime.now(timezone.utc).isoformat(),
        'directorio_raw': str(dir_raw.resolve()),
        'readme_bts_sha256': hashlib.sha256(readme.read_bytes()).hexdigest() if readme.exists() else None,
        'archivos_no_csv': ajenos,
        'archivos': registros,
    }


def validar_cobertura(manifiesto, anio_inicio=2011, anio_fin=2021):
    esperados = {a * 100 + m for a in range(anio_inicio, anio_fin + 1) for m in range(1, 13)}
    vistos = [r['periodo'] for r in manifiesto['archivos']]
    presentes = {p for p in vistos if p is not None}
    return {
        'periodos_esperados': len(esperados),
        'periodos_presentes': len(presentes & esperados),
        'faltantes': sorted(esperados - presentes),
        'fuera_de_alcance': sorted(presentes - esperados),
        'periodos_repetidos': sorted({p for p in presentes if vistos.count(p) > 1}),
        'nombres_no_reconocidos': [r['archivo'] for r in manifiesto['archivos'] if r['periodo'] is None],
        'sha256_repetidos': sorted({r['sha256'] for r in manifiesto['archivos']
                                    if sum(x['sha256'] == r['sha256'] for x in manifiesto['archivos']) > 1}),
        'cabeceras_distintas': len({r['cabecera_sha256'] for r in manifiesto['archivos']}),
    }


CAMPOS_CSV = ['periodo', 'anio', 'mes', 'archivo', 'bytes', 'sha256', 'lineas_fisicas', 'registros_estimados',
              'termina_en_lf', 'bom_utf8', 'cabecera_campos', 'cabecera_sha256', 'modificacion_utc', 'fuente', 'ruta']


def escribir_manifiesto(manifiesto, dir_salida, nombre='manifiesto_raw'):
    dir_salida = Path(dir_salida)
    dir_salida.mkdir(parents=True, exist_ok=True)
    tmp_json = dir_salida / f'{nombre}.json.tmp'
    tmp_json.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp_json, dir_salida / f'{nombre}.json')
    tmp_csv = dir_salida / f'{nombre}.csv.tmp'
    with open(tmp_csv, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_CSV, extrasaction='ignore')
        w.writeheader(); w.writerows(manifiesto['archivos'])
    os.replace(tmp_csv, dir_salida / f'{nombre}.csv')


def comparar_con_inventario_da(manifiesto, inventario_da_csv):
    """Compara SHA-256, bytes y registros con inventario_archivos.csv del Data Administrator."""
    nuestro = {r['archivo']: r for r in manifiesto['archivos']}
    filas = []
    with open(inventario_da_csv, newline='', encoding='utf-8') as f:
        for da in csv.DictReader(f):
            n = nuestro.get(da['archivo'])
            filas.append({
                'id_archivo_da': da['id_archivo'], 'archivo': da['archivo'],
                'periodo': n['periodo'] if n else '',
                'sha256_da': da['sha256'], 'sha256_de': n['sha256'] if n else '',
                'sha256_coincide': bool(n) and n['sha256'] == da['sha256'],
                'bytes_da': int(da['bytes']), 'bytes_de': n['bytes'] if n else '',
                'registros_da': int(da['filas_csv']), 'registros_estimados_de': n['registros_estimados'] if n else '',
                'registros_coinciden': bool(n) and n['registros_estimados'] == int(da['filas_csv']),
                'cabecera_sha256_coincide': bool(n) and n['cabecera_sha256'] == da['cabecera_sha256'],
            })
    return filas
