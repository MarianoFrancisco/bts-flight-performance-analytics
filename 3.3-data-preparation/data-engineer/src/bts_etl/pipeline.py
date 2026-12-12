"""Procesamiento de UN periodo mensual: RAW → validación/calidad → staging en archivo.

Salida por periodo (directorio `periodo=AAAAMM/`, publicado de forma atómica):
  staging_AAAAMM.csv.gz     filas tipificadas sin pérdida + columnas técnicas (listo para COPY)
  hallazgos_AAAAMM.csv.gz   hallazgos fila a fila (periodo, ordinal, regla, columna, valor)
  rechazos_AAAAMM.csv       filas no representables técnicamente (con fila original)
  reglas_AAAAMM.csv         evaluados / incumplimientos por regla y columna
  calidad_AAAAMM.json       conteos, contextos, ausencias por contexto, conciliación, tiempos
  _EXITO.json               marca de éxito con clave de idempotencia y huellas de artefactos
"""
from collections import Counter
from pathlib import Path
import csv
import gzip
import hashlib
import json
import os
import time
import tracemalloc

from . import VERSION_CODIGO
from .calidad import Registro, Evaluador, CONTEXTOS
from .control import (sha256_archivo, sha256_codigo, clave_idempotencia, ya_procesado,
                      escribir_json_atomico, publicar_atomico, ahora)
from .esquema import COLUMNAS, COLUMNAS_SQL, TECNICAS_STAGING, normalizar, ValorNoRepresentable, nombre_sql
from .extraccion import leer_registros, en_lotes
from .inventario import periodo_de

CABECERA_STAGING = TECNICAS_STAGING + COLUMNAS_SQL + ['col_110_sin_nombre']
I_FECHA = COLUMNAS.index('FlightDate')


def huella_fila(fila):
    """SHA-256 del contenido interpretado; misma función canónica que el DA (json compacto)."""
    return hashlib.sha256(json.dumps(fila, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def procesar_periodo(ruta, dir_staging, reglas, cfg, bitacora, forzar=False, medir_memoria=False):
    ruta = Path(ruta)
    p = periodo_de(ruta.name)
    if p is None:
        raise ValueError(f'Nombre de archivo no reconocido: {ruta.name}')
    periodo = p[2]
    dir_final = Path(dir_staging) / f'periodo={periodo}'
    t0 = time.monotonic()
    antes = ruta.stat()
    sha_fuente = sha256_archivo(ruta)
    sha_cod = sha256_codigo()
    clave = clave_idempotencia(sha_fuente, reglas['version_reglas'], sha_cod, cfg['version_configuracion'])
    if not forzar and ya_procesado(dir_final, clave):
        bitacora.evento(periodo, 'omitido_idempotente', sha256_fuente=sha_fuente, clave_idempotencia=clave)
        return {'periodo': periodo, 'estado': 'omitido_idempotente'}
    bitacora.evento(periodo, 'iniciado', archivo=ruta.name, sha256_fuente=sha_fuente)
    dir_tmp = Path(dir_staging) / f'periodo={periodo}.tmp-{bitacora.id}'
    dir_tmp.mkdir(parents=True, exist_ok=False)
    if medir_memoria:
        tracemalloc.start()
    nivel = cfg['staging']['gzip_nivel']
    ex = cfg['extraccion']
    leidos = escritos = rechazados = 0
    contextos = Counter()
    try:
        with gzip.open(dir_tmp / f'staging_{periodo}.csv.gz', 'wt', newline='', encoding='utf-8', compresslevel=nivel) as fs, \
             gzip.open(dir_tmp / f'hallazgos_{periodo}.csv.gz', 'wt', newline='', encoding='utf-8', compresslevel=nivel) as fh, \
             open(dir_tmp / f'rechazos_{periodo}.csv', 'w', newline='', encoding='utf-8') as fr, \
             open(dir_tmp / f'fuera_periodo_{periodo}.csv', 'w', newline='', encoding='utf-8') as ff:
            ws, wh, wr, wf = csv.writer(fs), csv.writer(fh), csv.writer(fr), csv.writer(ff)
            wf.writerow(['periodo_archivo', 'registro_ordinal', 'periodo_fecha', 'huella_fila']
                       + [nombre_sql(c) for c in reglas['clave_candidata']])
            ik = [COLUMNAS.index(c) for c in reglas['clave_candidata']]
            fuera = 0
            ws.writerow(CABECERA_STAGING)
            wh.writerow(['periodo', 'registro_ordinal', 'regla', 'columna', 'valor'])
            wr.writerow(['periodo', 'registro_ordinal', 'motivo', 'columna', 'valor', 'fila_original_json'])
            reg = Registro(periodo, wh, reglas['registro']['max_hallazgos_por_regla'])
            ev = Evaluador(reg, periodo, reglas['umbrales'], tuple(reglas['clave_candidata']))
            ancho = ex['campos_esperados']
            for lote in en_lotes(leer_registros(ruta, ex['codificacion'], ex['delimitador']), ex['filas_por_lote']):
                validas = []
                for ordinal, fila in lote:
                    leidos += 1
                    if len(fila) != ancho:
                        reg.add('Q01', False, ordinal, '', str(len(fila)))
                        wr.writerow([periodo, ordinal, 'numero_de_campos', '', len(fila), json.dumps(fila, ensure_ascii=False)])
                        rechazados += 1
                        continue
                    reg.add('Q01', True)
                    h = huella_fila(fila)
                    ev.celdas(fila, ordinal)
                    ctx = ev.fila(fila, ordinal, h)
                    contextos[ctx] += 1
                    validas.append((ctx, fila))
                    try:
                        salida = [normalizar(c, fila[i]) for i, c in enumerate(COLUMNAS)]
                    except ValorNoRepresentable as e:
                        col = next(c for i, c in enumerate(COLUMNAS)
                                   if _no_representable(c, fila[i]))
                        wr.writerow([periodo, ordinal, 'valor_no_representable', col, str(e), json.dumps(fila, ensure_ascii=False)])
                        rechazados += 1
                        continue
                    ws.writerow([periodo, ordinal, '\\x' + h] + salida + [fila[109]])
                    escritos += 1
                    # Índice de registros fuera del periodo nominal (Q03): permite el cruce entre archivos.
                    fd = salida[I_FECHA]
                    if fd and int(fd[:4] + fd[5:7]) != periodo:
                        wf.writerow([periodo, ordinal, int(fd[:4] + fd[5:7]), h] + [salida[i] for i in ik])
                        fuera += 1
                # ausencias por contexto, por columna (operación vectorizada por lote)
                grupos = {}
                for ctx, fila in validas:
                    grupos.setdefault(ctx, []).append(fila)
                for ctx, filas in grupos.items():
                    reg.filas_contexto[ctx] += len(filas)
                    acc = reg.ausentes_contexto[ctx]
                    for i, columna in enumerate(zip(*filas)):
                        acc[i] += columna.count('')
        despues = ruta.stat()
        if (antes.st_size, antes.st_mtime_ns) != (despues.st_size, despues.st_mtime_ns):
            raise RuntimeError('La fuente cambió durante la lectura')
        # Conciliación: todo registro leído termina en staging o en rechazos.
        if leidos != escritos + rechazados:
            raise RuntimeError(f'Conciliación fallida: leidos={leidos} escritos={escritos} rechazados={rechazados}')
        reglas_filas = reg.exportar()
        with open(dir_tmp / f'reglas_{periodo}.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(reglas_filas[0]))
            w.writeheader(); w.writerows(reglas_filas)
        mem_pico = None
        if medir_memoria:
            mem_pico = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        segundos = round(time.monotonic() - t0, 2)
        calidad = {
            'periodo': periodo, 'archivo': ruta.name, 'sha256_fuente': sha_fuente, 'bytes_fuente': antes.st_size,
            'id_ejecucion': bitacora.id, 'version_codigo': VERSION_CODIGO, 'sha256_codigo': sha_cod,
            'version_reglas': reglas['version_reglas'], 'version_configuracion': cfg['version_configuracion'],
            'conciliacion': {'leidos': leidos, 'staging': escritos, 'rechazados': rechazados,
                             'cuadra': leidos == escritos + rechazados},
            'contextos': {c: contextos.get(c, 0) for c in CONTEXTOS},
            'resumen_reglas': _resumen(reglas_filas),
            'ausencias_por_contexto': {ctx: {'filas': reg.filas_contexto[ctx],
                                             'ausentes': dict(zip(COLUMNAS + ['__sin_nombre_110'], acc))}
                                       for ctx, acc in reg.ausentes_contexto.items()},
            'identificacion': ev.resumen_identificacion(),
            'registros_fuera_de_periodo': fuera,
            'segundos': segundos, 'memoria_pico_python_bytes': mem_pico, 'fin_utc': ahora(),
        }
        escribir_json_atomico(dir_tmp / f'calidad_{periodo}.json', calidad)
        artefactos = {p.name: {'bytes': p.stat().st_size, 'sha256': sha256_archivo(p)}
                      for p in sorted(dir_tmp.iterdir()) if p.is_file()}
        escribir_json_atomico(dir_tmp / '_EXITO.json', {
            'periodo': periodo, 'clave_idempotencia': clave, 'sha256_fuente': sha_fuente,
            'id_ejecucion': bitacora.id, 'conciliacion': calidad['conciliacion'], 'artefactos': artefactos})
        publicar_atomico(dir_tmp, dir_final)
        bitacora.evento(periodo, 'exitoso', leidos=leidos, staging=escritos, rechazados=rechazados, segundos=segundos)
        return {'periodo': periodo, 'estado': 'exitoso', **calidad['conciliacion'], 'segundos': segundos,
                'memoria_pico_python_bytes': mem_pico}
    except BaseException as e:
        if medir_memoria and tracemalloc.is_tracing():
            tracemalloc.stop()
        bitacora.error(periodo, e)
        import shutil
        shutil.rmtree(dir_tmp, ignore_errors=True)
        raise


def _no_representable(col, v):
    try:
        normalizar(col, v)
        return False
    except ValorNoRepresentable:
        return True


def _resumen(filas):
    agg = {}
    for f in filas:
        a = agg.setdefault(f['regla'], {'evaluados': 0, 'incumplimientos': 0, 'severidad': f['severidad'], 'origen': f['origen']})
        a['evaluados'] += f['evaluados']; a['incumplimientos'] += f['incumplimientos']
    return dict(sorted(agg.items()))
