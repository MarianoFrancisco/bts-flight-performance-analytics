#!/usr/bin/env python3
"""Diagnóstico completo y reproducible de CSV BTS, sin modificar fuentes."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import sqlite3
import sys
import tempfile
import time
from zoneinfo import ZoneInfo

from catalogo import (KEY_FIELDS, FLAGS, HOURS, TEXT, SIGNED, MEASURES, SPANISH,
                      read_definitions, category, logical_type, unit,
                      null_policy, available_when, objectives)

VERSION = '1.0.0'
EMPTY_NAME = '__sin_nombre_110'
INTEGER = re.compile(r'^[+-]?\d+$')
NUMBER = re.compile(r'^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$')
NULL_MARKERS = {'null', 'na', 'n/a', 'nan', 'none'}
CONTEXTS = ('regular', 'cancelado', 'desviado', 'cancelado_y_desviado', 'estado_indeterminado')
RULES = {
    'Q01': ('Estructura', 'Número de campos igual a la cabecera.', 'Alta'),
    'Q02': ('Calendario', 'Fecha válida y consistente con año, trimestre, mes, día y día ISO de semana.', 'Alta'),
    'Q03': ('Cobertura', 'Fecha del registro correspondiente al año-mes del nombre del archivo.', 'Alta'),
    'Q04': ('Estado', 'Indicadores no vacíos representables por 0 o 1.', 'Alta'),
    'Q05': ('Horario', 'Hora local de cuatro dígitos HHMM; 2400 se identifica sin convertir.', 'Media'),
    'Q06': ('Salida', 'DepDelayMinutes=max(DepDelay,0) y DepDel15=(DepDelay>=15), si los tres están disponibles.', 'Media'),
    'Q07': ('Llegada', 'ArrDelayMinutes=max(ArrDelay,0) y ArrDel15=(ArrDelay>=15), si los tres están disponibles.', 'Media'),
    'Q08': ('Desvío', 'ArrDelay y ActualElapsedTime ausentes en vuelos desviados, según README.', 'Media'),
    'Q09': ('Cancelación', 'Motivo informado en vuelos cancelados; observación para revisión.', 'Media'),
    'Q10': ('Identificación', 'Componentes de la clave candidata presentes.', 'Alta'),
    'Q11': ('Columna sin nombre', 'Celda adicional sin nombre vacía, sin eliminarla.', 'Baja'),
    'Q12': ('Llegada regular', 'ArrDelay informado en vuelos no cancelados ni desviados; observación para revisión.', 'Media'),
    'Q13': ('Dominio numérico', 'Medidas e identificadores numéricos finitos; enteros donde corresponde.', 'Alta'),
    'Q14': ('Medidas', 'Duraciones y distancias no negativas; demoras con signo excluidas de esta restricción.', 'Media'),
    'Q15': ('Estado', 'Cancelled y Diverted presentes.', 'Alta'),
}


def sha_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def finite(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None


def is_empty(value):
    return not value.strip()


def valid_hour(value):
    return (len(value) == 4 and value.isascii() and value.isdigit()
            and (value == '2400' or (int(value[:2]) < 24 and int(value[2:]) < 60)))


def context_of(cancelled, diverted):
    a, b = finite(cancelled), finite(diverted)
    if a not in (0, 1) or b not in (0, 1):
        return 'estado_indeterminado'
    if a == b == 1:
        return 'cancelado_y_desviado'
    return 'cancelado' if a == 1 else 'desviado' if b == 1 else 'regular'


def delay_consistent(delay, minutes, flag):
    a, b, c = map(finite, (delay, minutes, flag))
    if None in (a, b, c):
        return None
    return math.isclose(b, max(a, 0), abs_tol=1e-8) and c == int(a >= 15)


def quantile(counter, p):
    n = sum(counter.values())
    if not n:
        return ''
    rank = (n - 1) * p
    low, high = math.floor(rank), math.ceil(rank)
    cumulative = 0
    lower = None
    for value, count in sorted(counter.items()):
        cumulative += count
        if lower is None and cumulative > low:
            lower = value
        if cumulative > high:
            return lower + (value - lower) * (rank - low)
    raise AssertionError('Cuantil fuera de rango')


def column_profile(name, counts, total):
    blank = counts.get('', 0)
    whitespace = sum(n for v, n in counts.items() if v and is_empty(v))
    tokens = sum(n for v, n in counts.items() if v.strip().lower() in NULL_MARKERS)
    present = {v: n for v, n in counts.items() if not is_empty(v)}
    numeric = Counter()
    integer_lex = decimal_lex = 0
    for value, n in present.items():
        if INTEGER.fullmatch(value):
            integer_lex += n
        elif NUMBER.fullmatch(value):
            decimal_lex += n
        f = finite(value)
        if f is not None:
            numeric[f] += n
    if not present:
        observed = 'sin valores presentes'
    elif integer_lex == sum(present.values()):
        observed = 'texto CSV con representación entera'
    elif integer_lex + decimal_lex == sum(present.values()):
        observed = 'texto CSV con representación numérica'
    elif name == 'FlightDate' and all(re.fullmatch(r'\d{4}-\d{2}-\d{2}', v) for v in present):
        observed = 'texto CSV AAAA-MM-DD'
    else:
        observed = 'texto CSV'
    result = {
        'columna': name, 'filas': total, 'vacios': blank, 'solo_espacios': whitespace,
        'marcadores_textuales_ausencia': tokens, 'presentes': total - blank - whitespace,
        'porcentaje_ausencia': round(100 * (blank + whitespace) / total, 6) if total else '',
        'distintos_presentes': len(present), 'tipo_observado': observed,
        'representacion_entera': integer_lex, 'representacion_decimal': decimal_lex,
        'ejemplos': canonical([v for v, _ in sorted(present.items(), key=lambda x: (-x[1], x[0]))[:3]]),
        'minimo': '', 'q1': '', 'mediana': '', 'q3': '', 'maximo': '',
        'media': '', 'desviacion_poblacional': '', 'numericos_finitos': sum(numeric.values()),
        'extremos_iqr_1_5': '', 'negativos': '', 'ceros': '',
    }
    if name in MEASURES or name == 'Flights':
        n = sum(numeric.values())
        if n:
            avg = math.fsum(v * c for v, c in numeric.items()) / n
            variance = math.fsum(c * (v - avg) ** 2 for v, c in numeric.items()) / n
            q1, q3 = quantile(numeric, .25), quantile(numeric, .75)
            lower, upper = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
            result.update(minimo=min(numeric), q1=q1, mediana=quantile(numeric, .5),
                          q3=q3, maximo=max(numeric), media=avg,
                          desviacion_poblacional=math.sqrt(variance),
                          extremos_iqr_1_5=sum(c for v, c in numeric.items() if v < lower or v > upper),
                          negativos=sum(c for v, c in numeric.items() if v < 0), ceros=numeric.get(0, 0))
    return result


def write_csv(path, records, fields=None):
    records = iter(records)
    first = next(records, None)
    if fields is None:
        fields = list(first) if first is not None else []
    opener = gzip.open if str(path).endswith('.gz') else open
    kwargs = {'compresslevel': 1} if str(path).endswith('.gz') else {}
    with opener(path, 'wt', newline='', encoding='utf-8', **kwargs) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        if first is not None:
            writer.writerow(first)
        writer.writerows(records)


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


class Checks:
    def __init__(self):
        self.stats = defaultdict(lambda: [0, 0, []])

    def add(self, rule, ok, field='', reference='', count=1):
        if ok is None:
            return
        data = self.stats[(rule, field)]
        data[0] += count
        if not ok:
            data[1] += count
            if reference and len(data[2]) < 5:
                data[2].append(reference)

    def export(self, file_id):
        for (rule, field), (tested, failed, examples) in sorted(self.stats.items()):
            area, description, severity = RULES[rule]
            yield dict(id_archivo=file_id, regla=rule, area=area, columna=field,
                       descripcion=description, severidad=severity, evaluados=tested,
                       incumplimientos=failed,
                       porcentaje=round(100 * failed / tested, 6) if tested else '',
                       ejemplos=canonical(examples),
                       estado='observacion' if failed else 'sin_incumplimientos_observados')


def numeric_checks(name, counts, checks):
    for value, n in counts.items():
        if is_empty(value):
            continue
        reference = f'valor={value!r}'
        if name in FLAGS:
            checks.add('Q04', finite(value) in (0, 1), name, reference, n)
        elif name in HOURS:
            checks.add('Q05', valid_hour(value), name, reference, n)
        elif name not in TEXT and name != 'FlightDate' and name != EMPTY_NAME:
            v = finite(value)
            valid = v is not None
            if name not in MEASURES and name != 'Flights':
                valid = valid and v.is_integer()
            checks.add('Q13', valid, name, reference, n)
        if name in MEASURES - SIGNED:
            v = finite(value)
            if v is not None:
                checks.add('Q14', v >= 0, name, reference, n)


def rows_in_batches(reader, size=5000):
    batch = []
    for row in reader:
        batch.append(row)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


def process_file(path, file_id, db, trace, expected_fields):
    started = time.monotonic()
    before = path.stat()
    source_sha = sha_file(path)
    print(f'{file_id}: lectura completa de {path.name}', flush=True)
    period = re.search(r'_(\d{4})_(\d{1,2})\.csv$', path.name)
    nominal = (int(period[1]), int(period[2])) if period else None
    counts = None
    checks = Checks()
    contexts = Counter()
    context_missing = defaultdict(Counter)
    dates = Counter()
    invalid_dates = Counter()
    cache_dates = {}
    periods = Counter()
    state_rows = []
    total = parsed = invalid_width = key_missing = 0
    with path.open(newline='', encoding='utf-8-sig') as f:
        reader = csv.reader(f, strict=True)
        raw_header = next(reader)
        header = [c if c else f'__sin_nombre_{i + 1}' for i, c in enumerate(raw_header)]
        if len(header) != len(set(header)):
            raise ValueError(f'Cabecera ambigua en {path.name}')
        if set(header) - {EMPTY_NAME} != set(expected_fields):
            raise ValueError(f'El esquema difiere del catálogo: {path.name}; requiere revisión explícita')
        pos = {c: i for i, c in enumerate(header)}
        counts = [Counter() for _ in header]
        key_positions = [pos[n] for n in KEY_FIELDS]
        get = lambda row, field: row[pos[field]]
        for batch in rows_in_batches(reader):
            good = []
            inserts = []
            context_groups = defaultdict(list)
            for row in batch:
                total += 1
                row_sha = hashlib.sha256(canonical(row).encode()).digest()
                trace.writerow([file_id, total, row_sha.hex()])
                reference = f'{file_id}:{total}'
                width_ok = len(row) == len(header)
                checks.add('Q01', width_ok, reference=reference)
                if not width_ok:
                    invalid_width += 1
                    inserts.append((row_sha, None, file_id, total))
                    continue
                parsed += 1
                good.append(row)
                key = [row[i] for i in key_positions]
                key_ok = all(not is_empty(x) for x in key)
                checks.add('Q10', key_ok, reference=reference)
                key_missing += not key_ok
                inserts.append((row_sha, canonical(key) if key_ok else None, file_id, total))
                a, b = get(row, 'Cancelled'), get(row, 'Diverted')
                context = context_of(a, b)
                contexts[context] += 1
                context_groups[context].append(row)
                checks.add('Q15', not is_empty(a) and not is_empty(b), reference=reference)
                ds = get(row, 'FlightDate')
                if ds not in cache_dates:
                    try:
                        cache_dates[ds] = date.fromisoformat(ds)
                    except ValueError:
                        cache_dates[ds] = None
                d = cache_dates[ds]
                if d:
                    dates[ds] += 1
                    periods[(d.year, d.month)] += 1
                    expected_calendar = (d.year, (d.month - 1) // 3 + 1, d.month, d.day, d.isoweekday())
                    actual_calendar = tuple(finite(get(row, n)) for n in ('Year', 'Quarter', 'Month', 'DayofMonth', 'DayOfWeek'))
                    checks.add('Q02', actual_calendar == expected_calendar, reference=reference)
                else:
                    invalid_dates[ds] += 1
                    checks.add('Q02', False, reference=reference)
                if nominal:
                    checks.add('Q03', d is not None and (d.year, d.month) == nominal, reference=reference)
                checks.add('Q06', delay_consistent(*(get(row, n) for n in ('DepDelay', 'DepDelayMinutes', 'DepDel15'))), reference=reference)
                checks.add('Q07', delay_consistent(*(get(row, n) for n in ('ArrDelay', 'ArrDelayMinutes', 'ArrDel15'))), reference=reference)
                if finite(b) == 1:
                    checks.add('Q08', is_empty(get(row, 'ArrDelay')) and is_empty(get(row, 'ActualElapsedTime')), reference=reference)
                if finite(a) == 1:
                    checks.add('Q09', not is_empty(get(row, 'CancellationCode')), reference=reference)
                if context == 'regular':
                    checks.add('Q12', not is_empty(get(row, 'ArrDelay')), reference=reference)
                if EMPTY_NAME in pos:
                    checks.add('Q11', is_empty(row[pos[EMPTY_NAME]]), EMPTY_NAME, reference)
            db.executemany('INSERT INTO registros VALUES (?,?,?,?)', inserts)
            if good:
                for i, column in enumerate(zip(*good)):
                    counts[i].update(column)
            for context, group in context_groups.items():
                for i, column in enumerate(zip(*group)):
                    context_missing[context][header[i]] += sum(not x.strip() for x in column)
    db.commit()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError(f'La fuente cambió durante la lectura: {path}')
    profiles = []
    for name, counter in zip(header, counts):
        numeric_checks(name, counter, checks)
        profiles.append(dict(id_archivo=file_id, **column_profile(name, counter, parsed)))
    for context, n in sorted(contexts.items()):
        for name in header:
            missing = context_missing[context][name]
            state_rows.append(dict(id_archivo=file_id, contexto=context, columna=name,
                                   filas_contexto=n, ausentes=missing, presentes=n-missing,
                                   porcentaje_ausencia=round(100 * missing / n, 6)))
    inventory = dict(id_archivo=file_id, ruta=str(path.resolve()), archivo=path.name,
                     sha256=source_sha, bytes=before.st_size, filas_csv=total,
                     filas_estructura_valida=parsed, filas_estructura_invalida=invalid_width,
                     cabeceras_fisicas=len(raw_header), campos_con_nombre=sum(bool(x) for x in raw_header),
                     columnas_sin_nombre=sum(not x for x in raw_header),
                     fecha_minima=min(dates) if dates else '', fecha_maxima=max(dates) if dates else '',
                     fechas_distintas=len(dates), fechas_invalidas=sum(invalid_dates.values()),
                     anio_nominal=nominal[0] if nominal else '', mes_nominal=nominal[1] if nominal else '',
                     clave_incompleta=key_missing, codificacion_lectura='UTF-8-sig',
                     delimitador=',', comillas='"',
                     cabecera_sha256=hashlib.sha256(canonical(raw_header).encode()).hexdigest(),
                     modificacion_archivo_utc=datetime.fromtimestamp(before.st_mtime, timezone.utc).isoformat(),
                     fecha_descarga='no documentada', filtros_extraccion='no documentados',
                     segundos=round(time.monotonic()-started, 3))
    print(f'{file_id}: {total:,} registros; {inventory["segundos"]} s', flush=True)
    return inventory, header, counts, profiles, list(checks.export(file_id)), state_rows, contexts, periods


def verify_repeated_rows(inventory, references):
    """Contrasta contenido real para confirmar grupos de SHA repetidos."""
    buckets = defaultdict(Counter)
    targets = defaultdict(dict)
    for digest, file_id, rownum in references:
        targets[file_id][rownum] = digest
    paths = {r['id_archivo']: r['ruta'] for r in inventory}
    for file_id, target in targets.items():
        remaining = set(target)
        with Path(paths[file_id]).open(newline='', encoding='utf-8-sig') as f:
            reader = csv.reader(f, strict=True)
            next(reader)
            for n, row in enumerate(reader, 1):
                if n in remaining:
                    buckets[target[n]][canonical(row)] += 1
                    remaining.remove(n)
                    if not remaining:
                        break
        if remaining:
            raise RuntimeError('Referencia de duplicado no recuperable')
    return buckets


def find_duplicates(db, inventory, output):
    print('Verificación global de huellas y clave candidata en índice temporal.', flush=True)
    db.execute('CREATE INDEX ix_huella ON registros(huella)')
    groups = list(db.execute('SELECT huella,COUNT(*) FROM registros GROUP BY huella HAVING COUNT(*)>1'))
    members = []
    for digest, count in groups:
        members.extend((digest, f, n) for f, n in db.execute('SELECT archivo,registro FROM registros WHERE huella=? ORDER BY archivo,registro', (digest,)))
    actual = verify_repeated_rows(inventory, members)
    exact_excess = sum(n-1 for bucket in actual.values() for n in bucket.values() if n > 1)
    exact_groups = sum(n > 1 for bucket in actual.values() for n in bucket.values())
    fingerprint_rows = [dict(huella_sha256=d.hex(), id_archivo=f, registro_csv=n,
                            grupo_huella_verificado=len(actual[d]) == 1,
                            miembros=sum(actual[d].values())) for d, f, n in members]
    write_csv(output/'duplicados_exactos.csv', fingerprint_rows,
              ['huella_sha256','id_archivo','registro_csv','grupo_huella_verificado','miembros'])
    db.execute('CREATE INDEX ix_clave ON registros(clave)')
    key_groups = list(db.execute('SELECT clave,COUNT(*) FROM registros WHERE clave IS NOT NULL GROUP BY clave HAVING COUNT(*)>1'))
    def key_rows():
        for key, count in key_groups:
            for f, n in db.execute('SELECT archivo,registro FROM registros WHERE clave=? ORDER BY archivo,registro', (key,)):
                yield dict(clave_candidata=key, miembros=count, id_archivo=f, registro_csv=n)
    write_csv(output/'colisiones_clave.csv', key_rows(), ['clave_candidata','miembros','id_archivo','registro_csv'])
    n_complete = db.execute('SELECT COUNT(*) FROM registros WHERE clave IS NOT NULL').fetchone()[0]
    return dict(grupos_duplicados_exactos=exact_groups, duplicados_exactos_excedentes=exact_excess,
                registros_en_huellas_repetidas=len(members),
                colisiones_sha256=sum(len(b) > 1 for b in actual.values()),
                grupos_clave_repetida=len(key_groups),
                registros_en_clave_repetida=sum(n for _, n in key_groups),
                excedentes_clave_repetida=sum(n-1 for _, n in key_groups),
                registros_clave_completa=n_complete,
                claves_distintas_completas=n_complete-sum(n-1 for _, n in key_groups))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path('data'))
    parser.add_argument('--output-dir', type=Path, default=Path('data_administrator/resultados'))
    parser.add_argument('--start-year', type=int, default=2011)
    parser.add_argument('--end-year', type=int, default=2021)
    args = parser.parse_args(argv)
    if args.start_year > args.end_year:
        parser.error('El año inicial debe ser menor o igual al final.')
    output = args.output_dir.resolve()
    source = args.data_dir.resolve()
    if output == source or source in output.parents:
        parser.error('La salida debe estar separada de los archivos originales.')
    if output.exists() and any(output.iterdir()):
        parser.error('La salida debe estar vacía para preservar ejecuciones anteriores.')
    paths = sorted(source.glob('*.csv'))
    if not paths:
        parser.error('No se encontraron CSV en el directorio de entrada.')
    definitions = read_definitions(source/'readme.html')
    missing_descriptions = set(definitions) - SPANISH.keys()
    if missing_descriptions:
        raise ValueError(f'Semántica pendiente: {missing_descriptions}')
    started = datetime.now(timezone.utc)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output/'estado_ejecucion.json', {'estado':'en_curso', 'inicio_utc':started.isoformat()})
    inventory, all_profiles, all_checks, all_context_missing = [], [], [], []
    global_counts = defaultdict(Counter)
    total_contexts = Counter()
    observed_periods = Counter()
    period_files = defaultdict(list)
    header_list = []
    with tempfile.TemporaryDirectory(prefix='indice_diagnostico_', dir=output.parent) as scratch:
        db = sqlite3.connect(str(Path(scratch)/'indice.sqlite'))
        try:
            db.execute('PRAGMA journal_mode=OFF')
            db.execute('PRAGMA synchronous=OFF')
            db.execute('PRAGMA cache_size=-65536')
            db.execute('PRAGMA temp_store=FILE')
            db.execute('CREATE TABLE registros(huella BLOB,clave TEXT,archivo TEXT,registro INTEGER)')
            with gzip.open(output/'linaje_registros.csv.gz', 'wt', encoding='utf-8', newline='', compresslevel=1) as f:
                trace = csv.writer(f)
                trace.writerow(['id_archivo','registro_csv','huella_fila_sha256'])
                for i, path in enumerate(paths, 1):
                    result = process_file(path, f'F{i:03}', db, trace, definitions)
                    inv, header, counts, profiles, checks, ctx_missing, contexts, periods = result
                    inventory.append(inv)
                    header_list.append(header)
                    all_profiles.extend(profiles)
                    all_checks.extend(checks)
                    all_context_missing.extend(ctx_missing)
                    total_contexts.update(contexts)
                    observed_periods.update(periods)
                    for period in periods:
                        period_files[period].append(inv['id_archivo'])
                    for name, counter in zip(header, counts):
                        global_counts[name].update(counter)
            duplicates = find_duplicates(db, inventory, output)
        finally:
            db.close()
    valid_total = sum(r['filas_estructura_valida'] for r in inventory)
    profiles = [column_profile(n, c, valid_total) for n, c in global_counts.items()]
    coverage = []
    for year in range(args.start_year, args.end_year+1):
        for month in range(1,13):
            period = (year, month)
            nominal = [r['id_archivo'] for r in inventory if (r['anio_nominal'],r['mes_nominal']) == period]
            coverage.append(dict(anio=year, mes=month, archivos_nominales=','.join(nominal),
                                 archivos_con_registros=','.join(period_files[period]),
                                 registros_fecha_valida=observed_periods[period],
                                 estado='observado' if observed_periods[period] else 'sin_registros_en_entrega'))
    write_csv(output/'inventario_archivos.csv', inventory)
    write_csv(output/'cobertura_mensual.csv', coverage)
    write_csv(output/'perfil_columnas.csv', profiles)
    write_csv(output/'perfil_por_archivo.csv', all_profiles)
    write_csv(output/'ausencias_por_contexto.csv', all_context_missing)
    write_csv(output/'controles_calidad.csv', all_checks)
    write_csv(output/'estados_vuelo.csv', [dict(contexto=c, registros=total_contexts[c],
              porcentaje=round(100*total_contexts[c]/valid_total,6) if valid_total else '') for c in CONTEXTS])
    write_csv(output/'frecuencias_columnas.csv.gz', (
        dict(columna=name, valor=v, frecuencia=n) for name, counts in global_counts.items()
        for v,n in sorted(counts.items())))
    by_profile = {r['columna']:r for r in profiles}
    dictionary = []
    for index, (name, description) in enumerate(definitions.items(),1):
        p = by_profile[name]
        dictionary.append(dict(orden_readme=index, columna=name, categoria=category(name),
                               descripcion=SPANISH[name], descripcion_fuente=description,
                               fuente_definicion='data/readme.html', tipo_observado=p['tipo_observado'],
                               tipo_logico_propuesto=logical_type(name), unidad=unit(name),
                               politica_ausencias=null_policy(name), disponibilidad=available_when(name),
                               clave_candidata=name in KEY_FIELDS, objetivos=objectives(name),
                               filas_observadas=valid_total, ausentes=p['vacios']+p['solo_espacios'],
                               porcentaje_ausencia=p['porcentaje_ausencia'], distintos_presentes=p['distintos_presentes']))
    write_csv(output/'diccionario_datos.csv', dictionary)
    aggregate_checks = defaultdict(lambda: [0,0])
    for row in all_checks:
        aggregate_checks[row['regla']][0] += row['evaluados']
        aggregate_checks[row['regla']][1] += row['incumplimientos']
    summary = dict(version=VERSION, inicio_utc=started.isoformat(),
                   fin_utc=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
                   archivos=len(inventory), filas=sum(r['filas_csv'] for r in inventory),
                   filas_estructura_valida=valid_total,
                   filas_estructura_invalida=sum(r['filas_estructura_invalida'] for r in inventory),
                   bytes_fuente=sum(r['bytes'] for r in inventory),
                   campos_documentados=len(dictionary),
                   periodos_esperados=len(coverage), periodos_observados=sum(r['estado']=='observado' for r in coverage),
                   periodos_sin_registros=sum(r['estado']!='observado' for r in coverage),
                   periodos_fuera_alcance=[dict(anio=y,mes=m,registros=n) for (y,m),n in sorted(observed_periods.items()) if not args.start_year <= y <= args.end_year],
                   estados=dict(total_contexts), clave_candidata=list(KEY_FIELDS),
                   duplicados=duplicates,
                   controles={k:dict(evaluados=a,incumplimientos=b) for k,(a,b) in aggregate_checks.items()},
                   originales_modificados=False, limpieza_aplicada=False)
    write_json(output/'resumen.json', summary)
    write_json(output/'esquemas.json', [dict(id_archivo=r['id_archivo'],columnas=h) for r,h in zip(inventory,header_list)])
    # La ejecución queda vinculada a versiones de código, documentación de fuente y salidas.
    source_code = {p.name:sha_file(p) for p in sorted(Path(__file__).parent.glob('*.py'))}
    artifacts = {p.name:dict(bytes=p.stat().st_size,sha256=sha_file(p)) for p in sorted(output.iterdir()) if p.is_file() and p.name != 'estado_ejecucion.json'}
    write_json(output/'manifiesto_ejecucion.json', dict(version=VERSION,
               fecha_local=started.astimezone(ZoneInfo('America/Guatemala')).isoformat(),
               inicio_utc=started.isoformat(), fin_utc=datetime.now(timezone.utc).isoformat(),
               argumentos={k:str(v) for k,v in vars(args).items()},
               readme_sha256=sha_file(source/'readme.html'), codigo_sha256=source_code,
               fuentes=[dict(id_archivo=r['id_archivo'],archivo=r['archivo'],sha256=r['sha256']) for r in inventory],
               artefactos=artifacts))
    write_json(output/'estado_ejecucion.json', {'estado':'completada','inicio_utc':started.isoformat(),'fin_utc':datetime.now(timezone.utc).isoformat()})
    print(canonical(summary), flush=True)
    return summary


if __name__ == '__main__':
    main()
