"""Interfaz de línea de comandos (usar a través de `python -I ejecutar.py ...`).

  staging    --periodos 201101 [--forzar]        RAW -> staging en archivos (calidad incluida)
  estado                                         conciliación por periodo y restos de corridas
  cruces                                         coincidencias entre archivos (registros fuera de periodo)
  cargar     --periodos 201101 [--solo-preparar] carga transaccional en PostgreSQL (contenedor, 5433)
  verificar  --periodos 201101 [--solo-preparar] criterios de aceptación SQL (falla si no se cumplen)
  sql-staging                                    imprime el DDL de staging generado

`staging` exige periodos explícitos: no existe un modo "procesar todo" accidental.
"""
from pathlib import Path
import argparse
import json
import sys

from .config import cargar_todo, BASE
from .control import Bitacora, nuevo_id_ejecucion, limpiar_temporales, sha256_codigo, memoria_pico_proceso
from .inventario import periodo_de


def _rutas_por_periodo(raw):
    out = {}
    for p in Path(raw).iterdir():
        x = periodo_de(p.name)
        if x:
            out[x[2]] = p
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog='bts_etl')
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('staging'); s.add_argument('--periodos', nargs='+', type=int, required=True)
    s.add_argument('--forzar', action='store_true'); s.add_argument('--medir-memoria', action='store_true')
    s.add_argument('--omitir-limpieza', action='store_true',
                   help='no limpia restos .tmp-/.old- (obligatorio al lanzar varios procesos en paralelo: '
                        'la limpieza debe ejecutarse antes, una sola vez, con `limpiar`)')
    sub.add_parser('limpiar')
    sub.add_parser('estado'); sub.add_parser('cruces'); sub.add_parser('sql-staging')
    for nombre in ('cargar', 'verificar'):
        c = sub.add_parser(nombre); c.add_argument('--periodos', nargs='+', type=int, required=True)
        c.add_argument('--solo-preparar', action='store_true',
                       help='genera paquete/script/comando sin conectarse a PostgreSQL')
    # --- capas en PostgreSQL ---
    b = sub.add_parser('bd-inicializar')
    b.add_argument('--marcar-instancia-docker', action='store_true',
        help='base nueva en el contenedor: verifica que el servidor sea el Linux del contenedor y crea el marcador')
    for nombre in ('referencias', 'zonas', 'identidad', 'calidad-global', 'publica-generar', 'estado-capas'):
        sub.add_parser(nombre)
    ag = sub.add_parser('agregados'); ag.add_argument('--forzar', action='store_true')
    se = sub.add_parser('sellar', help='registra la huella de materializaciones anteriores al control de dependencias si se demuestra su vigencia')
    se.add_argument('--capa', required=True, choices=['curado'])
    dm = sub.add_parser('dimensiones'); dm.add_argument('--reconstruir', action='store_true',
        help='vacía dw (hechos, agregados, dimensiones) y reconstruye con claves deterministas; luego: hechos --todos --forzar')
    sub.add_parser('clima-estaciones')
    cp = sub.add_parser('clima-piloto'); cp.add_argument('--anio', type=int, default=2011)
    cp.add_argument('--mes', type=int, default=1); cp.add_argument('--aeropuertos', type=int, default=10)
    for nombre in ('curar', 'hechos', 'cargar-todo'):
        c = sub.add_parser(nombre); g = c.add_mutually_exclusive_group(required=True)
        g.add_argument('--periodos', nargs='+', type=int); g.add_argument('--todos', action='store_true')
        c.add_argument('--procesos', type=int, default=3); c.add_argument('--forzar', action='store_true')
        if nombre == 'cargar-todo':
            c.add_argument('--verificar-raw', action='store_true',
                           help='además del tamaño, compara el SHA-256 de cada CSV original con el registrado en su staging')
    a = ap.parse_args(argv)
    cfg, reglas, rutas = cargar_todo()
    dir_staging = rutas['salidas'] / 'staging'
    dir_control = rutas['salidas'] / 'control'

    if a.cmd in ('bd-inicializar', 'referencias', 'zonas', 'identidad', 'dimensiones', 'agregados', 'calidad-global',
                 'publica-generar', 'curar', 'hechos', 'cargar-todo', 'clima-estaciones', 'clima-piloto',
                 'estado-capas', 'sellar'):
        from .orquestador import ejecutar
        return ejecutar(a, cfg, reglas, rutas)

    if a.cmd == 'sql-staging':
        from .ddl import ddl_staging
        print(ddl_staging()); return 0

    if a.cmd == 'estado':
        for d in sorted(dir_staging.glob('periodo=*')):
            if '.tmp-' in d.name or '.old-' in d.name:
                print(d.name, 'RESTO DE CORRIDA INTERRUMPIDA (se resuelve en la próxima ejecución de staging)'); continue
            m = d / '_EXITO.json'
            print(d.name, json.loads(m.read_text(encoding='utf-8'))['conciliacion'] if m.exists() else 'SIN _EXITO')
        return 0

    if a.cmd == 'limpiar':
        dir_staging.mkdir(parents=True, exist_ok=True)
        print(json.dumps(limpiar_temporales(dir_staging), ensure_ascii=False, default=str)); return 0

    if a.cmd == 'cruces':
        from .cruces import cruzar
        r = cruzar(dir_staging)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0

    if a.cmd in ('cargar', 'verificar'):
        from .cargador_pg import cargar_periodo, verificar_periodo
        pg = cfg['postgres']
        man = rutas['manifiestos'] / 'manifiesto_raw_132.json'
        for p in a.periodos:
            d = dir_staging / f'periodo={p}'
            if a.cmd == 'cargar':
                r = cargar_periodo(d, dir_control, pg, man, ejecutar=not a.solo_preparar)
            else:
                r = verificar_periodo(d, pg, BASE / 'sql' / 'verificacion' / '01_verificar_carga_periodo.sql',
                                      ejecutar=not a.solo_preparar)
            print(json.dumps(r, ensure_ascii=False, default=str))
        return 0

    disponibles = _rutas_por_periodo(rutas['raw_csv'])
    faltan = [p for p in a.periodos if p not in disponibles]
    if faltan:
        ap.error(f'Periodos sin archivo RAW: {faltan}')
    from .pipeline import procesar_periodo
    bit = Bitacora(dir_control, nuevo_id_ejecucion())
    dir_staging.mkdir(parents=True, exist_ok=True)
    recuperacion = 'omitida (procesos paralelos)' if a.omitir_limpieza else limpiar_temporales(dir_staging)
    bit.ejecucion('iniciada', comando='staging', periodos=a.periodos, forzar=a.forzar,
                  version_reglas=reglas['version_reglas'], version_configuracion=cfg['version_configuracion'],
                  sha256_codigo=sha256_codigo(), recuperacion=recuperacion)
    resultados, fallos = [], 0
    for p in a.periodos:
        try:
            r = procesar_periodo(disponibles[p], dir_staging, reglas, cfg, bit, a.forzar, a.medir_memoria)
        except Exception as e:      # el error ya quedó en la bitácora; se continúa con el siguiente mes
            fallos += 1
            r = {'periodo': p, 'estado': 'fallido', 'error': str(e)}
        resultados.append(r)
        print(json.dumps(r, ensure_ascii=False), flush=True)
    pico = memoria_pico_proceso()
    bit.ejecucion('finalizada' if not fallos else 'finalizada_con_fallos', resultados=resultados,
                  memoria_pico_proceso_bytes=pico)
    print(f'id_ejecucion={bit.id} memoria_pico_proceso_MB={round(pico / 2**20, 1) if pico else None}')
    return 1 if fallos else 0


if __name__ == '__main__':
    sys.exit(main())
