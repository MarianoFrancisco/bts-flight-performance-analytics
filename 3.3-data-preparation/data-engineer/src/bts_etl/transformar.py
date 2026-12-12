"""Orquestación de las capas en PostgreSQL (versión 3): referencias, identidad global, curado, dimensiones,
hechos, agregados y calidad global. Cada paso es idempotente y queda registrado en `control`.

Procesamiento por lotes recuperable: el curado y los hechos se construyen por periodo en transacciones
independientes; si una ejecución se interrumpe, los periodos ya confirmados no se repiten (salvo --forzar).
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import io
import json
import shutil
import time

from . import VERSION_CODIGO
from .bd import psql, consultar, copiar_desde
from .config import BASE
from .control import nuevo_id_ejecucion, ahora
from .esquema import COLUMNAS, MEDIDAS, nombre_sql
from . import referencias as R

VERSION_REGLAS_NEGOCIO = 'RD-1.1'          # contrato del Data Administrator v1.1
SQL = BASE / 'sql'
DDL_ORDEN = ['01_esquemas.sql', '02_control.sql', '03_calidad.sql', '04_staging.sql', '05_semillas_calidad.sql',
             '06_ref.sql', '07_curado.sql', '08_dw.sql', '09_publica.sql', '10_clima.sql']
PERIODOS = [a * 100 + m for a in range(2011, 2022) for m in range(1, 13)]


class CapacidadInsuficiente(RuntimeError):
    pass


def verificar_capacidad(cfg, necesario_gb=0):
    cap = cfg.get('capacidad', {})
    unidad = cap.get('ruta_datos_pg', '.')
    libre = shutil.disk_usage(unidad).free / 2**30
    if libre - necesario_gb < cap.get('margen_minimo_gb', 40):
        raise CapacidadInsuficiente(f'{unidad}: {libre:.1f} GB libres; se requieren {necesario_gb} GB + margen '
                                    f'{cap.get("margen_minimo_gb", 40)} GB')
    return round(libre, 1)


def plantilla(nombre, **vals):
    s = (SQL / 'transformacion' / nombre).read_text(encoding='utf-8')
    for k, v in vals.items():
        s = s.replace(f'__{k}__', str(v))
    if '__' in s.replace('__P__', ''):
        pass
    return s


def registrar(pg, capa, detalle, id_ej, filas=0, huella=None):
    hq = f"'{huella}'" if huella else 'NULL'
    psql(pg, "INSERT INTO control.transformacion_periodo (capa, periodo, id_ejecucion, version_codigo, version_reglas, "
             f"filas_entrada, filas_salida, detalle, huella_dependencias) VALUES ('{capa}', 0, '{id_ej}', '{VERSION_CODIGO}', "
             f"'{VERSION_REGLAS_NEGOCIO}', {filas}, {filas}, $j${json.dumps(detalle, ensure_ascii=False)}$j$::jsonb, {hq});")


# ------------------------------------------------------------------ DDL
def aplicar_ddl(pg):
    out = {}
    for f in DDL_ORDEN:
        p = SQL / 'ddl' / f
        if p.exists():
            _, seg = psql(pg, archivo=p)
            out[f] = seg
    return out


# ------------------------------------------------------------------ referencias
def cargar_referencias(pg, rutas, id_ej):
    t0 = time.monotonic()
    dir_cat = rutas['catalogos_bi']
    man, version, verif = R.verificar_catalogos(dir_cat)
    malos = [v['archivo'] for v in verif if not v['verificado']]
    if malos:
        raise RuntimeError(f'Catálogos con SHA-256 distinto del manifiesto: {malos}')
    datos = R.csv_catalogos(dir_cat, man, version, verif)
    eventos = R.eventos_festivos(rutas['reglas_festivos'])
    filas_cal = R.calendario(eventos)
    ev_csv, cal_csv = R.csv_calendario(eventos, filas_cal)
    tablas = [('catalogo_archivo', 'ref.catalogo_archivo (catalogo, archivo, url, filas_datos, bytes, sha256, '
                                   'sha256_verificado, fecha_descarga_utc, version_catalogos)', datos['catalogo_archivo']),
              ('lookup', 'ref.lookup', datos['lookup']),
              ('master_cord', 'ref.master_cord', datos['master_cord']),
              ('carrier_tramo', 'ref.carrier_tramo', datos['carrier_tramo']),
              ('convencion', 'ref.convencion_aerolinea', R.csv_convencion_aerolinea()),
              ('festivo', 'ref.festivo_evento', ev_csv),
              ('calendario', 'ref.calendario_dia', cal_csv)]
    script = ['TRUNCATE ref.lookup, ref.carrier_tramo, ref.master_cord, ref.convencion_aerolinea, '
              'ref.festivo_evento, ref.calendario_dia;',
              'DELETE FROM ref.catalogo_archivo;']
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix='bts_ref_'))
    try:
        for nombre, destino, texto in tablas:
            p = tmp / f'{nombre}.csv'
            p.write_text(texto, encoding='utf-8')
            script.append(f"\\copy {destino} FROM '{p.as_posix()}' WITH (FORMAT csv)")
        # Controles de catálogo: filas cargadas = filas del manifiesto
        script.append("""SELECT control.afirmar(NOT EXISTS (
            SELECT 1 FROM ref.catalogo_archivo a
            LEFT JOIN (SELECT catalogo, count(*) n FROM ref.lookup GROUP BY catalogo) l USING (catalogo)
            WHERE a.catalogo <> 'T_MASTER_CORD' AND coalesce(l.n, 0) <> a.filas_datos),
            'catálogos: filas cargadas = filas del manifiesto');""")
        script.append("""SELECT control.afirmar((SELECT count(*) FROM ref.master_cord) =
            (SELECT filas_datos FROM ref.catalogo_archivo WHERE catalogo = 'T_MASTER_CORD'),
            'T_MASTER_CORD: filas cargadas = manifiesto');""")
        _, seg = psql(pg, '\n'.join(script))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    det = {'version_catalogos': version, 'catalogos': len(verif), 'eventos_festivos': len(eventos),
           'dias_calendario': len(filas_cal), 'segundos': round(time.monotonic() - t0, 1)}
    registrar(pg, 'referencias', det, id_ej)
    return det


def calcular_zonas(pg, id_ej):
    """Aeropuertos observados en staging (origen, destino, desvíos) -> zona IANA, verificada en SQL."""
    filas = consultar(pg, """
        WITH obs AS (
          SELECT DISTINCT origin_airport_id AS id FROM staging.vuelos UNION
          SELECT DISTINCT dest_airport_id FROM staging.vuelos UNION
          SELECT DISTINCT div1_airport_id FROM staging.vuelos WHERE div1_airport_id IS NOT NULL UNION
          SELECT DISTINCT div2_airport_id FROM staging.vuelos WHERE div2_airport_id IS NOT NULL UNION
          SELECT DISTINCT div3_airport_id FROM staging.vuelos WHERE div3_airport_id IS NOT NULL)
        SELECT o.id, m.airport, m.airport_state_code, m.offsets, m.n_offsets
        FROM obs o LEFT JOIN LATERAL (
          SELECT max(airport) FILTER (WHERE rn = 1) AS airport, max(airport_state_code) FILTER (WHERE rn = 1) AS airport_state_code,
                 string_agg(DISTINCT utc_local_time_variation, ',') AS offsets,
                 count(DISTINCT utc_local_time_variation) AS n_offsets
          FROM (SELECT mc.*, row_number() OVER (ORDER BY airport_start_date DESC) rn FROM ref.master_cord mc
                WHERE mc.airport_id = o.id AND coalesce(mc.airport_thru_date, '9999-12-31') >= '2011-01-01'
                  AND mc.airport_start_date <= '2021-12-31') v) m ON true
        WHERE o.id IS NOT NULL ORDER BY 1""")
    s = io.StringIO()
    import csv
    w = csv.writer(s, lineterminator='\n')
    for aid, cod, est, offs, n in filas:
        offs = offs or ''
        if not offs or int(n or 0) != 1:
            zona, regla = None, ('sin_offset_en_catalogo' if not offs else 'offsets_multiples_en_periodo')
        else:
            zona, regla = R.asignar_zona(cod, est, offs)
        w.writerow([aid, cod, est, offs, zona or '', regla, '', '', R.VERSION_ZONAS])
    script = f"""TRUNCATE ref.aeropuerto_zona;
CREATE TEMP TABLE t_z (LIKE ref.aeropuerto_zona) ON COMMIT DROP;
\\copy t_z FROM pstdin WITH (FORMAT csv)
INSERT INTO ref.aeropuerto_zona SELECT * FROM t_z;
-- Verificación: offset estándar de la zona IANA (15/01/2011, sin DST en EE. UU.) = offset del catálogo.
UPDATE ref.aeropuerto_zona z SET offset_estandar_zona = x.o, coincide_offset = (x.o = z.offset_estandar_catalogo)
FROM (SELECT airport_id,
             CASE WHEN m >= 0 THEN '+' ELSE '-' END || lpad((abs(m) / 60)::text, 2, '0') || lpad((abs(m) % 60)::text, 2, '0') AS o
      FROM (SELECT airport_id, (extract(epoch FROM ('2011-01-15 12:00'::timestamp
                    - (('2011-01-15 12:00'::timestamp AT TIME ZONE zona_iana) AT TIME ZONE 'UTC'))) / 60)::int AS m
            FROM ref.aeropuerto_zona WHERE zona_iana IS NOT NULL) y) x
WHERE x.airport_id = z.airport_id;
SELECT control.afirmar(NOT EXISTS (SELECT 1 FROM ref.aeropuerto_zona WHERE zona_iana IS NOT NULL AND NOT coincide_offset),
       'zonas IANA: offset estándar coincide con Master Coordinate en todos los aeropuertos asignados');
"""
    seg = copiar_desde(pg, script, io.BytesIO(s.getvalue().encode('utf-8')))
    res = consultar(pg, "SELECT regla_asignacion, count(*), count(zona_iana) FROM ref.aeropuerto_zona GROUP BY 1 ORDER BY 1")
    det = {'aeropuertos': len(filas), 'por_regla': {r[0]: {'n': int(r[1]), 'con_zona': int(r[2])} for r in res},
           'segundos': seg}
    registrar(pg, 'zonas', det, id_ej, len(filas))
    return det


# ------------------------------------------------------------------ identidad y curado
def identidad_global(pg, id_ej):
    _, seg = psql(pg, plantilla('10_identidad_global.sql', VR=VERSION_REGLAS_NEGOCIO))
    res = consultar(pg, """SELECT (SELECT count(*) FROM curado.copia_exacta), (SELECT coalesce(sum(n_copias),0) FROM curado.copia_exacta),
        (SELECT count(*) FROM curado.clave_repetida WHERE n_huellas > 1),
        (SELECT coalesce(sum(n_filas),0) FROM curado.clave_repetida WHERE n_huellas > 1),
        (SELECT count(*) FROM curado.identidad_fila)""")[0]
    det = {'grupos_copia_exacta': int(res[0]), 'filas_en_copias': int(res[1]), 'grupos_clave_repetida_distinta': int(res[2]),
           'filas_clave_repetida_distinta': int(res[3]), 'filas_marcadas': int(res[4]), 'segundos': seg}
    registrar(pg, 'identidad', det, id_ej)
    return det


def chequeo_enteros():
    cols = [nombre_sql(c) for c in COLUMNAS if c in MEDIDAS and not c.startswith(('Div4', 'Div5'))]
    return ' OR '.join(f'(s.{c} IS NOT NULL AND (s.{c} <> trunc(s.{c}) OR abs(s.{c}) > 32767))' for c in cols)


def reconstruir_dimensiones(pg, id_ej):
    """Vacía hechos, agregados y dimensiones (solo esquema dw) para reconstruirlos con claves deterministas.
    Las huellas de hechos y agregados dejan de coincidir (cambia la huella de dimensiones) y se reconstruyen."""
    psql(pg, "TRUNCATE dw.fact_desvio_aterrizaje, dw.agg_ruta_mensual, dw.agg_distribucion_mensual, dw.agg_causas_mensual, "
             "dw.agg_mediana, dw.agg_segmentos_mensual, dw.fact_vuelos, dw.dim_fecha, dw.dim_aerolinea, dw.dim_aeropuerto, "
             "dw.dim_ruta, dw.dim_bloque_horario, dw.dim_estado_vuelo, dw.dim_grupo_retraso, dw.dim_grupo_distancia, "
             "dw.dim_lote_carga;")
    registrar(pg, 'dimensiones_reconstruidas', {'motivo': 'reconstrucción completa de dw con claves deterministas'}, id_ej)


def _uno(pg, plant, p, id_ej, extra=None):
    t0 = time.monotonic()
    vals = dict(P=p, ID=id_ej, VR=VERSION_REGLAS_NEGOCIO, VC=VERSION_CODIGO, **(extra or {}))
    psql(pg, plantilla(plant, **vals))
    return p, round(time.monotonic() - t0, 1)


class EjecucionIncompleta(RuntimeError):
    """Algún periodo solicitado no se procesó (fallo o insumo faltante/no vigente): la ejecución NO es completa."""


def por_periodos(pg, cfg, plant, capa, periodos, procesos, forzar, id_ej, esperadas, extra_por_periodo=None,
                 gb_por_periodo=0.5):
    """`esperadas` = {periodo: huella esperada} SOLO para periodos con insumos válidos. Un periodo solicitado sin
    huella esperada tiene un insumo faltante o no vigente y se informa como tal (no se procesa ni se omite en silencio)."""
    from .dependencias import registradas
    reg = registradas(pg, capa)
    sin_insumo = [p for p in periodos if p not in esperadas]
    vig = [p for p in periodos if p in esperadas and not forzar and reg.get(p) == esperadas[p]]
    pend = [p for p in periodos if p in esperadas and p not in vig]
    verificar_capacidad(cfg, gb_por_periodo * len(pend))
    res = {p: 'ERROR: insumo faltante o no vigente' for p in sin_insumo}
    for p in sin_insumo:
        print(json.dumps({'capa': capa, 'periodo': p, 'estado': 'insumo_faltante'}), flush=True)
    with ThreadPoolExecutor(max_workers=procesos) as ex:
        futs = {ex.submit(_uno, pg, plant, p, id_ej, dict((extra_por_periodo or (lambda q: {}))(p), HUELLA=esperadas[p])): p
                for p in pend}
        for f in as_completed(futs):
            p = futs[f]
            try:
                _, seg = f.result()
                res[p] = seg
                print(json.dumps({'capa': capa, 'periodo': p, 'estado': 'exitoso', 'segundos': seg}), flush=True)
            except Exception as e:
                res[p] = f'ERROR: {e}'
                print(json.dumps({'capa': capa, 'periodo': p, 'estado': 'fallido', 'error': str(e)[-800:]},
                                 ensure_ascii=False), flush=True)
    limpiar_obsoletas(pg)
    return {'solicitados': len(periodos), 'omitidos_vigentes': len(vig), 'sin_insumo': sin_insumo, 'procesados': res}


def limpiar_obsoletas(pg):
    """Elimina, en serie y sin otros procesos activos, las particiones reemplazadas (sufijo _obsoleta)."""
    for (t,) in consultar(pg, "SELECT n.nspname || '.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                              "WHERE n.nspname IN ('dw', 'curado') AND right(c.relname, 9) = '_obsoleta' AND c.relkind = 'r'"):
        psql(pg, f'DROP TABLE {t};')


def curar(pg, cfg, periodos, procesos, forzar, id_ej):
    from .dependencias import esperadas_curado
    chk = chequeo_enteros()
    return por_periodos(pg, cfg, '20_curado_periodo.sql', 'curado', periodos, procesos, forzar, id_ej,
                        esperadas_curado(pg, VERSION_REGLAS_NEGOCIO), lambda p: {'CHEQUEO_ENTEROS': chk}, gb_por_periodo=0.35)


def hechos(pg, cfg, periodos, procesos, forzar, id_ej):
    from .dependencias import esperadas_hechos
    return por_periodos(pg, cfg, '40_hechos_periodo.sql', 'fact', periodos, procesos, forzar, id_ej,
                        esperadas_hechos(pg), gb_por_periodo=0.2)


def sql_global(pg, nombre, capa, id_ej, una_transaccion=True, huella=None):
    t0 = time.monotonic()
    out, _ = psql(pg, plantilla(nombre, ID=id_ej, VR=VERSION_REGLAS_NEGOCIO, VC=VERSION_CODIGO),
                  una_transaccion=una_transaccion)
    det = {'segundos': round(time.monotonic() - t0, 1), 'salida': out.strip().splitlines()[-40:]}
    registrar(pg, capa, det, id_ej, huella=huella)
    return det


def dimensiones(pg, id_ej):
    det = sql_global(pg, '30_dimensiones.sql', 'dimensiones', id_ej)
    from .dependencias import huella_dimensiones
    psql(pg, f"UPDATE control.transformacion_periodo SET huella_dependencias = '{huella_dimensiones(pg)}' "
             f"WHERE id = (SELECT max(id) FROM control.transformacion_periodo WHERE capa = 'dimensiones' AND id_ejecucion = '{id_ej}');")
    return det


def agregados(pg, forzar, id_ej):
    """Los agregados se construyen desde TODOS los hechos: se exige que cada periodo con staging cargado tenga
    hechos vigentes; si falta alguno, la ejecución no se declara completa y no se publica."""
    from .dependencias import esperadas_hechos, registradas, vigentes, esperada_agregados, huella_staging
    fe, fr = esperadas_hechos(pg), registradas(pg, 'fact')
    vig = vigentes(fe, fr)
    faltan = sorted(set(huella_staging(pg)) - vig)
    if faltan:
        raise EjecucionIncompleta(f'agregados: {len(faltan)} periodos sin hechos vigentes: {faltan[:12]}')
    esperada = esperada_agregados(pg, {p: fr[p] for p in vig})
    if not forzar and registradas(pg, 'agregados').get(0) == esperada:
        return {'estado': 'omitido_vigente', 'huella': esperada}
    det = sql_global(pg, '50_agregados.sql', 'agregados', id_ej, huella=esperada)
    det['huella'] = esperada
    return det
