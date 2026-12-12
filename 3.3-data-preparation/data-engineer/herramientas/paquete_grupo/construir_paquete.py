"""Verifica las exportaciones y construye Data_Engineering_Grupo_3.zip directamente desde los archivos existentes.
Uso (con .venv y TEMP en D:): python -I herramientas/paquete_grupo/construir_paquete.py"""
from pathlib import Path
import csv, hashlib, json, re, shutil, subprocess, sys, zipfile, datetime

DE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DE / 'src'))
from bts_etl.config import cargar_todo
from bts_etl.bd import consultar
from bts_etl import dependencias as Dep
from bts_etl.transformar import VERSION_REGLAS_NEGOCIO
from bts_etl.exportar import esperadas_export, vigente, esperada_bi, sha256, BI_TABLAS
import pyarrow.parquet as pq
import duckdb

RAIZ = DE.parent
TMP = RAIZ / '_tmp_paquete'
PKG = TMP / 'Data_Engineering_Grupo_3'
ZIPF = RAIZ / 'Data_Engineering_Grupo_3.zip'
SAL = DE / 'salidas'
REPO = RAIZ / 'coordinacion' / 'test' / 'data-analysis-project'
PERIODOS = [y * 100 + m for y in range(2011, 2022) for m in range(1, 13)]
cfg, _, rutas = cargar_todo(); pg = cfg['postgres']
log = []


def ok(cond, msg):
    log.append(('OK   ' if cond else 'FALLO') + ' ' + msg)
    print(log[-1], flush=True)
    if not cond:
        raise SystemExit('Verificación fallida: ' + msg)


# ------------------------------------------------------------------ 1. Verificación de exportaciones
fil_cur = {int(r[0]): int(r[1]) for r in consultar(pg, "SELECT periodo, filas_salida FROM control.v_transformacion_vigente WHERE capa = 'curado'")}
ok(sorted(fil_cur) == PERIODOS and sum(fil_cur.values()) == 66794677, f'curado en Docker: 132 periodos, {sum(fil_cur.values()):,} filas')
inst = consultar(pg, "SELECT string_agg(id, ',') FROM control.instancia")[0][0]
ok(inst == 'bts-grupo3-docker', f'base consultada = contenedor Docker ({inst})')
est = Dep.estado(pg, VERSION_REGLAS_NEGOCIO)
ok(est['curado']['vigentes'] == 132 and est['hechos']['vigentes'] == 132 and est['agregados_vigentes'], 'capas curado, hechos y agregados vigentes')
datasets = {}
for cons in ('descriptivo', 'predictivo'):
    man = json.loads((SAL / 'parquet' / cons / '_manifiesto.json').read_text(encoding='utf-8'))
    esp = esperadas_export(pg, cons)
    per = sorted(int(p) for p in man['archivos'])
    ok(per == PERIODOS, f'{cons}: 132 periodos 201101–202112 sin faltantes ni duplicados')
    archivos, esquemas = [], set()
    for p in PERIODOS:
        a = man['archivos'][str(p)]
        dest = Path(a['archivo'])
        ok_v = vigente(a, dest, esp[p][0])
        if not ok_v:
            ok(False, f'{cons} {p}: archivo no vigente o alterado')
        ok_f = a['filas'] == fil_cur[p]
        if not ok_f:
            ok(False, f'{cons} {p}: filas {a["filas"]} != curado {fil_cur[p]}')
        esquemas.add(tuple((f.name, str(f.type)) for f in pq.read_schema(dest)))
        archivos.append(dest)
    ok(len(esquemas) == 1, f'{cons}: esquema idéntico en los 132 archivos ({len(next(iter(esquemas)))} columnas)')
    ok(sum(man['archivos'][str(p)]['filas'] for p in PERIODOS) == 66794677, f'{cons}: 66.794.677 filas; huellas vigentes y SHA-256 correctos')
    datasets[cons] = archivos
# Poblaciones desde los archivos (DuckDB) frente a la base
b, r, s = duckdb.sql(f"""SELECT count(*) FILTER (WHERE elegible_b), count(*) FILTER (WHERE elegible_r), count(*) FILTER (WHERE elegible_s_propuesta_bi)
    FROM read_parquet('{(SAL / 'parquet/descriptivo').as_posix()}/**/*.parquet')""").fetchall()[0]
db = consultar(pg, "SELECT sum((detalle->>'elegible_b')::bigint), sum((detalle->>'elegible_r')::bigint), sum((detalle->>'elegible_s')::bigint) FROM control.v_transformacion_vigente WHERE capa = 'curado'")[0]
ok((b, r, s) == tuple(int(x) for x in db) == (66794655, 65347021, 65502198), f'poblaciones en Parquet = PostgreSQL: B {b:,} R {r:,} S {s:,}')
rp, rph = duckdb.sql(f"""SELECT count(*) FILTER (WHERE "elegible_R"), count(*) FILTER (WHERE "elegible_R" AND horario_programado_completo)
    FROM read_parquet('{(SAL / 'parquet/predictivo').as_posix()}/**/*.parquet')""").fetchall()[0]
ok(rp == 65347021 and rph == 65347019, f'predictivo: R {rp:,}; R con horario completo {rph:,}')
# BI: 23 objetos, ambos formatos, SHA y huella
bi = json.loads((SAL / 'bi' / '_manifiesto.json').read_text(encoding='utf-8'))
objs = [a['objeto'] for a in bi['archivos']]
ok(len(objs) == 23 and len(set(objs)) == 23 and set(objs) == {f'{e}.{t}' for e, t in BI_TABLAS}, 'BI: 23 objetos del contrato, sin faltantes ni duplicados')
for a in bi['archivos']:
    for k, sk in (('parquet', 'parquet_sha256'), ('csv_gz', 'csv_gz_sha256')):
        f = SAL / 'bi' / a[k]
        if not (f.exists() and sha256(f) == a[sk]):
            ok(False, f'BI {a["objeto"]}: {k} ausente o alterado')
ok(esperada_bi(pg)[0] == bi['huella_dependencias'], 'BI: Parquet y CSV.gz con SHA-256 correcto; huella de dependencias vigente')
# Hechos y referencias
hm = json.loads((SAL / 'parquet/hechos/_manifiesto.json').read_text(encoding='utf-8'))
fe, fr = Dep.esperadas_hechos(pg), Dep.registradas(pg, 'fact')
fil_fact = {int(r[0]): int(r[1]) for r in consultar(pg, "SELECT periodo, filas_salida FROM control.v_transformacion_vigente WHERE capa = 'fact'")}
ok(sorted(int(p) for p in hm['archivos']) == PERIODOS, 'fact_vuelos: 132 periodos')
for p in PERIODOS:
    a = hm['archivos'][str(p)]
    if not (vigente(a, Path(a['archivo']), Dep.h('export', 'fact_vuelos', Dep.VERSION_ESQUEMA_EXPORT, fr[p])) and a['filas'] == fil_fact[p]):
        ok(False, f'fact_vuelos {p}: no vigente')
ok(sum(a['filas'] for a in hm['archivos'].values()) == 66794677, 'fact_vuelos: 66.794.677 filas, huellas vigentes')
ok(hm['tablas']['dw.fact_desvio_aterrizaje']['filas'] == int(consultar(pg, 'SELECT count(*) FROM dw.fact_desvio_aterrizaje')[0][0]) == 165854,
   'fact_desvio_aterrizaje: 165.854 filas = PostgreSQL')

# ------------------------------------------------------------------ 2. Archivos pequeños (documentación, configuración, código)
if TMP.exists():
    shutil.rmtree(TMP)
TMP.mkdir()
subprocess.run([sys.executable, '-I', '-B', str(DE / 'herramientas/paquete_grupo/generar_documentacion.py'), str(PKG)], check=True)
subprocess.run([sys.executable, '-I', '-B', str(DE / 'herramientas/paquete_grupo/diagrama_modelo.py'),
                str(PKG / 'documentacion' / 'modelo_dimensional.svg')], check=True)
shutil.copytree(DE / 'herramientas/paquete_grupo/plantillas', PKG, dirs_exist_ok=True)
png = DE / 'docs' / 'diagramas' / 'modelo_dimensional.png'   # renderizado del SVG
if png.exists():
    shutil.copy2(png, PKG / 'documentacion' / 'modelo_dimensional.png')
for d in ('src/bts_etl', 'sql/ddl', 'sql/transformacion', 'sql/consultas', 'docker/initdb', 'config/postgres'):
    shutil.copytree(DE / d, PKG / d, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
for f in ('ejecutar.py', 'ejecutar_exportar.py', 'requirements.txt', 'docker/docker-compose.yml', 'docker/.env.example',
          'config/pipeline.toml', 'config/reglas_calidad.toml', 'config/local.toml.example', 'herramientas/compose.ps1'):
    (PKG / f).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(DE / f, PKG / f)
(PKG / 'datos' / 'catalogos_bts').mkdir(parents=True)
for f in (REPO / '2-bi-analyst/catalogos/raw').iterdir():
    shutil.copy2(f, PKG / 'datos' / 'catalogos_bts' / f.name)

# ------------------------------------------------------------------ 3. Mapa de datos (sin copiar)
datos = []
for cons in ('descriptivo', 'predictivo'):
    base = SAL / 'parquet' / cons
    for f in datasets[cons]:
        datos.append((f, f'datos/{cons}/{f.relative_to(base).as_posix()}'))
for f in sorted((SAL / 'parquet/hechos/fact_vuelos').rglob('*.parquet')):
    datos.append((f, f'datos/modelo_dimensional/hechos/fact_vuelos/{f.relative_to(SAL / "parquet/hechos/fact_vuelos").as_posix()}'))
for ext in ('parquet', 'csv.gz'):
    datos.append((SAL / f'parquet/hechos/fact_desvio_aterrizaje.{ext}', f'datos/modelo_dimensional/hechos/fact_desvio_aterrizaje.{ext}'))
for f in sorted((SAL / 'parquet/hechos/referencias').iterdir()):
    datos.append((f, f'datos/referencias/{f.name}'))
for a in bi['archivos']:
    tab = a['objeto'].split('.')[1]
    sub = 'dimensiones' if tab.startswith('dim_') else 'agregados' if tab.startswith('agg_') else 'indicadores'
    for k in ('parquet', 'csv_gz'):
        datos.append((SAL / 'bi' / a[k], f'datos/modelo_dimensional/{sub}/{a[k]}'))
pequenos = [(f, f.relative_to(PKG).as_posix()) for f in sorted(PKG.rglob('*')) if f.is_file()]
todo = [(f, a) for f, a in pequenos + datos]
arcs = [a for _, a in todo]
ok(len(arcs) == len(set(arcs)), f'sin rutas duplicadas en el paquete ({len(arcs)} archivos)')

# Credenciales: ningún archivo de texto incluido contiene contraseñas reales ni archivos .env/pgpass/local.toml
# Contraseñas reales: último campo de cada línea del pgpass configurado (nunca se imprimen)
secretos = [l.rsplit(':', 1)[-1].strip() for l in Path(pg['pgpassfile']).read_text().splitlines() if l.count(':') >= 4]
prohibidos = [a for a in arcs if re.search(r'(^|/)(\.env|pgpass\.conf|local\.toml)$', a)]
ok(not prohibidos, 'sin .env, pgpass.conf ni local.toml reales')
for f, a in pequenos:
    t = f.read_bytes().decode('utf-8', errors='ignore')
    if any(s and s in t for s in secretos) or re.search(r'(?i)password\s*=\s*(?!CAMBIAR)[^\s$"{?]{6,}', t):
        ok(False, f'posible credencial en {a}')
ok(True, 'sin credenciales en la documentación, configuración ni código incluidos')
rutas_locales = [a for f, a in pequenos if f.suffix in ('.md', '.yml', '.toml', '.example', '.sql') and re.search(r'[DE]:[\\/](Downloads|BTS_|DockerData|Programs)', f.read_text(encoding='utf-8', errors='ignore'))]
log.append('INFO rutas locales de ejemplo en: ' + ', '.join(rutas_locales) if rutas_locales else 'OK    sin rutas locales obligatorias en documentación ni configuración')
print(log[-1])

# ------------------------------------------------------------------ 4. ZIP (ZIP64, datos sin recomprimir) + SHA256SUMS + inventario
ahora = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
hashes, inventario = {}, []
tmpzip = ZIPF.with_suffix('.zip.tmp')
with zipfile.ZipFile(tmpzip, 'w', allowZip64=True) as z:
    for f, a in todo:
        comprimir = not (a.endswith('.parquet') or a.endswith('.gz') or a.endswith('.png'))
        zi = zipfile.ZipInfo(a, date_time=datetime.datetime.fromtimestamp(f.stat().st_mtime).timetuple()[:6])
        zi.compress_type = zipfile.ZIP_DEFLATED if comprimir else zipfile.ZIP_STORED
        h = hashlib.sha256()
        with open(f, 'rb') as src, z.open(zi, 'w', force_zip64=True) as dst:
            for bloque in iter(lambda: src.read(1 << 22), b''):
                h.update(bloque); dst.write(bloque)
        hashes[a] = h.hexdigest()
        inventario.append({'archivo': a, 'bytes': f.stat().st_size, 'sha256': hashes[a]})
    sums = ''.join(f'{hashes[a]}  {a}\n' for a in sorted(hashes))
    filas_por = {}
    for cons, archivos in datasets.items():
        man = json.loads((SAL / 'parquet' / cons / '_manifiesto.json').read_text(encoding='utf-8'))
        for p in PERIODOS:
            filas_por[f'datos/{cons}/' + Path(man['archivos'][str(p)]['archivo']).relative_to(SAL / 'parquet' / cons).as_posix()] = man['archivos'][str(p)]['filas']
    for p in PERIODOS:
        a = hm['archivos'][str(p)]
        filas_por[f'datos/modelo_dimensional/hechos/fact_vuelos/anio={p // 100}/parte_{p}.parquet'] = a['filas']
    for a in bi['archivos']:
        tab = a['objeto'].split('.')[1]
        sub = 'dimensiones' if tab.startswith('dim_') else 'agregados' if tab.startswith('agg_') else 'indicadores'
        filas_por[f'datos/modelo_dimensional/{sub}/{a["parquet"]}'] = a['filas']
        filas_por[f'datos/modelo_dimensional/{sub}/{a["csv_gz"]}'] = a['filas']
    for clave, a in hm['tablas'].items():
        base = 'datos/modelo_dimensional/hechos/' if clave.startswith('dw.') else 'datos/referencias/'
        tab = clave.split('.')[1]
        filas_por[f'{base}{tab}.parquet'] = a['filas']; filas_por[f'{base}{tab}.csv.gz'] = a['filas']
    for it in inventario:
        it['filas'] = filas_por.get(it['archivo'], '')
        m = re.search(r'parte_(\d{6})', it['archivo'])
        it['periodo'] = m.group(1) if m else ''
    buf = [['archivo', 'bytes', 'filas', 'periodo', 'sha256']] + [[i['archivo'], i['bytes'], i['filas'], i['periodo'], i['sha256']] for i in inventario]
    import io
    s = io.StringIO(); csv.writer(s, lineterminator='\n').writerows(buf)
    resumen = {'generado_utc': ahora, 'fuente': 'BTS Reporting Carrier On-Time Performance, 2011-01 a 2021-12 (132 archivos)',
               'version_datos': 'BTS-OTP-2011-2021/3.1.0', 'version_reglas': VERSION_REGLAS_NEGOCIO, 'archivos': len(inventario),
               'bytes': sum(i['bytes'] for i in inventario),
               'verificaciones': log}
    for nombre, contenido in (('manifiestos/SHA256SUMS', sums), ('manifiestos/inventario.csv', s.getvalue()),
                              ('manifiestos/verificacion.json', json.dumps(resumen, ensure_ascii=False, indent=1))):
        z.writestr(zipfile.ZipInfo(nombre, date_time=datetime.datetime.now().timetuple()[:6]), contenido,
                   compress_type=zipfile.ZIP_DEFLATED)
        (PKG / nombre).parent.mkdir(parents=True, exist_ok=True)
        (PKG / nombre).write_text(contenido, encoding='utf-8')
tmpzip.replace(ZIPF)

# ------------------------------------------------------------------ 5. Validación directa del ZIP (CRC + SHA-256 de cada miembro)
with zipfile.ZipFile(ZIPF) as z:
    nombres = z.namelist()
    distintos = 0
    for a, esperado in hashes.items():
        h = hashlib.sha256()
        with z.open(a) as m:                       # zipfile verifica el CRC al terminar de leer cada miembro
            for bloque in iter(lambda: m.read(1 << 22), b''):
                h.update(bloque)
        distintos += h.hexdigest() != esperado
ok(distintos == 0 and len(nombres) == len(hashes) + 3, f'ZIP íntegro: {len(nombres)} miembros, CRC y SHA-256 verificados')
zsha = sha256(ZIPF)
print(json.dumps({'zip': str(ZIPF), 'bytes': ZIPF.stat().st_size, 'miembros': len(nombres), 'sha256': zsha}, ensure_ascii=False))
(TMP / 'resultado_construccion.json').write_text(json.dumps({'zip': str(ZIPF), 'bytes': ZIPF.stat().st_size, 'miembros': len(nombres),
                                                            'sha256': zsha, 'verificaciones': log}, ensure_ascii=False, indent=1), encoding='utf-8')
