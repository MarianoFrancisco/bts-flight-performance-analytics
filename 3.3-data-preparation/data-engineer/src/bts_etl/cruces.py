"""Cruce entre archivos para registros fuera de su periodo nominal (Q03 incumplido).

La detección de duplicados y colisiones dentro de un archivo es completa si cada registro pertenece
al mes de su archivo (la clave contiene FlightDate). Si un archivo trae registros de OTRO mes, una
coincidencia podría estar en otro archivo. Este módulo:
  1) reúne `fuera_periodo_*.csv` de todos los periodos procesados;
  2) para cada periodo de destino ya procesado, recorre su staging y busca la misma clave;
  3) compara también los registros fuera de periodo entre sí;
  4) clasifica cada coincidencia como `duplicado_exacto` (misma huella) o `colision` (contenido distinto).
Solo registra; no elimina. En PostgreSQL, `sql/verificacion/02_verificacion_global.sql` hace la
comprobación equivalente sobre todas las particiones.
"""
from collections import defaultdict
from pathlib import Path
import csv
import gzip

COLUMNAS_FIJAS = ('periodo_archivo', 'registro_ordinal', 'periodo_fecha', 'huella_fila')


def _leer_fuera(dir_staging):
    registros = []
    for d in sorted(Path(dir_staging).glob('periodo=*')):
        if '.tmp-' in d.name or '.old-' in d.name:
            continue
        for f in d.glob('fuera_periodo_*.csv'):
            with open(f, newline='', encoding='utf-8') as fh:
                registros.extend(csv.DictReader(fh))
    return registros


def cruzar(dir_staging):
    fuera = _leer_fuera(dir_staging)
    if not fuera:
        return {'registros_fuera_de_periodo': 0, 'coincidencias': [], 'periodos_destino_no_procesados': []}
    cols_clave = [c for c in fuera[0] if c not in COLUMNAS_FIJAS]
    clave = lambda r: tuple(r[c] for c in cols_clave)
    huella = lambda r: r['huella_fila'].removeprefix('\\x')
    por_destino = defaultdict(list)
    for r in fuera:
        por_destino[int(r['periodo_fecha'])].append(r)
    coincidencias, no_procesados = [], []

    def anotar(a_per, a_ord, b_per, b_ord, ha, hb, k):
        coincidencias.append({'periodo_a': a_per, 'ordinal_a': a_ord, 'periodo_b': b_per, 'ordinal_b': b_ord,
                              'tipo': 'duplicado_exacto' if ha == hb else 'colision', 'clave': '|'.join(k)})

    # (a) entre registros fuera de periodo con el mismo destino
    for destino, regs in por_destino.items():
        vistos = {}
        for r in regs:
            k = clave(r)
            if any(x == '' for x in k):
                continue
            if k in vistos:
                p = vistos[k]
                anotar(p['periodo_archivo'], p['registro_ordinal'], r['periodo_archivo'], r['registro_ordinal'],
                       huella(p), huella(r), k)
            else:
                vistos[k] = r
        # (b) contra el staging del periodo de destino
        arch = Path(dir_staging) / f'periodo={destino}' / f'staging_{destino}.csv.gz'
        if not arch.exists():
            no_procesados.append(destino)
            continue
        buscadas = {}
        for r in regs:
            k = clave(r)
            if all(x != '' for x in k):
                buscadas.setdefault(k, []).append(r)
        with gzip.open(arch, 'rt', newline='', encoding='utf-8') as fh:
            for s in csv.DictReader(fh):
                k = tuple(s[c] for c in cols_clave)
                for r in buscadas.get(k, ()):
                    if (s['periodo'], s['registro_ordinal']) == (r['periodo_archivo'], r['registro_ordinal']):
                        continue
                    anotar(r['periodo_archivo'], r['registro_ordinal'], s['periodo'], s['registro_ordinal'],
                           huella(r), huella(s), k)
    return {'registros_fuera_de_periodo': len(fuera), 'coincidencias': coincidencias,
            'periodos_destino_no_procesados': sorted(no_procesados)}
