"""Carga idempotente de un periodo en PostgreSQL (cliente psql + COPY), en UNA transacción.

Qué se carga (todo o nada, `psql -1`):
  control.archivo_fuente   procedencia del CSV (UPSERT por periodo)
  control.ejecucion        corrida que produjo el staging (UPSERT por id_ejecucion, desde la bitácora)
  staging.vuelos_pAAAAMM   TRUNCATE + COPY (datos)
  calidad.hallazgo_pAAAAMM TRUNCATE + COPY (hallazgos fila a fila)
  calidad.resultado_regla  DELETE del periodo + INSERT (agregados por regla y columna)
  calidad.resumen_periodo  UPSERT (calidad_AAAAMM.json completo)
  control.carga_periodo    INSERT (historial) + aserciones: si algo no cuadra -> ROLLBACK
Reprocesar el mismo periodo reemplaza sus filas: no duplica.

Protección del PostgreSQL nativo (puerto 5432):
  1) host/puerto/base/usuario se pasan explícitamente desde config/pipeline.toml [postgres]
     (se ignoran PGHOST/PGPORT del entorno, cuyo puerto por defecto en libpq es 5432);
  2) se rechaza cualquier puerto de `puertos_prohibidos` y cualquier host no local;
  3) la primera sentencia exige un marcador de control.instancia aceptado (config: marcadores_aceptados),
     que solo existe en la base del proyecto: en el servidor nativo la transacción aborta antes de escribir;
  4) inmediatamente antes del COPY se recalcula el SHA-256 del staging y se compara con _EXITO.json.
La contraseña se toma de PGPASSWORD o de pgpass.conf; nunca del código.
"""
from pathlib import Path
import csv
import gzip
import json
import os
import shutil
import subprocess

from .pipeline import CABECERA_STAGING

from .bd import HOSTS_LOCALES, DestinoNoPermitido, validar_destino, sql_marcador
from .bd import entorno as entorno_psql, argumentos as argumentos_conexion
from .control import sha256_archivo


def _lit(s):
    return "'" + str(s).replace("'", "''") + "'"


def _ruta(p):
    return _lit(Path(p).resolve().as_posix())


def preparar_paquete(dir_periodo, dir_control, manifiesto=None):
    """Escribe en `dir_periodo/_carga/` los CSV pequeños que psql leerá con \\copy. Devuelve metadatos."""
    d = Path(dir_periodo)
    exito = json.loads((d / '_EXITO.json').read_text(encoding='utf-8'))
    p = int(exito['periodo'])
    cal = json.loads((d / f'calidad_{p}.json').read_text(encoding='utf-8'))
    paq = d / '_carga'
    if paq.exists():
        shutil.rmtree(paq)
    paq.mkdir()
    # Procedencia
    man = {}
    if manifiesto and Path(manifiesto).exists():
        man = next((r for r in json.loads(Path(manifiesto).read_text(encoding='utf-8'))['archivos']
                    if r.get('periodo') == p), {})
    if man and man.get('sha256') != cal['sha256_fuente']:
        raise RuntimeError(f'El SHA del manifiesto no coincide con el del staging para {p}')
    with open(paq / 'archivo_fuente.csv', 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow([p, p // 100, p % 100, cal['archivo'], cal['bytes_fuente'], cal['sha256_fuente'],
                                man.get('lineas_fisicas', ''), man.get('cabecera_sha256', ''),
                                man.get('fuente', 'BTS TranStats — Reporting Carrier On-Time Performance (1987-present)')])
    # Ejecución (desde la bitácora JSONL)
    eventos = []
    bit = Path(dir_control) / 'ejecuciones.jsonl'
    if bit.exists():
        eventos = [json.loads(x) for x in bit.read_text(encoding='utf-8').splitlines() if x.strip()]
    ev = [e for e in eventos if e.get('id_ejecucion') == exito['id_ejecucion']]
    ini = next((e for e in ev if e['estado'] == 'iniciada'), {})
    fin = next((e for e in reversed(ev) if e['estado'] != 'iniciada'), {})
    with open(paq / 'ejecucion.csv', 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow([exito['id_ejecucion'], ini.get('comando', ''), cal['version_codigo'], cal['sha256_codigo'],
                                cal['version_reglas'], cal['version_configuracion'], ini.get('momento_utc', ''),
                                fin.get('momento_utc', ''), fin.get('estado', 'desconocida'),
                                json.dumps({'periodos': ini.get('periodos'), 'python': ini.get('python')}, ensure_ascii=False)])
    # Hallazgos (descomprimidos) y reglas
    with gzip.open(d / f'hallazgos_{p}.csv.gz', 'rb') as src, open(paq / 'hallazgos.csv', 'wb') as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)
    with open(paq / 'hallazgos.csv', encoding='utf-8') as f:
        n_hall = sum(1 for _ in f) - 1
    with open(d / f'reglas_{p}.csv', newline='', encoding='utf-8') as f:
        reglas = list(csv.DictReader(f))
    with open(paq / 'reglas.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        for r in reglas:
            w.writerow([p, r['regla'], r['columna'], r['evaluados'], r['incumplimientos'], r['hallazgos_escritos']])
    with open(paq / 'resumen.csv', 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow([p, exito['id_ejecucion'], json.dumps(cal, ensure_ascii=False)])
    return {'periodo': p, 'exito': exito, 'cal': cal, 'paquete': paq, 'hallazgos': n_hall, 'reglas': len(reglas)}


def script_carga(meta, pg):
    p = int(meta['periodo']); ex = meta['exito']; paq = meta['paquete']
    cols = ', '.join(CABECERA_STAGING)
    esperadas = int(ex['conciliacion']['staging'])
    return f"""\\set ON_ERROR_STOP on
-- 0) Protección: solo la base del proyecto tiene un marcador aceptado.
{sql_marcador(pg)}
-- 1) Procedencia y ejecución
CREATE TEMP TABLE t_archivo (LIKE control.archivo_fuente INCLUDING DEFAULTS) ON COMMIT DROP;
ALTER TABLE t_archivo DROP COLUMN registrado_utc;
\\copy t_archivo FROM {_ruta(paq / 'archivo_fuente.csv')} WITH (FORMAT csv)
INSERT INTO control.archivo_fuente (periodo, anio, mes, archivo, bytes, sha256, lineas_fisicas, cabecera_sha256, fuente)
SELECT * FROM t_archivo
ON CONFLICT (periodo) DO UPDATE SET archivo = EXCLUDED.archivo, bytes = EXCLUDED.bytes, sha256 = EXCLUDED.sha256,
  lineas_fisicas = EXCLUDED.lineas_fisicas, cabecera_sha256 = EXCLUDED.cabecera_sha256, fuente = EXCLUDED.fuente,
  registrado_utc = now();
CREATE TEMP TABLE t_ejecucion (LIKE control.ejecucion) ON COMMIT DROP;
\\copy t_ejecucion FROM {_ruta(paq / 'ejecucion.csv')} WITH (FORMAT csv)
INSERT INTO control.ejecucion SELECT * FROM t_ejecucion
ON CONFLICT (id_ejecucion) DO UPDATE SET fin_utc = EXCLUDED.fin_utc, estado = EXCLUDED.estado, detalle = EXCLUDED.detalle;
-- 2) Staging (reemplazo idempotente de la partición del mes)
CREATE TABLE IF NOT EXISTS staging.vuelos_p{p} PARTITION OF staging.vuelos FOR VALUES IN ({p});
TRUNCATE staging.vuelos_p{p};
\\copy staging.vuelos ({cols}) FROM pstdin WITH (FORMAT csv, HEADER true)
-- 3) Hallazgos fila a fila (FORCE_NOT_NULL: en reglas de registro la columna es '' y no NULL)
CREATE TABLE IF NOT EXISTS calidad.hallazgo_p{p} PARTITION OF calidad.hallazgo FOR VALUES IN ({p});
TRUNCATE calidad.hallazgo_p{p};
\\copy calidad.hallazgo (periodo, registro_ordinal, regla, columna, valor) FROM {_ruta(paq / 'hallazgos.csv')} WITH (FORMAT csv, HEADER true, FORCE_NOT_NULL (columna))
-- 4) Resultados agregados por regla
DELETE FROM calidad.resultado_regla WHERE periodo = {p};
CREATE TEMP TABLE t_reglas (periodo integer, regla text, columna text, evaluados bigint, incumplimientos bigint,
                            hallazgos_escritos bigint) ON COMMIT DROP;
\\copy t_reglas FROM {_ruta(paq / 'reglas.csv')} WITH (FORMAT csv)
INSERT INTO calidad.resultado_regla (periodo, regla, columna, evaluados, incumplimientos, hallazgos_escritos, version_reglas, id_ejecucion)
SELECT periodo, regla, coalesce(columna, ''), evaluados, incumplimientos, hallazgos_escritos,
       {_lit(meta['cal']['version_reglas'])}, {_lit(ex['id_ejecucion'])} FROM t_reglas;
-- 5) Resumen completo
CREATE TEMP TABLE t_resumen (periodo integer, id_ejecucion text, contenido jsonb) ON COMMIT DROP;
\\copy t_resumen FROM {_ruta(paq / 'resumen.csv')} WITH (FORMAT csv)
INSERT INTO calidad.resumen_periodo SELECT * FROM t_resumen
ON CONFLICT (periodo) DO UPDATE SET id_ejecucion = EXCLUDED.id_ejecucion, contenido = EXCLUDED.contenido;
-- 6) Historial y conciliación (cualquier fallo revierte TODO)
INSERT INTO control.carga_periodo (periodo, id_ejecucion, sha256_fuente, clave_idempotencia, filas_esperadas, filas_cargadas,
                                   hallazgos_esperados, hallazgos_cargados, reglas_esperadas, reglas_cargadas)
SELECT {p}, {_lit(ex['id_ejecucion'])}, {_lit(ex['sha256_fuente'])}, {_lit(ex['clave_idempotencia'])},
       {esperadas}, (SELECT count(*) FROM staging.vuelos_p{p}),
       {int(meta['hallazgos'])}, (SELECT count(*) FROM calidad.hallazgo_p{p}),
       {int(meta['reglas'])}, (SELECT count(*) FROM calidad.resultado_regla WHERE periodo = {p});
SELECT control.afirmar(filas_cargadas = filas_esperadas, 'staging {p}: filas cargadas = ' || filas_esperadas),
       control.afirmar(hallazgos_cargados = hallazgos_esperados, 'hallazgos {p} completos'),
       control.afirmar(reglas_cargadas = reglas_esperadas, 'reglas {p} completas')
FROM control.carga_periodo WHERE periodo = {p} ORDER BY id DESC LIMIT 1;
"""


def cargar_periodo(dir_periodo, dir_control, pg, manifiesto=None, ejecutar=True):
    validar_destino(pg)
    meta = preparar_paquete(dir_periodo, dir_control, manifiesto)
    p = meta['periodo']
    script = Path(dir_periodo) / '_carga' / f'carga_{p}.sql'
    script.write_text(script_carga(meta, pg), encoding='utf-8')
    cmd = [pg.get('psql', 'psql'), '-X', '-q', '-1', '-v', 'ON_ERROR_STOP=1'] + argumentos_conexion(pg) + ['-f', str(script)]
    if not ejecutar:
        return {'periodo': p, 'script': str(script), 'comando': cmd}
    if shutil.which(cmd[0]) is None and not Path(cmd[0]).exists():
        raise FileNotFoundError(f'No se encontró psql: {cmd[0]}')
    verificar_hash_antes_de_copy(dir_periodo, meta)
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, env=entorno_psql(pg)) as proc:
        with gzip.open(Path(dir_periodo) / f'staging_{p}.csv.gz', 'rb') as src:
            try:
                shutil.copyfileobj(src, proc.stdin, 1024 * 1024)
            except BrokenPipeError:
                pass                       # psql abortó (p. ej., marcador ausente): el código de salida lo informa
        try:
            proc.stdin.close()
        except BrokenPipeError:
            pass
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f'psql terminó con código {rc} al cargar {p}: transacción revertida, nada se escribió')
    return {'periodo': p, 'filas': meta['exito']['conciliacion']['staging'], 'hallazgos': meta['hallazgos'],
            'reglas': meta['reglas']}


def verificar_hash_antes_de_copy(dir_periodo, meta):
    """Recalcula el SHA-256 del staging justo antes del COPY y lo compara con _EXITO.json."""
    dir_periodo = Path(dir_periodo); p = meta['periodo']
    nombre = f'staging_{p}.csv.gz'
    if sha256_archivo(dir_periodo / nombre) != meta['exito']['artefactos'][nombre]['sha256']:
        raise RuntimeError(f'{nombre}: SHA-256 distinto del registrado en _EXITO.json; carga abortada')
    return True


def verificar_periodo(dir_periodo, pg, script_sql, ejecutar=True):
    """Ejecuta sql/verificacion/01_verificar_carga_periodo.sql; psql devuelve != 0 si una aserción falla."""
    exito = json.loads((Path(dir_periodo) / '_EXITO.json').read_text(encoding='utf-8'))
    cal = json.loads((Path(dir_periodo) / f'calidad_{exito["periodo"]}.json').read_text(encoding='utf-8'))
    c = cal['contextos']; ide = cal.get('identificacion', {})
    vars_ = {'periodo': exito['periodo'], 'esperadas': exito['conciliacion']['staging'],
             'regulares': c['regular'], 'cancelados': c['cancelado'], 'desviados': c['desviado'],
             'contradictorios': c['cancelado_y_desviado'],
             'exactos': ide.get('duplicados_exactos_excedentes', 0) + ide.get('duplicados_exactos_excedentes_clave_incompleta', 0),
             'grupos_clave': ide.get('grupos_clave_repetida', 0)}
    cmd = [pg.get('psql', 'psql'), '-X', '-v', 'ON_ERROR_STOP=1'] + argumentos_conexion(pg)
    for k, v in vars_.items():
        cmd += ['-v', f'{k}={int(v)}']
    cmd += ['-f', str(script_sql)]
    if not ejecutar:
        return {'comando': cmd, 'variables': vars_}
    rc = subprocess.run(cmd, env=entorno_psql(pg)).returncode
    if rc != 0:
        raise RuntimeError(f'Verificación fallida para {exito["periodo"]} (psql código {rc})')
    return {'periodo': exito['periodo'], 'verificacion': 'superada'}
