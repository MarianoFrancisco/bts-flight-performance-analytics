"""Acceso protegido a la base del proyecto mediante el cliente `psql` (sin dependencias externas).

Toda conexión pasa por aquí. Protecciones:
  1) host/puerto/base/usuario explícitos desde config; se eliminan PGHOST/PGPORT/... del entorno;
  2) puerto prohibido (5432 = PostgreSQL nativo) y host no local -> excepción antes de conectar;
  3) toda sesión de escritura empieza afirmando un marcador de `control.instancia` aceptado; el nativo
     no tiene ese esquema, así que la sesión aborta antes de escribir (ON_ERROR_STOP);
  4) la contraseña nunca está en el código: PGPASSFILE (config/local.toml, fuera de Git) o pgpass.conf.
"""
from pathlib import Path
import os
import subprocess
import time

HOSTS_LOCALES = {'127.0.0.1', 'localhost', '::1'}


class DestinoNoPermitido(RuntimeError):
    pass


def validar_destino(pg):
    puerto = int(pg['puerto'])
    if puerto in {int(p) for p in pg.get('puertos_prohibidos', [5432])}:
        raise DestinoNoPermitido(f'Puerto {puerto} prohibido (PostgreSQL nativo). Use la instancia del proyecto (5433).')
    if pg['host'] not in HOSTS_LOCALES:
        raise DestinoNoPermitido(f'Host no local: {pg["host"]}')
    if not pg.get('marcadores_aceptados'):
        raise DestinoNoPermitido('Sin marcadores de instancia configurados')
    return puerto


def entorno(pg):
    env = os.environ.copy()
    for k in ('PGHOST', 'PGPORT', 'PGDATABASE', 'PGUSER', 'PGSERVICE', 'PGHOSTADDR', 'PGOPTIONS'):
        env.pop(k, None)
    if pg.get('pgpassfile'):
        env['PGPASSFILE'] = str(pg['pgpassfile'])
    env['PGCLIENTENCODING'] = 'UTF8'
    return env


def argumentos(pg, base=None):
    validar_destino(pg)
    return ['-h', pg['host'], '-p', str(int(pg['puerto'])), '-d', base or pg['base'], '-U', pg['usuario'], '-w']


def _lit(s):
    return "'" + str(s).replace("'", "''") + "'"


def sql_marcador(pg):
    arr = ', '.join(_lit(m) for m in pg['marcadores_aceptados'])
    return (f"SELECT control.afirmar(EXISTS (SELECT 1 FROM control.instancia WHERE id = ANY (ARRAY[{arr}])), "
            f"'instancia del proyecto verificada (marcador aceptado; no es el PostgreSQL nativo)');")


def psql(pg, sql=None, archivo=None, base=None, variables=None, una_transaccion=True, exigir_marcador=True,
         capturar=True, entrada=None, timeout=None):
    """Ejecuta SQL (texto y/o archivo) con ON_ERROR_STOP. Devuelve (stdout, segundos). Lanza si rc != 0."""
    cmd = [pg.get('psql', 'psql'), '-X', '-v', 'ON_ERROR_STOP=1', '-q', '-A', '-t', '-F', '\t']
    if una_transaccion:
        cmd.append('-1')
    cmd += argumentos(pg, base)
    for k, v in (variables or {}).items():
        cmd += ['-v', f'{k}={v}']
    partes = []
    if exigir_marcador:
        partes.append(sql_marcador(pg))
    if sql:
        partes.append(sql)
    script = '\n'.join(partes)
    if archivo:
        script += f"\n\\i {_lit(Path(archivo).resolve().as_posix())}\n"
    t0 = time.monotonic()
    if entrada is not None:
        raise ValueError('use copiar_desde para flujos de datos')
    r = subprocess.run(cmd, input=script, text=True, encoding='utf-8', capture_output=capturar,
                       env=entorno(pg), timeout=timeout)
    seg = round(time.monotonic() - t0, 2)
    if r.returncode != 0:
        raise RuntimeError(f'psql código {r.returncode}: {(r.stderr or "")[-3000:]}')
    return (r.stdout or ''), seg


def consultar(pg, sql, base=None):
    """SELECT de solo lectura -> lista de tuplas de texto (sin marcador: también sirve para diagnosticar)."""
    out, _ = psql(pg, sql, base=base, una_transaccion=False, exigir_marcador=False)
    return [tuple(l.split('\t')) for l in out.splitlines() if l]


def copiar_desde(pg, script, flujo_binario, base=None, chunk=1024 * 1024):
    """Ejecuta `script` (que contiene un \\copy ... FROM pstdin) alimentando `flujo_binario`. Una transacción."""
    cmd = [pg.get('psql', 'psql'), '-X', '-q', '-1', '-v', 'ON_ERROR_STOP=1'] + argumentos(pg, base)
    import tempfile
    with tempfile.NamedTemporaryFile('w', suffix='.sql', delete=False, encoding='utf-8') as f:
        f.write(sql_marcador(pg) + '\n' + script)
        ruta = f.name
    try:
        t0 = time.monotonic()
        with subprocess.Popen(cmd + ['-f', ruta], stdin=subprocess.PIPE, env=entorno(pg)) as proc:
            try:
                while True:
                    b = flujo_binario.read(chunk)
                    if not b:
                        break
                    proc.stdin.write(b)
            except BrokenPipeError:
                pass
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
            rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f'psql terminó con código {rc}: transacción revertida')
        return round(time.monotonic() - t0, 2)
    finally:
        os.unlink(ruta)


def copiar_hacia(pg, consulta, destino_binario, base=None, formato='FORMAT csv, HEADER true'):
    """\\copy (consulta) TO STDOUT -> escribe en destino_binario (solo lectura; sin transacción de escritura)."""
    cmd = [pg.get('psql', 'psql'), '-X', '-q', '-v', 'ON_ERROR_STOP=1'] + argumentos(pg, base) + [
        '-c', f'\\copy ({consulta}) TO STDOUT WITH ({formato})']
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, env=entorno(pg)) as proc:
        while True:
            b = proc.stdout.read(1024 * 1024)
            if not b:
                break
            destino_binario.write(b)
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f'psql (exportación) código {rc}')
