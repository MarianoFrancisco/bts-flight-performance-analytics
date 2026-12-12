"""Comandos de las capas en PostgreSQL. Cada comando registra su ejecución y es reanudable."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import json
import time

from .bd import psql, consultar, validar_destino
from .control import nuevo_id_ejecucion, Bitacora, memoria_pico_proceso, verificar_raw_periodo
from . import transformar as T


def _periodos(a):
    return T.PERIODOS if a.todos else sorted(a.periodos)


MARCADOR_DOCKER = 'bts-grupo3-docker'


def inicializar(pg, marcar_docker=False):
    if marcar_docker:
        # El PostgreSQL nativo es Windows (5432, prohibido). El contenedor es Linux con PGDATA /var/lib/postgresql/data.
        fila = consultar(pg, "SELECT current_setting('data_directory'), version()", base=pg['base'])[0]
        if not fila[0].startswith('/var/lib/postgresql') or 'linux' not in fila[1].lower():
            raise RuntimeError(f'La instancia en {pg["puerto"]} no es el contenedor Docker del proyecto: {fila}. Abortado.')
        base = Path(__file__).resolve().parents[2] / 'sql' / 'ddl'
        psql(pg, archivo=base / '01_esquemas.sql', exigir_marcador=False)
        psql(pg, archivo=base / '02_control.sql', exigir_marcador=False)
        psql(pg, archivo=base / '90_marcador_docker.sql', exigir_marcador=False)
    validar_destino(pg)
    return T.aplicar_ddl(pg)


def cargar_todo(pg, rutas, cfg, periodos, procesos, forzar, verificar_raw=False):
    """Carga en paralelo los periodos con staging publicado cuyo staging vigente en la base no coincide.
    Antes de cargar compara cada CSV original con el registrado en su staging: por tamaño siempre y, con
    verificar_raw=True, también por SHA-256 (validación exhaustiva de integridad RAW)."""
    from .cargador_pg import cargar_periodo
    dir_staging = rutas['salidas'] / 'staging'; dir_control = rutas['salidas'] / 'control'
    man = rutas['manifiestos'] / 'manifiesto_raw_132.json'
    vigentes = {int(r[0]): r[1] for r in consultar(pg, 'SELECT periodo, clave_idempotencia FROM control.carga_periodo c '
                                                       'WHERE id = (SELECT max(id) FROM control.carga_periodo d WHERE d.periodo = c.periodo)')}
    pend, sin_staging = [], []
    for p in periodos:
        ex = dir_staging / f'periodo={p}' / '_EXITO.json'
        if not ex.exists():
            print(json.dumps({'periodo': p, 'estado': 'sin_staging'}))
            sin_staging.append(p); continue
        exito = json.loads(ex.read_text(encoding='utf-8'))
        clave = exito['clave_idempotencia']
        cal = dir_staging / f'periodo={p}' / f'calidad_{p}.json'
        # En modo exhaustivo (--verificar-raw) un CSV o metadatos ausentes/inválidos detienen la carga con error.
        motivo = verificar_raw_periodo(rutas['raw_csv'], p, cal, verificar_raw)
        if motivo:                                                             # RAW actualizado invalida el staging
            print(json.dumps({'periodo': p, 'estado': 'raw_modificado', 'motivo': motivo}))
            sin_staging.append(p); continue
        if not forzar and vigentes.get(p) == clave:
            continue
        pend.append(p)
    T.verificar_capacidad(cfg, 0.4 * len(pend))
    res = {p: 'ERROR: sin staging publicado' for p in sin_staging}
    def uno(p):
        t0 = time.monotonic()
        r = cargar_periodo(dir_staging / f'periodo={p}', dir_control, pg, man)
        return {**r, 'segundos': round(time.monotonic() - t0, 1)}
    with ThreadPoolExecutor(max_workers=procesos) as ex:
        futs = {ex.submit(uno, p): p for p in pend}
        for f in as_completed(futs):
            p = futs[f]
            try:
                r = f.result(); res[p] = r['segundos']
                print(json.dumps({'capa': 'staging_pg', 'periodo': p, 'estado': 'exitoso', **r}, default=str), flush=True)
            except Exception as e:
                res[p] = f'ERROR {e}'
                print(json.dumps({'capa': 'staging_pg', 'periodo': p, 'estado': 'fallido', 'error': str(e)[-600:]}), flush=True)
    return {'pendientes': len(pend), 'omitidos_vigentes': len(periodos) - len(pend), 'resultados': res}


def ejecutar(a, cfg, reglas, rutas):
    pg = cfg['postgres']
    id_ej = nuevo_id_ejecucion()
    bit = Bitacora(rutas['salidas'] / 'control', id_ej)
    bit.ejecucion('iniciada', comando=a.cmd)
    t0 = time.monotonic()
    try:
        if a.cmd == 'bd-inicializar':
            r = inicializar(pg, a.marcar_instancia_docker)
        elif a.cmd == 'referencias':
            r = T.cargar_referencias(pg, rutas, id_ej)
        elif a.cmd == 'zonas':
            r = T.calcular_zonas(pg, id_ej)
        elif a.cmd == 'identidad':
            r = T.identidad_global(pg, id_ej)
        elif a.cmd == 'curar':
            r = T.curar(pg, cfg, _periodos(a), a.procesos, a.forzar, id_ej)
        elif a.cmd == 'dimensiones':
            if a.reconstruir:
                T.reconstruir_dimensiones(pg, id_ej)
            r = T.dimensiones(pg, id_ej)
        elif a.cmd == 'hechos':
            r = T.hechos(pg, cfg, _periodos(a), a.procesos, a.forzar, id_ej)
        elif a.cmd == 'agregados':
            r = T.agregados(pg, a.forzar, id_ej)
        elif a.cmd == 'calidad-global':
            r = T.sql_global(pg, '60_calidad_global.sql', 'calidad_global', id_ej, una_transaccion=False)
        elif a.cmd == 'publica-generar':
            from .publicacion import escribir_ddl_publica
            r = escribir_ddl_publica(rutas)
        elif a.cmd == 'clima-estaciones':
            from .clima import cargar_estaciones
            r = cargar_estaciones(pg, Path(rutas['salidas']).parent / 'datos_externos' / 'noaa')
            T.registrar(pg, 'clima_estaciones', r, id_ej)
        elif a.cmd == 'clima-piloto':
            from .clima import piloto
            r = piloto(pg, Path(rutas['salidas']).parent / 'datos_externos' / 'noaa', a.anio, a.mes, a.aeropuertos)
            T.registrar(pg, 'clima_piloto', r, id_ej)
        elif a.cmd == 'cargar-todo':
            r = cargar_todo(pg, rutas, cfg, _periodos(a), a.procesos, a.forzar, getattr(a, 'verificar_raw', False))
        elif a.cmd == 'estado-capas':
            from .dependencias import estado
            r = estado(pg, T.VERSION_REGLAS_NEGOCIO)
        elif a.cmd == 'sellar':
            from .sellado import sellar
            r = sellar(pg, a.capa, id_ej)
        fallos = isinstance(r, dict) and any(str(v).startswith('ERROR') for v in
                                             (r.get('procesados') or r.get('resultados') or {}).values())
        bit.ejecucion('finalizada_con_fallos' if fallos else 'finalizada', resultado=r,
                      segundos=round(time.monotonic() - t0, 1), memoria_pico_proceso_bytes=memoria_pico_proceso())
        print(json.dumps({'id_ejecucion': id_ej, 'comando': a.cmd, 'resultado': r}, ensure_ascii=False, default=str, indent=1))
        return 1 if fallos else 0
    except Exception as e:
        bit.ejecucion('fallida', error=str(e)[-2000:])
        raise
