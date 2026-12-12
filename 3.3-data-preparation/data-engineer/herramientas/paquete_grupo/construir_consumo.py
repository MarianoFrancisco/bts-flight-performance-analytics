"""Construye Data_Engineering_Datos_Consumo.zip: paquete compacto para los integrantes con poco espacio.
Reutiliza las exportaciones vigentes (no las modifica): proyecta descriptivo y predictivo (sin la columna derivable
registro_ordinal y con codificación más compacta, valores verificados idénticos), copia en Parquet los agregados,
dimensiones, indicadores y referencias de BI, agrega diccionarios, guías, SQL de referencia, conteos de control y
evidencias de conciliación, y escribe manifiestos. Uso (con .venv y TEMP en D:):
  python -I herramientas/paquete_grupo/construir_consumo.py proyectar|empaquetar"""
import csv, hashlib, io, json, shutil, subprocess, sys, zipfile, datetime
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

DE = Path(__file__).resolve().parents[2]
RAIZ = DE.parent
SAL = DE / 'salidas'
TMP = RAIZ / '_tmp_paquete' / 'consumo'
ZIPF = RAIZ / 'Data_Engineering_Datos_Consumo.zip'
sys.path.insert(0, str(Path(__file__).parent))


def _uno(args):
    from proyeccion_consumo import proyectar
    e, s = args
    return (str(s),) + proyectar(e, s)


def proyectar_todo():
    trabajos = []
    for cons in ('descriptivo', 'predictivo'):
        base = SAL / 'parquet' / cons
        for f in sorted(base.rglob('*.parquet')):
            trabajos.append((f, TMP / 'datos' / cons / f.relative_to(base)))
    res = []
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(_uno, trabajos):
            res.append(r)
    (TMP / '_proyeccion.json').write_text(json.dumps(res, indent=0), encoding='utf-8')
    print(json.dumps({'archivos': len(res), 'filas': sum(r[1] for r in res), 'bytes_origen': sum(r[2] for r in res), 'bytes_proyeccion': sum(r[3] for r in res)}))


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def empaquetar():
    bi = json.loads((SAL / 'bi/_manifiesto.json').read_text(encoding='utf-8'))
    hm = json.loads((SAL / 'parquet/hechos/_manifiesto.json').read_text(encoding='utf-8'))
    miembros = []   # (origen, ruta en zip, filas)
    proy = {Path(p): n for p, n, *_ in json.loads((TMP / '_proyeccion.json').read_text(encoding='utf-8'))}
    for p, n in sorted(proy.items()):
        miembros.append((p, p.relative_to(TMP).as_posix(), n))
    for a in bi['archivos']:
        tab = a['objeto'].split('.')[1]
        sub = 'dimensiones' if tab.startswith('dim_') else 'agregados' if tab.startswith('agg_') else 'indicadores'
        miembros.append((SAL / 'bi' / a['parquet'], f'datos/bi/{sub}/{a["parquet"]}', a['filas']))
    for clave, a in hm['tablas'].items():
        if clave.startswith('ref.'):
            tab = clave.split('.')[1]
            miembros.append((SAL / 'parquet/hechos/referencias' / f'{tab}.parquet', f'datos/referencias/{tab}.parquet', a['filas']))
    doc = DE / 'herramientas/paquete_grupo/plantillas'
    E = DE / 'docs'
    dic = RAIZ / '_tmp_paquete/Data_Engineering_Grupo_3/documentacion/diccionarios'
    extra = [(DE / 'herramientas/paquete_grupo/plantillas_consumo/README.md', 'README.md')]
    for n in ('datasets.md', 'poblaciones_e_indicadores.md', 'reglas_de_negocio.md', 'limitaciones.md', 'modelo_dimensional.md'):
        extra.append((doc / 'documentacion' / n, f'documentacion/{n}'))
    extra += [(E / 'guia_consumo_bi.md', 'documentacion/guia_consumo_bi.md'),
              (E / 'diagramas/modelo_dimensional.png', 'documentacion/modelo_dimensional.png'),
              (DE / 'sql/consultas/poblaciones_y_kpis_duckdb.sql', 'sql/poblaciones_y_kpis_duckdb.sql'),
              (DE / 'sql/consultas/poblaciones_y_kpis.sql', 'sql/poblaciones_y_kpis_postgresql.sql'),
              (DE / 'sql/consultas/validacion_modelo.sql', 'sql/validacion_modelo_postgresql.sql')]
    for f in sorted(dic.glob('*.csv')):
        if f.name.startswith(('modelo_dimensional_fact_',)):
            continue
        destino = TMP / 'diccionarios' / f.name
        destino.parent.mkdir(parents=True, exist_ok=True)
        if f.name in ('descriptivo.csv', 'predictivo.csv'):     # la proyección no trae registro_ordinal
            filas = [r for r in csv.reader(io.StringIO(f.read_text(encoding='utf-8'))) if r and r[0] != 'registro_ordinal']
            buf = io.StringIO(); csv.writer(buf, lineterminator='\n').writerows(filas); destino.write_text(buf.getvalue(), encoding='utf-8')
        else:
            shutil.copy2(f, destino)
        extra.append((destino, f'diccionarios/{f.name}'))
    ev = RAIZ / 'VALIDACION_PREVIA_CIERRE/evidencias'     # evidencias de la auditoría previa a la publicación (opcionales)
    for src, nombre in ((TMP / 'conteos_control_poblaciones.csv', 'conciliacion/conteos_control_poblaciones_por_periodo.csv'),
                        (TMP / 'conciliacion_consumo.json', 'conciliacion/conciliacion_paquete_consumo.json'),
                        (ev / 'a04_poblaciones.json', 'conciliacion/auditoria_poblaciones_fila_a_fila.json'),
                        (ev / 'a06_indicadores.json', 'conciliacion/auditoria_indicadores.json'),
                        (DE / 'resultados/evidencias/validacion_TC13_TC17_docker.txt', 'conciliacion/validacion_TC13_TC17.txt'),
                        (DE / 'resultados/evidencias/controles_globales_CG01_CG20.txt', 'conciliacion/controles_globales_CG01_CG20.txt')):
        if src.parent == ev and not src.exists():
            print(f'AVISO: no se encontró la evidencia de auditoría {src.name}; el paquete se arma sin ella')
            continue
        extra.append((src, nombre))
    miembros += [(s, a, '') for s, a in extra]
    rutas = [a for _, a, _ in miembros]
    assert len(rutas) == len(set(rutas)), 'rutas duplicadas'
    hashes = {}
    tmpz = ZIPF.with_suffix('.zip.tmp')
    with zipfile.ZipFile(tmpz, 'w', allowZip64=True) as z:
        for src, arc, _ in miembros:
            comp = zipfile.ZIP_STORED if arc.endswith(('.parquet', '.png')) else zipfile.ZIP_DEFLATED
            z.write(src, arc, compress_type=comp)
            hashes[arc] = sha(src)
        inv = io.StringIO(); w = csv.writer(inv, lineterminator='\n'); w.writerow(['archivo', 'bytes', 'filas', 'sha256'])
        for src, arc, n in miembros:
            w.writerow([arc, src.stat().st_size, n, hashes[arc]])
        z.writestr('manifiestos/SHA256SUMS', ''.join(f'{h}  {a}\n' for a, h in sorted(hashes.items())), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('manifiestos/inventario.csv', inv.getvalue(), compress_type=zipfile.ZIP_DEFLATED)
    tmpz.replace(ZIPF)
    with zipfile.ZipFile(ZIPF) as z:
        malos = []
        for arc, h in hashes.items():
            hh = hashlib.sha256()
            with z.open(arc) as f:
                for b in iter(lambda: f.read(1 << 22), b''):
                    hh.update(b)
            if hh.hexdigest() != h:
                malos.append(arc)
        n = len(z.namelist())
    if malos:
        raise SystemExit(f'miembros alterados: {malos}')
    print(json.dumps({'zip': str(ZIPF), 'bytes': ZIPF.stat().st_size, 'miembros': n, 'sha256': sha(ZIPF)}))


if __name__ == '__main__':
    {'proyectar': proyectar_todo, 'empaquetar': empaquetar}[sys.argv[1]]()
