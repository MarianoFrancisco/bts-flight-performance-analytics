"""Genera resultados/evidencias/resultados_docker.json (cifras de la evaluación técnica) desde la base y los registros.
Todo valor proviene de una consulta o de un archivo de registro: no se escribe ninguna cifra a mano.
Uso: python -I herramientas/generar_resultados.py
"""
from pathlib import Path
import csv
import glob
import json
import re
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'src'))
from bts_etl.config import cargar_todo
from bts_etl.bd import consultar

cfg, _, rutas = cargar_todo()
pg = cfg['postgres']


def q(sql):
    return consultar(pg, sql)


def j(sql):
    r = q(sql)
    return json.loads(r[0][0]) if r and r[0][0] else None


res = {}
# Staging (archivos)
exitos = [json.loads(Path(p).read_text(encoding='utf-8')) for p in glob.glob(str(rutas['salidas'] / 'staging' / 'periodo=*' / '_EXITO.json'))]
cal = [json.loads(Path(p).read_text(encoding='utf-8')) for p in glob.glob(str(rutas['salidas'] / 'staging' / 'periodo=*' / 'calidad_*.json'))]
res['staging_archivos'] = {'periodos': len(exitos), 'leidos': sum(e['conciliacion']['leidos'] for e in exitos),
                           'staging': sum(e['conciliacion']['staging'] for e in exitos),
                           'rechazados': sum(e['conciliacion']['rechazados'] for e in exitos),
                           'segundos_por_mes_media': round(sum(c['segundos'] for c in cal) / max(len(cal), 1), 1),
                           'bytes_staging_gz': sum(a['bytes'] for e in exitos for n, a in e['artefactos'].items() if n.startswith('staging_'))}
picos = []
for p in glob.glob(str(BASE / 'resultados' / 'logs' / 'staging_g*.log')):
    m = re.findall(r'memoria_pico_proceso_MB=([\d.]+)', Path(p).read_text(encoding='utf-8', errors='replace'))
    picos += [float(x) for x in m]
res['staging_archivos']['memoria_pico_por_proceso_mb'] = max(picos) if picos else None
ini = (BASE / 'resultados' / 'logs' / 'staging_inicio.txt')
res['staging_archivos']['inicio_fin_local'] = ini.read_text().split() if ini.exists() else None

# Tiempos de transformación por capa
res['transformaciones'] = {r[0]: {'periodos': int(r[1]), 'filas': int(r[2]) if r[2] else 0} for r in q(
    "SELECT capa, count(*), sum(filas_salida) FROM control.v_transformacion_vigente GROUP BY 1 ORDER BY 1")}
res['cargas_staging_pg'] = dict(zip(['periodos', 'filas'], (int(x) for x in q(
    'SELECT count(*), sum(filas_cargadas) FROM control.v_carga_vigente')[0])))
cadenas = sorted(glob.glob(str(BASE / 'resultados' / 'logs' / 'cadena_*' / 'tiempos.txt')))
pasos = {}
for c in cadenas:
    for linea in Path(c).read_text(encoding='utf-8').splitlines():
        m = re.match(r'(\S+) (FIN|FALLO) (\S+) (\d+) s', linea)
        if m:
            pasos[m.group(3)] = {'estado': m.group(2), 'segundos': int(m.group(4)), 'fin_utc': m.group(1)}
res['tiempos_cadena'] = pasos

# Poblaciones y controles
ult = q("SELECT id_ejecucion FROM calidad.control_global ORDER BY registrado_utc DESC LIMIT 1")
if ult:
    ide = ult[0][0]
    res['controles_globales'] = {r[0]: {'clase': r[1], 'estado': r[2], 'resultado': json.loads(r[3])}
                                 for r in q(f"SELECT control, clase, estado, resultado::text FROM calidad.control_global "
                                            f"WHERE id_ejecucion = '{ide}' ORDER BY control")}
    res['id_ejecucion_controles'] = ide
res['kpis_global'] = dict(zip([c for c in ['k01', 'k02', 'k03', 'k04', 'k05', 'k06', 'k07', 'k08', 'k09', 'k10', 'k11', 'k12', 'k13',
                                           'k14', 'k15', 'k17', 'k18', 'k19', 'k21', 'k22']],
                              q('SELECT k01, k02, k03, k04, k05, k06, k07, k08, k09, k10, k11, k12, k13, k14, k15, k17, k18, k19, k21, k22 '
                                'FROM publica.v_kpi_global_detalle')[0]))
res['k16_causas_total'] = {r[0]: r[1] for r in q("""SELECT causa, 100 * sum(minutos)::numeric / sum(sum(minutos)) OVER ()
                                                   FROM dw.agg_causas_mensual GROUP BY causa""")}
res['k20_cancelacion_por_motivo'] = q("""SELECT 100 * sum(n_cancel_a)::numeric / sum(n_cancelados), 100 * sum(n_cancel_b)::numeric / sum(n_cancelados),
       100 * sum(n_cancel_c)::numeric / sum(n_cancelados), 100 * sum(n_cancel_d)::numeric / sum(n_cancelados) FROM dw.agg_ruta_mensual""")[0]

# Espacio
res['espacio'] = {r[0]: {'tabla_mb': round(int(r[1]) / 2**20, 1), 'indices_mb': round(int(r[2]) / 2**20, 1), 'total_mb': round(int(r[3]) / 2**20, 1)}
                  for r in q("""SELECT n.nspname || '.' || c.relname,
                    sum(pg_table_size(p.oid)), sum(pg_indexes_size(p.oid)), sum(pg_total_relation_size(p.oid))
                    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                    JOIN LATERAL (SELECT c.oid UNION ALL SELECT i.inhrelid FROM pg_inherits i WHERE i.inhparent = c.oid) p(oid) ON true
                    WHERE n.nspname IN ('staging','curado','dw','calidad','ref','control','clima') AND c.relkind IN ('r','p')
                      AND NOT c.relispartition GROUP BY 1 HAVING sum(pg_total_relation_size(p.oid)) > 1048576 ORDER BY 4 DESC""")}
res['base_datos_mb'] = round(int(q("SELECT pg_database_size('bts_vuelos')")[0][0]) / 2**20, 1)
res['filas_dw'] = {r[0]: int(r[1]) for r in q("""SELECT 'dim_aerolinea', count(*) FROM dw.dim_aerolinea UNION ALL SELECT 'dim_aeropuerto', count(*) FROM dw.dim_aeropuerto
   UNION ALL SELECT 'dim_ruta', count(*) FROM dw.dim_ruta UNION ALL SELECT 'dim_fecha', count(*) FROM dw.dim_fecha
   UNION ALL SELECT 'fact_desvio_aterrizaje', count(*) FROM dw.fact_desvio_aterrizaje UNION ALL SELECT 'agg_ruta_mensual', count(*) FROM dw.agg_ruta_mensual
   UNION ALL SELECT 'agg_distribucion_mensual', count(*) FROM dw.agg_distribucion_mensual UNION ALL SELECT 'agg_causas_mensual', count(*) FROM dw.agg_causas_mensual
   UNION ALL SELECT 'agg_mediana', count(*) FROM dw.agg_mediana UNION ALL SELECT 'agg_segmentos_mensual', count(*) FROM dw.agg_segmentos_mensual""")}

# Monitor de recursos
mon = BASE / 'resultados' / 'logs' / 'recursos.csv'
if mon.exists():
    filas = [r for r in csv.DictReader(open(mon, encoding='ascii')) if r.get('pg_proyecto_mb', '').isdigit()]
    res['recursos_monitor'] = {'muestras': len(filas), 'desde': filas[0]['utc'] if filas else None, 'hasta': filas[-1]['utc'] if filas else None,
                               'pg_memoria_max_mb': max(int(r['pg_proyecto_mb']) for r in filas),
                               'python_memoria_max_mb': max(int(r['python_mb']) for r in filas),
                               'wal_max_mb': max(int(r['wal_mb']) for r in filas), 'pgsql_tmp_max_mb': max(int(r['pgsql_tmp_mb']) for r in filas),
                               'e_libre_min_gb': min(float(r['e_libre_gb']) for r in filas), 'c_libre_min_gb': min(float(r['c_libre_gb']) for r in filas),
                               'd_libre_min_gb': min(float(r['d_libre_gb']) for r in filas)}
# Exportaciones
for cons in ('descriptivo', 'predictivo'):
    p = BASE / cfg['salidas']['parquet'] / cons / '_manifiesto.json'
    if p.exists():
        m = json.loads(p.read_text(encoding='utf-8'))
        res[f'parquet_{cons}'] = {'archivos': len(m['archivos']), 'filas': sum(a['filas'] for a in m['archivos'].values()),
                                  'bytes': sum(a['bytes'] for a in m['archivos'].values()),
                                  'segundos': round(sum(a.get('segundos', 0) for a in m['archivos'].values()), 1)}
p = BASE / 'salidas' / 'bi' / '_manifiesto.json'
if p.exists():
    m = json.loads(p.read_text(encoding='utf-8'))
    res['bi'] = {'objetos': len(m['archivos']), 'bytes_csv_gz': sum(a['csv_gz_bytes'] for a in m['archivos']),
                 'bytes_parquet': sum(a['parquet_bytes'] for a in m['archivos'])}
res['clima'] = {r[0]: json.loads(r[1]) for r in q("""SELECT capa, detalle::text FROM control.transformacion_periodo t
    WHERE capa IN ('clima_estaciones', 'clima_piloto') AND id = (SELECT max(id) FROM control.transformacion_periodo u WHERE u.capa = t.capa)""")}

destino = BASE / 'resultados' / 'evidencias' / (sys.argv[1] if len(sys.argv) > 1 else 'resultados_docker.json')
destino.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
print(destino, len(json.dumps(res)))
