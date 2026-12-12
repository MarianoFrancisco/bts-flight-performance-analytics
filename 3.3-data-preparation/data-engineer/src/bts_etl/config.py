"""Carga de configuración (TOML, biblioteca estándar) y resolución de rutas."""
from pathlib import Path
import os
import tomllib

BASE = Path(__file__).resolve().parents[2]      # carpeta raíz del componente de Data Engineering


def cargar(nombre):
    with open(BASE / 'config' / nombre, 'rb') as f:
        return tomllib.load(f)


def _fusionar(a, b):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _fusionar(a[k], v)
        else:
            a[k] = v
    return a


ENTORNO = {'raw_csv': 'BTS_RAW_CSV', 'repo_equipo': 'BTS_REPO_EQUIPO'}
# Ejecuciones aisladas (p. ej. prueba integral en Docker sobre una base y carpetas separadas):
#   BTS_SALIDAS (staging/control en archivos), BTS_SALIDAS_EXPORT (Parquet/BI), BTS_PG_BASE, BTS_PG_PUERTO


def _psql(pg):
    """Ruta de psql: BTS_PSQL > configuración (si existe) > PATH. Permite ejecutar en otro equipo sin editar el código."""
    import shutil
    if os.environ.get('BTS_PSQL'):
        return os.environ['BTS_PSQL']
    if pg.get('psql') and Path(pg['psql']).exists():
        return pg['psql']
    return shutil.which('psql') or pg.get('psql', 'psql')


def cargar_todo():
    cfg = cargar('pipeline.toml')
    # config/local.toml (ignorado por Git): rutas y secretos propios del equipo (repo_equipo, raw_csv, pgpassfile).
    if (BASE / 'config' / 'local.toml').exists():
        _fusionar(cfg, cargar('local.toml'))
    for clave, var in ENTORNO.items():          # las variables de entorno tienen prioridad
        if os.environ.get(var):
            cfg['rutas'][clave] = os.environ[var]
    if os.environ.get('BTS_SALIDAS'):
        cfg['rutas']['salidas'] = os.environ['BTS_SALIDAS']
    if os.environ.get('BTS_SALIDAS_EXPORT'):
        cfg['salidas'] = {'parquet': os.environ['BTS_SALIDAS_EXPORT'] + '/parquet', 'bi': os.environ['BTS_SALIDAS_EXPORT'] + '/bi'}
    if os.environ.get('BTS_PG_BASE'):
        cfg['postgres']['base'] = os.environ['BTS_PG_BASE']
    if os.environ.get('BTS_PG_PUERTO'):
        cfg['postgres']['puerto'] = int(os.environ['BTS_PG_PUERTO'])      # sigue sujeto a puertos_prohibidos
    base_vals = {k: str((BASE / cfg['rutas'][k]).resolve()) for k in ENTORNO}
    rutas = {}
    for k, v in cfg['rutas'].items():
        v = v.format(**base_vals) if '{' in v else v
        rutas[k] = (BASE / v).resolve()
    cfg['postgres']['psql'] = _psql(cfg['postgres'])
    reglas = cargar('reglas_calidad.toml')
    return cfg, reglas, rutas
