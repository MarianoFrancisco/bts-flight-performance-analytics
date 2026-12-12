"""Salidas para consumidores desde PostgreSQL (requiere el entorno del proyecto .venv con pyarrow).

  descriptivo : Parquet hive anio=AAAA/mes=MM (publica.v_vuelos_descriptivo; lectura con DuckDB/pyarrow)
  predictivo  : Parquet hive anio=AAAA (un archivo por mes; publica.v_vuelos_predictivo)
  bi          : dimensiones, agregados y KPIs en CSV UTF-8 (gzip) y Parquet, para Looker Studio u otra herramienta

El esquema Arrow se deriva del catálogo de PostgreSQL (tipos exactos); cada archivo queda en un manifiesto con
filas, bytes y SHA-256. Escritura atómica: archivo temporal + rename. Reanudable: un archivo existente cuyo
manifiesto coincide con la fuente (filas) no se reescribe salvo --forzar.
Uso: .venv\\Scripts\\python -I ejecutar_exportar.py descriptivo|predictivo|bi [--periodos ...] [--forzar]
"""
from pathlib import Path
import argparse
import gzip
import hashlib
import io
import json
import os
import sys
import time

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from .bd import consultar, copiar_hacia
from .config import cargar_todo, BASE

TIPOS = {'smallint': pa.int16(), 'integer': pa.int32(), 'bigint': pa.int64(), 'boolean': pa.bool_(),
         'text': pa.string(), 'character varying': pa.string(), 'character': pa.string(), 'date': pa.date32(),
         'timestamp without time zone': pa.timestamp('s'), 'timestamp with time zone': pa.timestamp('s', tz='UTC'),
         'real': pa.float32(), 'double precision': pa.float64()}


def columnas(pg, esquema, tabla):
    filas = consultar(pg, f"""SELECT a.attname, format_type(a.atttypid, a.atttypmod), t.typcategory
        FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_type t ON t.oid = a.atttypid
        WHERE n.nspname = '{esquema}' AND c.relname = '{tabla}' AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum""")
    return [(f[0], f[1], f[2]) for f in filas]


def _tipo(fmt, cat):
    if cat == 'A':
        return pa.list_(pa.string())
    if fmt.startswith('numeric'):
        if '(' in fmt:
            p, s = fmt[fmt.index('(') + 1:-1].split(',')
            return pa.decimal128(int(p), int(s))
        return pa.float64()
    base = fmt.split('(')[0]
    if base not in TIPOS:
        raise ValueError(f'Tipo sin correspondencia Arrow: {fmt}')
    return TIPOS[base]


def _ident(c):
    return '"' + c.replace('"', '""') + '"'


def consulta_y_esquema(pg, esquema, tabla, where=''):
    cols = columnas(pg, esquema, tabla)
    sel, campos, listas = [], [], []
    for nombre, fmt, cat in cols:
        t = _tipo(fmt, cat)
        q = _ident(nombre)
        if cat == 'A':
            sel.append(f"array_to_string({q}, '|') AS {q}"); listas.append(nombre); t_csv = pa.string()
        elif fmt == 'timestamp with time zone':
            sel.append(f"to_char({q} AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS') AS {q}"); t_csv = pa.timestamp('s')
        elif fmt == 'timestamp without time zone':
            sel.append(f"to_char({q}, 'YYYY-MM-DD HH24:MI:SS') AS {q}"); t_csv = pa.timestamp('s')
        else:
            sel.append(q); t_csv = t
        campos.append((nombre, t, t_csv))
    sql = f"SELECT {', '.join(sel)} FROM {esquema}.{tabla} {where}"
    return sql, campos, listas


def a_tabla(csv_bytes, campos, listas):
    # RD02: solo el vacío SIN comillas (NULL de PostgreSQL) es nulo. pyarrow trata por defecto 'NA', 'NULL', '#N/A',
    # 'nan'... como nulos y alteraba valores reales (2 matrículas '#N/A' en 2020-11).
    opts = pacsv.ConvertOptions(column_types={n: tc for n, _, tc in campos}, strings_can_be_null=True, null_values=[''],
                                quoted_strings_can_be_null=False, true_values=['t'], false_values=['f'])
    t = pacsv.read_csv(io.BytesIO(csv_bytes), read_options=pacsv.ReadOptions(block_size=1 << 26),
                       convert_options=opts)
    arrays = []
    for n, tipo, tc in campos:
        col = t.column(n)
        if n in listas:
            partes = pc.split_pattern(pc.fill_null(col, ''), '|')
            vacia = pa.array([[]] * len(col), type=pa.list_(pa.string())) if len(col) else partes
            col = pc.if_else(pc.equal(pc.fill_null(t.column(n), ''), ''), vacia, partes)
        elif tipo != tc:
            col = col.cast(tipo)
        arrays.append(col)
    return pa.Table.from_arrays(arrays, schema=pa.schema([pa.field(n, tp) for n, tp, _ in campos]))


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def escribir_parquet(tabla, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix('.parquet.tmp')
    pq.write_table(tabla, tmp, compression='zstd', compression_level=6, row_group_size=256_000)
    os.replace(tmp, destino)
    return {'archivo': destino.as_posix(), 'filas': tabla.num_rows, 'bytes': destino.stat().st_size, 'sha256': sha256(destino)}


VISTAS = {'descriptivo': 'v_vuelos_descriptivo', 'predictivo': 'v_vuelos_predictivo'}


def esperadas_export(pg, consumidor):
    """{periodo: (huella esperada, id_ejecucion del curado, huella de la vista)} solo para periodos con curado VIGENTE.
    La huella cambia si cambia el curado (valores, reglas, insumos), la definición de la vista o el esquema de exportación."""
    from . import dependencias as D
    from .transformar import VERSION_REGLAS_NEGOCIO
    ce, cr = D.esperadas_curado(pg, VERSION_REGLAS_NEGOCIO), D.registradas(pg, 'curado')
    hv = D.huella_vista(pg, 'publica', VISTAS[consumidor])
    ids = {int(r[0]): r[1] for r in consultar(pg, "SELECT periodo, id_ejecucion FROM control.v_transformacion_vigente WHERE capa = 'curado'")}
    return {p: (D.h('export', consumidor, D.VERSION_ESQUEMA_EXPORT, cr[p], hv), ids.get(p), hv)
            for p, e in ce.items() if cr.get(p) == e}


def _destino(dir_out, consumidor, p):
    anio, mes = divmod(p, 100)
    return (dir_out / f'anio={anio}' / f'mes={mes:02d}' / f'parte_{p}.parquet' if consumidor == 'descriptivo'
            else dir_out / f'anio={anio}' / f'parte_{p}.parquet')


def vigente(previo, destino, esperada):
    """Vigente solo si la huella de dependencias registrada coincide con la esperada Y el archivo no fue alterado."""
    return bool(previo and destino.exists() and previo.get('huella_dependencias') == esperada
                and sha256(destino) == previo.get('sha256'))


def exportar_vuelos(pg, salida, consumidor, periodos, forzar):
    from .transformar import VERSION_REGLAS_NEGOCIO
    from . import VERSION_CODIGO
    vista = VISTAS[consumidor]
    dir_out = Path(salida) / consumidor
    man_p = dir_out / '_manifiesto.json'
    man = json.loads(man_p.read_text(encoding='utf-8')) if man_p.exists() else {'archivos': {}}
    esp = esperadas_export(pg, consumidor)
    filas_fuente = {int(r[0]): int(r[1]) for r in consultar(pg, "SELECT periodo, filas_salida FROM control.v_transformacion_vigente "
                                                                "WHERE capa = 'curado'")}
    res, campos = {}, None
    for p in periodos:
        if p not in esp:
            res[p] = 'ERROR: curado inexistente o no vigente'; continue
        destino = _destino(dir_out, consumidor, p)
        huella, id_cur, hv = esp[p]
        if not forzar and vigente(man['archivos'].get(str(p)), destino, huella):
            res[p] = 'vigente'; continue
        t0 = time.monotonic()
        sql, campos, listas = consulta_y_esquema(pg, 'publica', vista, f'WHERE periodo = {p} ORDER BY registro_ordinal')
        buf = io.BytesIO()
        copiar_hacia(pg, sql, buf)
        tabla = a_tabla(buf.getvalue(), [c for c in campos if c[0] not in ('anio', 'mes')], listas)
        if tabla.num_rows != filas_fuente[p]:
            raise RuntimeError(f'{consumidor} {p}: {tabla.num_rows} filas exportadas != {filas_fuente[p]} curadas')
        info = escribir_parquet(tabla, destino)
        info.update({'segundos': round(time.monotonic() - t0, 1), 'periodo': p, 'huella_dependencias': huella,
                     'id_ejecucion_curado': id_cur, 'huella_vista': hv, 'version_esquema': 'export-1.1',
                     'version_datos': f'BTS-OTP-2011-2021/{VERSION_CODIGO}', 'version_reglas': VERSION_REGLAS_NEGOCIO})
        man['archivos'][str(p)] = info
        man_p.parent.mkdir(parents=True, exist_ok=True)
        man_p.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding='utf-8')
        res[p] = info['segundos']
        print(json.dumps({'consumidor': consumidor, 'periodo': p, 'filas': info['filas'], 'segundos': info['segundos']}), flush=True)
    if campos:
        man['esquema'] = [{'columna': n, 'tipo': str(t)} for n, t, _ in campos]
    man['vista_origen'] = f'publica.{vista}'
    man_p.parent.mkdir(parents=True, exist_ok=True)
    man_p.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding='utf-8')
    return res


# Métricas de contenido para verificar que un Parquet existente refleja exactamente el curado vigente.
METRICAS = {
    'descriptivo': ("count(*), count(*) FILTER (WHERE elegible_b), count(*) FILTER (WHERE elegible_r), "
                    "coalesce(sum(retraso_total), 0), coalesce(sum(arr_delay), 0), count(*) FILTER (WHERE causas_evaluables), "
                    "coalesce(sum(retraso_total_causas), 0), count(salida_programada_utc), coalesce(sum(dep_delay), 0)"),
    'predictivo': ('count(*), count(*) FILTER (WHERE "elegible_R"), count(*) FILTER (WHERE "elegible_R" AND horario_programado_completo), '
                   'coalesce(sum("ArrDel15") FILTER (WHERE "elegible_R"), 0), coalesce(sum("Distance"), 0), '
                   'coalesce(sum("CRSElapsedTime"), 0), count("Tail_Number"), coalesce(sum("CRSDepTime"), 0), '
                   'count(*) FILTER (WHERE "Cancelled" = 1)'),
}


def _norm(x):
    if x is None:
        return 'None'
    f = float(x)
    return str(int(f)) if f == int(f) else repr(f)


def verificar_y_sellar(pg, salida, consumidor, solo_verificar=False):
    """Para Parquet generados antes del control de dependencias (sin huella): compara, periodo a periodo, 9 métricas de contenido calculadas
    con DuckDB sobre el archivo y con PostgreSQL sobre la vista vigente. Solo si TODAS coinciden y el SHA-256 del archivo
    es el del manifiesto se registra la huella vigente (sellado). Si no, el periodo queda no vigente y se regenera."""
    import duckdb
    dir_out = Path(salida) / consumidor
    man_p = dir_out / '_manifiesto.json'
    man = json.loads(man_p.read_text(encoding='utf-8'))
    esp = esperadas_export(pg, consumidor)
    bd = {int(r[0]): tuple(_norm(x) for x in r[1:]) for r in consultar(pg, f"SELECT periodo, {METRICAS[consumidor]} "
                                                                           f"FROM publica.{VISTAS[consumidor]} GROUP BY periodo")}
    sellados, distintos = [], {}
    for p, (huella, id_cur, hv) in sorted(esp.items()):
        previo = man['archivos'].get(str(p)); destino = _destino(dir_out, consumidor, p)
        if not previo or not destino.exists() or sha256(destino) != previo.get('sha256'):
            distintos[p] = 'archivo ausente o alterado'; continue
        pq_ = tuple(_norm(x) for x in duckdb.sql(f"SELECT {METRICAS[consumidor]} FROM read_parquet('{destino.as_posix()}')").fetchall()[0])
        if pq_ != bd.get(p):
            distintos[p] = {'parquet': pq_, 'postgres': bd.get(p)}; continue
        if not solo_verificar:
            previo.update({'huella_dependencias': huella, 'id_ejecucion_curado': id_cur, 'huella_vista': hv,
                           'version_esquema': 'export-1.1', 'sellado': True, 'verificacion_contenido': list(pq_)})
        sellados.append(p)
    if not solo_verificar:
        man_p.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding='utf-8')
    return {'consumidor': consumidor, 'verificados_iguales': len(sellados), 'sellado': not solo_verificar, 'no_coinciden': distintos}


BI_TABLAS = [('dw', 'dim_fecha'), ('dw', 'dim_aerolinea'), ('dw', 'dim_aeropuerto'), ('dw', 'dim_ruta'),
             ('dw', 'dim_bloque_horario'), ('dw', 'dim_estado_vuelo'), ('dw', 'dim_grupo_retraso'),
             ('dw', 'dim_grupo_distancia'), ('dw', 'dim_lote_carga'), ('dw', 'agg_ruta_mensual'),
             ('dw', 'agg_distribucion_mensual'), ('dw', 'agg_causas_mensual'), ('dw', 'agg_mediana'),
             ('dw', 'agg_segmentos_mensual'), ('publica', 'v_bi_ruta_mensual'), ('publica', 'v_kpi_global'),
             ('publica', 'v_kpi_anual'), ('publica', 'v_kpi_mensual'), ('publica', 'v_kpi_periodo_comparacion'),
             ('publica', 'v_kpi_anual_aerolinea'), ('publica', 'v_kpi_anual_origen'), ('publica', 'v_kpi_causas_anual'),
             ('publica', 'v_kpi_mediana')]


def esperada_bi(pg):
    from . import dependencias as D
    agg = D.registradas(pg, 'agregados').get(0)
    vistas = ','.join(D.huella_vista(pg, e, t) for e, t in BI_TABLAS if e == 'publica')
    return D.h('export', 'bi', D.VERSION_ESQUEMA_EXPORT, agg, D.huella_dimensiones(pg), vistas), agg


def problemas_bi(dir_out, man):
    """Lista de problemas de la exportación BI frente a su manifiesto (vacía = íntegra). Comprueba que estén
    exactamente los objetos de BI_TABLAS (sin faltantes, sobrantes ni duplicados) y que el Parquet y el CSV.gz
    de cada objeto existan con el SHA-256 registrado. La huella de dependencias se compara aparte."""
    dir_out = Path(dir_out)
    archivos = (man or {}).get('archivos') or []
    objetos = [a.get('objeto') for a in archivos]
    esperados = {f'{e}.{t}' for e, t in BI_TABLAS}
    probs = [f'duplicado: {o}' for o in sorted({o for o in objetos if objetos.count(o) > 1})]
    probs += [f'faltante: {o}' for o in sorted(esperados - set(objetos))]
    probs += [f'no esperado: {o}' for o in sorted(set(objetos) - esperados)]
    for a in archivos:
        for k, sk in (('parquet', 'parquet_sha256'), ('csv_gz', 'csv_gz_sha256')):
            f = dir_out / str(a.get(k, ''))
            if not a.get(k) or not f.is_file():
                probs.append(f'{a.get("objeto")}: {k} ausente')
            elif sha256(f) != a.get(sk):
                probs.append(f'{a.get("objeto")}: {k} alterado (SHA-256 distinto)')
    return probs


def capas_no_vigentes(pg, incluir_agregados=True):
    """Problemas de vigencia de las capas que producen las exportaciones. Una exportación cuyo archivo coincide con
    su manifiesto NO es vigente si su capa de origen dejó de estarlo (curado, hechos o agregados desactualizados)."""
    from . import dependencias as D
    from .transformar import VERSION_REGLAS_NEGOCIO
    est = D.estado(pg, VERSION_REGLAS_NEGOCIO)
    probs = []
    for capa in ('curado', 'hechos'):
        if est[capa]['no_vigentes']:
            probs.append(f'capa {capa} no vigente en {len(est[capa]["no_vigentes"])} periodos')
    if incluir_agregados and not est['agregados_vigentes']:
        probs.append('agregados no vigentes respecto de los hechos')
    return probs


def verificar_bi(pg, salida):
    """Verificación sin escritura: objetos esperados, ambos formatos con SHA-256, huella de dependencias y vigencia
    de las capas de origen."""
    dir_out = Path(salida) / 'bi'
    man_p = dir_out / '_manifiesto.json'
    man = json.loads(man_p.read_text(encoding='utf-8')) if man_p.exists() else {}
    probs = problemas_bi(dir_out, man)
    if man.get('huella_dependencias') != esperada_bi(pg)[0]:
        probs.append('huella de dependencias no vigente')
    probs += capas_no_vigentes(pg)
    return {'objetos': len(man.get('archivos', [])), 'problemas': probs}


def exportar_bi(pg, salida, forzar=False):
    from . import dependencias as D
    from .transformar import VERSION_REGLAS_NEGOCIO
    if not D.estado(pg, VERSION_REGLAS_NEGOCIO)['agregados_vigentes']:
        raise RuntimeError('BI: los agregados no están vigentes respecto de los hechos; ejecutar `agregados` antes de exportar')
    dir_out = Path(salida) / 'bi'
    dir_out.mkdir(parents=True, exist_ok=True)
    huella, agg = esperada_bi(pg)
    man_p = dir_out / '_manifiesto.json'
    previo = json.loads(man_p.read_text(encoding='utf-8')) if man_p.exists() else {}
    if not forzar and previo.get('huella_dependencias') == huella and not problemas_bi(dir_out, previo):
        return {'estado': 'vigente', 'huella_dependencias': huella}
    man = {'archivos': [], 'huella_dependencias': huella, 'huella_agregados': agg, 'version_esquema': D.VERSION_ESQUEMA_EXPORT}
    for esq, tab in BI_TABLAS:
        t0 = time.monotonic()
        sql, campos, listas = consulta_y_esquema(pg, esq, tab)
        buf = io.BytesIO()
        copiar_hacia(pg, sql, buf)
        datos = buf.getvalue()
        csvgz = dir_out / f'{tab}.csv.gz'
        with gzip.open(csvgz.with_suffix('.gz.tmp'), 'wb', compresslevel=6) as f:
            f.write(datos)
        os.replace(csvgz.with_suffix('.gz.tmp'), csvgz)
        info = escribir_parquet(a_tabla(datos, campos, listas), dir_out / f'{tab}.parquet')
        man['archivos'].append({'objeto': f'{esq}.{tab}', 'csv_gz': csvgz.name, 'csv_gz_bytes': csvgz.stat().st_size,
                                'csv_gz_sha256': sha256(csvgz), 'parquet': Path(info['archivo']).name,
                                'parquet_bytes': info['bytes'], 'parquet_sha256': info['sha256'], 'filas': info['filas'],
                                'segundos': round(time.monotonic() - t0, 1)})
        print(json.dumps(man['archivos'][-1]), flush=True)
    (dir_out / '_manifiesto.json').write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding='utf-8')
    return man


# ---------------------------------------------------------------------------------------------------------------
# Hechos y referencias (entrega para el grupo): tablas de detalle del modelo dimensional y tablas de referencia,
# para usar el modelo completo sin PostgreSQL. Solo lectura sobre la base; vigencia por huella de dependencias.
REFERENCIAS = [('ref', 'calendario_dia'), ('ref', 'festivo_evento'), ('ref', 'aeropuerto_zona'), ('ref', 'motivo_exclusion'),
               ('ref', 'carrier_tramo'), ('ref', 'convencion_aerolinea'), ('ref', 'catalogo_archivo')]


def exportar_hechos(pg, salida, periodos, forzar=False):
    """dw.fact_vuelos: Parquet hive anio=AAAA, un archivo por mes (huella = huella vigente de los hechos del periodo);
    dw.fact_desvio_aterrizaje y tablas de referencia: un Parquet + CSV.gz cada una."""
    from . import dependencias as D
    from .transformar import VERSION_REGLAS_NEGOCIO
    fe, fr = D.esperadas_hechos(pg), D.registradas(pg, 'fact')
    vig = {p: fr[p] for p in fe if fr.get(p) == fe[p]}
    dir_out = Path(salida) / 'hechos'
    man_p = dir_out / '_manifiesto.json'
    man = json.loads(man_p.read_text(encoding='utf-8')) if man_p.exists() else {'archivos': {}, 'tablas': {}}
    res, campos = {}, None
    for p in periodos:
        if p not in vig:
            res[p] = 'ERROR: hechos no vigentes'; continue
        anio = p // 100
        destino = dir_out / 'fact_vuelos' / f'anio={anio}' / f'parte_{p}.parquet'
        huella = D.h('export', 'fact_vuelos', D.VERSION_ESQUEMA_EXPORT, vig[p])
        if not forzar and vigente(man['archivos'].get(str(p)), destino, huella):
            res[p] = 'vigente'; continue
        t0 = time.monotonic()
        sql, campos, listas = consulta_y_esquema(pg, 'dw', 'fact_vuelos', f'WHERE vuelo_id >= {p}::bigint * 10000000 '
                                                 f'AND vuelo_id < ({p}::bigint + 1) * 10000000 ORDER BY vuelo_id')
        buf = io.BytesIO(); copiar_hacia(pg, sql, buf)
        tabla = a_tabla(buf.getvalue(), campos, listas)
        esperadas = int(consultar(pg, f"SELECT filas_salida FROM control.v_transformacion_vigente WHERE capa = 'fact' AND periodo = {p}")[0][0])
        if tabla.num_rows != esperadas:
            raise RuntimeError(f'fact_vuelos {p}: {tabla.num_rows} filas != {esperadas}')
        info = escribir_parquet(tabla, destino)
        info.update({'periodo': p, 'huella_dependencias': huella, 'segundos': round(time.monotonic() - t0, 1),
                     'version_reglas': VERSION_REGLAS_NEGOCIO})
        man['archivos'][str(p)] = info
        man_p.parent.mkdir(parents=True, exist_ok=True)
        man_p.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding='utf-8')
        res[p] = info['segundos']
        print(json.dumps({'tabla': 'fact_vuelos', 'periodo': p, 'filas': info['filas'], 'segundos': info['segundos']}), flush=True)
    if campos:
        man['esquema_fact_vuelos'] = [{'columna': n, 'tipo': str(t)} for n, t, _ in campos]
    # Tablas pequeñas: desvíos (depende de todos los hechos) y referencias (dependen del contenido de ref)
    huella_desvio = D.h('export', 'fact_desvio', D.VERSION_ESQUEMA_EXPORT, ','.join(f'{p}:{vig[p]}' for p in sorted(vig)))
    huella_ref = D.h('export', 'referencias', D.VERSION_ESQUEMA_EXPORT, D.huella_referencias(pg))
    for esq, tab, huella in [('dw', 'fact_desvio_aterrizaje', huella_desvio)] + [(e, t, huella_ref) for e, t in REFERENCIAS]:
        clave = f'{esq}.{tab}'
        destino = dir_out / ('referencias' if esq == 'ref' else '') / f'{tab}.parquet'
        previo = man['tablas'].get(clave)
        if not forzar and previo and previo.get('huella_dependencias') == huella and vigente(previo, destino, huella):
            continue
        sql, cps, listas = consulta_y_esquema(pg, esq, tab)
        buf = io.BytesIO(); copiar_hacia(pg, sql, buf)
        datos = buf.getvalue()
        csvgz = destino.with_suffix('.csv.gz')
        destino.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(csvgz.with_suffix('.gz.tmp'), 'wb', compresslevel=6) as f:
            f.write(datos)
        os.replace(csvgz.with_suffix('.gz.tmp'), csvgz)
        info = escribir_parquet(a_tabla(datos, cps, listas), destino)
        info.update({'huella_dependencias': huella, 'csv_gz': csvgz.name, 'csv_gz_sha256': sha256(csvgz),
                     'esquema': [{'columna': n, 'tipo': str(t)} for n, t, _ in cps]})
        man['tablas'][clave] = info
        print(json.dumps({'tabla': clave, 'filas': info['filas']}), flush=True)
    man_p.parent.mkdir(parents=True, exist_ok=True)
    man_p.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding='utf-8')
    return res


def verificar_hechos(pg, salida):
    """Verificación sin escritura de la exportación de hechos y referencias: 132 periodos de fact_vuelos con huella
    vigente, SHA-256 y filas iguales a la capa fact; tablas pequeñas con huella vigente y ambos formatos íntegros.
    Las rutas se resuelven respecto de la carpeta de salida (no se confía en rutas absolutas del manifiesto)."""
    from . import dependencias as D
    dir_out = Path(salida) / 'hechos'
    man_p = dir_out / '_manifiesto.json'
    man = json.loads(man_p.read_text(encoding='utf-8')) if man_p.exists() else {'archivos': {}, 'tablas': {}}
    fe, fr = D.esperadas_hechos(pg), D.registradas(pg, 'fact')
    filas = {int(r[0]): int(r[1]) for r in consultar(pg, "SELECT periodo, filas_salida FROM control.v_transformacion_vigente WHERE capa = 'fact'")}
    probs = []
    for p in sorted(fe):
        a = man['archivos'].get(str(p))
        destino = dir_out / 'fact_vuelos' / f'anio={p // 100}' / f'parte_{p}.parquet'
        if fr.get(p) != fe[p]:
            probs.append(f'fact_vuelos {p}: capa fact no vigente')
        elif not vigente(a, destino, D.h('export', 'fact_vuelos', D.VERSION_ESQUEMA_EXPORT, fr[p])):
            probs.append(f'fact_vuelos {p}: archivo ausente, alterado o no vigente')
        elif a['filas'] != filas.get(p):
            probs.append(f'fact_vuelos {p}: filas {a["filas"]} distintas de la capa fact ({filas.get(p)})')
    probs += capas_no_vigentes(pg, incluir_agregados=False)
    vig = {p: fr[p] for p in fe if fr.get(p) == fe[p]}
    huellas = {'dw.fact_desvio_aterrizaje': D.h('export', 'fact_desvio', D.VERSION_ESQUEMA_EXPORT, ','.join(f'{p}:{vig[p]}' for p in sorted(vig)))}
    hr = D.h('export', 'referencias', D.VERSION_ESQUEMA_EXPORT, D.huella_referencias(pg))
    huellas.update({f'{e}.{t}': hr for e, t in REFERENCIAS})
    for clave, huella in huellas.items():
        esq, tab = clave.split('.')
        destino = dir_out / ('referencias' if esq == 'ref' else '') / f'{tab}.parquet'
        a = man['tablas'].get(clave)
        csvgz = destino.with_suffix('.csv.gz')
        if not vigente(a, destino, huella):
            probs.append(f'{clave}: Parquet ausente, alterado o no vigente')
        elif not csvgz.is_file() or sha256(csvgz) != a.get('csv_gz_sha256'):
            probs.append(f'{clave}: CSV.gz ausente o alterado')
    return {'periodos': len(man['archivos']), 'filas_fact_vuelos': sum(a['filas'] for a in man['archivos'].values()),
            'tablas': len(man['tablas']), 'problemas': probs}


def main(argv=None):
    ap = argparse.ArgumentParser(prog='exportar')
    ap.add_argument('consumidor', choices=['descriptivo', 'predictivo', 'bi', 'hechos'])
    ap.add_argument('--verificar-sellar', action='store_true',
                    help='verifica el contenido de Parquet anteriores al control de dependencias contra PostgreSQL y, si coincide, registra su huella')
    ap.add_argument('--verificar', action='store_true', help='solo compara contenido Parquet vs PostgreSQL (no modifica)')
    ap.add_argument('--periodos', nargs='+', type=int)
    ap.add_argument('--forzar', action='store_true')
    a = ap.parse_args(argv)
    cfg, _, rutas = cargar_todo()
    salida = BASE / cfg['salidas']['parquet']
    pg = cfg['postgres']
    t0 = time.monotonic()
    if a.verificar and a.consumidor == 'hechos':
        r = verificar_hechos(pg, salida)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if not r['problemas'] else 1
    if a.verificar and a.consumidor == 'bi':
        r = verificar_bi(pg, BASE / cfg['salidas']['bi'].rsplit('/', 1)[0])
        print(json.dumps(r, ensure_ascii=False))
        return 0 if not r['problemas'] else 1
    if (a.verificar_sellar or a.verificar) and a.consumidor != 'bi':
        r = verificar_y_sellar(pg, salida, a.consumidor, solo_verificar=a.verificar)
        print(json.dumps(r, ensure_ascii=False, default=str))
        return 0 if not r['no_coinciden'] else 1
    if a.consumidor == 'hechos':
        per = a.periodos or [y * 100 + m for y in range(2011, 2022) for m in range(1, 13)]
        r = exportar_hechos(pg, salida, per, a.forzar)
        errores = {p: v for p, v in r.items() if str(v).startswith('ERROR')}
        print(json.dumps({'consumidor': 'hechos', 'segundos': round(time.monotonic() - t0, 1),
                          'vigentes': sum(1 for v in r.values() if v == 'vigente'), 'errores': errores}, default=str))
        return 1 if errores else 0
    if a.consumidor == 'bi':
        r = exportar_bi(pg, BASE / cfg['salidas']['bi'].rsplit('/', 1)[0], a.forzar)
    else:
        per = a.periodos or [y * 100 + m for y in range(2011, 2022) for m in range(1, 13)]
        r = exportar_vuelos(pg, salida, a.consumidor, per, a.forzar)
        errores = {p: v for p, v in r.items() if str(v).startswith('ERROR')}
        print(json.dumps({'consumidor': a.consumidor, 'segundos': round(time.monotonic() - t0, 1),
                          'vigentes': sum(1 for v in r.values() if v == 'vigente'), 'errores': errores}, default=str))
        return 1 if errores else 0
    print(json.dumps({'consumidor': a.consumidor, 'segundos': round(time.monotonic() - t0, 1), 'resultado': r}, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
