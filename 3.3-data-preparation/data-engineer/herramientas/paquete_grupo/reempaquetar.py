"""Reempaqueta un paquete de datos sin tocar sus datos: copia cada miembro de datos/ del ZIP anterior byte a byte
(comprobando su SHA-256 contra el SHA256SUMS anterior), reemplaza la documentación, el código y la conciliación con
los archivos de una carpeta preparada y regenera manifiestos/SHA256SUMS e inventario.csv (y verificacion.json si el
paquete lo tenía). Al final relee el ZIP nuevo completo y verifica cada miembro contra el SHA256SUMS nuevo.

Uso (con .venv): python -I reempaquetar.py <zip_anterior> <carpeta_preparada> <zip_nuevo>
El ZIP anterior no se modifica. Termina con código 1 si un dato difiere o falta."""
import csv
import datetime
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

ANTERIOR, PREPARADA, NUEVO = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
BLOQUE = 8 << 20
MANIFIESTOS = ('manifiestos/SHA256SUMS', 'manifiestos/inventario.csv', 'manifiestos/verificacion.json')


def sha_stream(f):
    h = hashlib.sha256(); n = 0
    for b in iter(lambda: f.read(BLOQUE), b''):
        h.update(b); n += len(b)
    return h.hexdigest(), n


with zipfile.ZipFile(ANTERIOR) as zin:
    previo = dict(reversed(l.split('  ', 1)) for l in zin.read('manifiestos/SHA256SUMS').decode('utf-8').splitlines() if l.strip())
    inv_previo = {r['archivo']: r for r in csv.DictReader(io.StringIO(zin.read('manifiestos/inventario.csv').decode('utf-8')))}
    campos_inv = list(next(iter(inv_previo.values())).keys())
    verif_previa = json.loads(zin.read('manifiestos/verificacion.json')) if 'manifiestos/verificacion.json' in zin.namelist() else None
    datos = [i for i in zin.infolist() if i.filename.startswith('datos/') and not i.is_dir()]
    anteriores_no_datos = sorted(i.filename for i in zin.infolist() if not i.filename.startswith('datos/') and not i.is_dir())

nuevos = sorted(p.relative_to(PREPARADA).as_posix() for p in PREPARADA.rglob('*')
                if p.is_file() and '__pycache__' not in p.parts and p.relative_to(PREPARADA).as_posix() not in MANIFIESTOS)
if any(n.startswith('datos/') for n in nuevos):
    sys.exit('La carpeta preparada no puede traer archivos de datos/')

hashes, tamanos, problemas = {}, {}, []
tmp = NUEVO.with_suffix('.zip.tmp')
with zipfile.ZipFile(ANTERIOR) as zin, zipfile.ZipFile(tmp, 'w', allowZip64=True) as zout:
    for i in datos:                                   # 1) datos: copia byte a byte con la misma compresión
        zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)
        zi.compress_type, zi.external_attr = i.compress_type, i.external_attr
        h = hashlib.sha256(); n = 0
        with zin.open(i) as src, zout.open(zi, 'w', force_zip64=True) as dst:
            for b in iter(lambda: src.read(BLOQUE), b''):
                h.update(b); n += len(b); dst.write(b)
        hashes[i.filename], tamanos[i.filename] = h.hexdigest(), n
        if previo.get(i.filename) != hashes[i.filename]:
            problemas.append(f'dato distinto del SHA256SUMS anterior: {i.filename}')
    faltan = sorted(a for a in previo if a.startswith('datos/') and a not in hashes)
    problemas += [f'dato del manifiesto anterior ausente: {a}' for a in faltan]
    for rel in nuevos:                                # 2) documentación, código y conciliación corregidos
        p = PREPARADA / rel
        b = p.read_bytes()
        comp = zipfile.ZIP_STORED if p.suffix.lower() in ('.png', '.parquet', '.gz', '.zip') else zipfile.ZIP_DEFLATED
        zout.writestr(zipfile.ZipInfo(rel, date_time=datetime.datetime.now().timetuple()[:6]), b, compress_type=comp)
        hashes[rel], tamanos[rel] = hashlib.sha256(b).hexdigest(), len(b)
    if problemas:
        zout.close(); tmp.unlink(); sys.exit('\n'.join(problemas))
    # 3) manifiestos regenerados
    sums = ''.join(f'{hashes[a]}  {a}\n' for a in sorted(hashes))
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=campos_inv, lineterminator='\n'); w.writeheader()
    for a in sorted(hashes):
        fila = {c: '' for c in campos_inv}
        fila.update({k: v for k, v in inv_previo.get(a, {}).items() if a.startswith('datos/')})
        fila.update({'archivo': a, 'bytes': tamanos[a], 'sha256': hashes[a]})
        w.writerow(fila)
    zout.writestr('manifiestos/SHA256SUMS', sums)
    zout.writestr('manifiestos/inventario.csv', buf.getvalue())
    if verif_previa is not None:
        verif = dict(verif_previa)
        verif['reempaquetado'] = {
            'fecha_utc': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'zip_anterior': ANTERIOR.name,
            'motivo': 'actualización de documentación, diccionarios, código y SQL de referencia; los archivos de datos no cambian',
            'archivos_de_datos_copiados_sin_cambios': len(datos),
            'archivos_no_datos': len(nuevos)}
        verif['archivos'] = len(hashes); verif['bytes'] = sum(tamanos.values())
        zout.writestr('manifiestos/verificacion.json', json.dumps(verif, ensure_ascii=False, indent=1))
tmp.replace(NUEVO)

# 4) verificación final: relee cada miembro del ZIP nuevo (incluye CRC) contra el SHA256SUMS nuevo
malos = []
with zipfile.ZipFile(NUEVO) as z:
    esperado = dict(reversed(l.split('  ', 1)) for l in z.read('manifiestos/SHA256SUMS').decode('utf-8').splitlines() if l.strip())
    for i in z.infolist():
        if i.filename in MANIFIESTOS:
            continue
        with z.open(i) as f:
            if sha_stream(f)[0] != esperado.get(i.filename):
                malos.append(i.filename)
    miembros = len(z.namelist())
sha = hashlib.sha256()
with open(NUEVO, 'rb') as f:
    for b in iter(lambda: f.read(BLOQUE), b''):
        sha.update(b)
res = {'zip': str(NUEVO), 'bytes': NUEVO.stat().st_size, 'sha256': sha.hexdigest(), 'miembros': miembros,
       'datos_copiados': len(datos), 'datos_iguales_al_manifiesto_anterior': len(datos) - len([p for p in problemas if 'distinto' in p]),
       'no_datos': len(nuevos), 'miembros_con_sha_distinto': malos,
       'retirados': sorted(set(anteriores_no_datos) - set(nuevos) - set(MANIFIESTOS)),
       'agregados': sorted(set(nuevos) - set(anteriores_no_datos))}
print(json.dumps(res, ensure_ascii=False, indent=1))
sys.exit(1 if malos else 0)
