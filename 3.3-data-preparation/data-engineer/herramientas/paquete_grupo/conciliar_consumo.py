"""Conteos de control de B, R y S por periodo y conciliación entre: la proyección de consumo (descriptivo y predictivo),
el agregado exportado para BI (agg_ruta_mensual.parquet) y los registros de control de PostgreSQL. Solo lectura.

Exige los 132 periodos de 2011-01 a 2021-12 en cada una de las cuatro fuentes, que los conteos coincidan periodo a
periodo, que los totales sean los controles establecidos y que K03 y K05 calculados desde la proyección sean los de la
auditoría. Escribe los resultados y termina con código 1 si cualquiera de esas condiciones no se cumple.
Uso (con .venv): python -I conciliar_consumo.py <dir_consumo> <dir_salidas>"""
import csv
import json
import subprocess
import sys
from pathlib import Path

PERIODOS = [a * 100 + m for a in range(2011, 2022) for m in range(1, 13)]
CONTROLES = {'total': 66_794_677, 'n_b': 66_794_655, 'n_r': 65_347_021, 'n_s': 65_502_198,
             'fuera_de_b': 22, 'b_fuera_de_r': 1_447_634, 'n_r_horario_completo': 65_347_019}
K03_K05_AUDITORIA = (81.826786, 1.934013)
TOLERANCIA_KPI = 1e-6


def conciliar(desc, pred, agg, pg, kpis):
    """desc: {periodo: (total, b, r, s, fuera_b, b_fuera_r)}; pred: {periodo: (total, b, r, r_horario)};
    agg y pg: {periodo: (total, b, r, s)}; kpis: (k03, k05). Devuelve (filas, totales, problemas)."""
    problemas = []
    for nombre, fuente in (('descriptivo', desc), ('predictivo', pred), ('agregado BI', agg), ('PostgreSQL', pg)):
        faltan, sobran = sorted(set(PERIODOS) - set(fuente)), sorted(set(fuente) - set(PERIODOS))
        if faltan:
            problemas.append(f'{nombre}: faltan {len(faltan)} periodos ({faltan[:5]}...)')
        if sobran:
            problemas.append(f'{nombre}: periodos fuera del alcance {sobran[:5]}')
    filas = []
    for per in PERIODOS:
        if per not in desc:
            continue
        t, b, r, s, fb, bnr = desc[per]
        p, a, g = pred.get(per), agg.get(per), pg.get(per)
        iguales = (p is not None and tuple(p[:3]) == (t, b, r) and a is not None and tuple(a) == (t, b, r, s)
                   and g is not None and tuple(g) == (t, b, r, s))
        if not iguales:
            problemas.append(f'{per}: descriptivo {(t, b, r, s)}, predictivo {p}, agregado {a}, PostgreSQL {g}')
        filas.append({'periodo': per, 'total': t, 'n_b': b, 'n_r': r, 'n_s': s, 'fuera_de_b': fb, 'b_fuera_de_r': bnr,
                      'n_r_horario_completo': p[3] if p else None,
                      'concilia_descriptivo_predictivo_agregado_postgresql': iguales})
    tot = {k: sum(f[k] or 0 for f in filas) for k in CONTROLES}
    for k, v in CONTROLES.items():
        if tot[k] != v:
            problemas.append(f'total {k} = {tot[k]}, control establecido = {v}')
    for nombre, calculado, esperado in zip(('K03', 'K05'), kpis, K03_K05_AUDITORIA):
        if calculado is None or abs(float(calculado) - esperado) > TOLERANCIA_KPI:
            problemas.append(f'{nombre} = {calculado}, auditoría = {esperado}')
    return filas, tot, problemas


def leer_fuentes(c, s):
    import duckdb
    con = duckdb.connect(); con.execute("SET memory_limit='2GB'; SET threads=2; SET enable_progress_bar=false")
    desc = {r[0]: r[1:] for r in con.execute(f"""SELECT periodo, count(*), count(*) FILTER (WHERE elegible_b),
        count(*) FILTER (WHERE elegible_r), count(*) FILTER (WHERE elegible_s_propuesta_bi), count(*) FILTER (WHERE NOT elegible_b),
        count(*) FILTER (WHERE elegible_b AND NOT elegible_r)
        FROM read_parquet('{(c / 'datos/descriptivo').as_posix()}/**/*.parquet') GROUP BY 1""").fetchall()}
    pred = {r[0]: r[1:] for r in con.execute(f"""SELECT periodo, count(*), count(*) FILTER (WHERE "elegible_B"),
        count(*) FILTER (WHERE "elegible_R"), count(*) FILTER (WHERE "elegible_R" AND horario_programado_completo)
        FROM read_parquet('{(c / 'datos/predictivo').as_posix()}/**/*.parquet') GROUP BY 1""").fetchall()}
    agg = {r[0]: r[1:] for r in con.execute(f"""SELECT mes_key // 100, sum(n_filas), sum(n_b), sum(n_r), sum(n_s)
        FROM read_parquet('{(s / 'bi/agg_ruta_mensual.parquet').as_posix()}') GROUP BY 1""").fetchall()}
    out = subprocess.run(['docker', 'exec', 'bts_postgres', 'psql', '-X', '-U', 'bts_etl', '-d', 'bts_vuelos', '-At', '-F', '|', '-c',
                          "SELECT periodo, filas_salida, detalle->>'elegible_b', detalle->>'elegible_r', detalle->>'elegible_s' "
                          "FROM control.v_transformacion_vigente WHERE capa = 'curado'"],
                         capture_output=True, text=True, check=True).stdout
    pg = {}
    for linea in out.split():
        x = linea.split('|'); pg[int(x[0])] = tuple(int(v) for v in x[1:])
    kpis = con.execute(f"""SELECT round(100.0 * count(*) FILTER (WHERE elegible_r AND arr_delay < 15) / count(*) FILTER (WHERE elegible_r), 6),
        round(100.0 * count(*) FILTER (WHERE elegible_b AND cancelled = 1) / count(*) FILTER (WHERE elegible_b), 6)
        FROM read_parquet('{(c / 'datos/descriptivo').as_posix()}/**/*.parquet')""").fetchone()
    return desc, pred, agg, pg, kpis


def main(c, s):
    desc, pred, agg, pg, kpis = leer_fuentes(c, s)
    filas, tot, problemas = conciliar(desc, pred, agg, pg, kpis)
    with open(c / 'conteos_control_poblaciones.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]) if filas else ['periodo'], lineterminator='\n'); w.writeheader(); w.writerows(filas)
        w.writerow({'periodo': 'TOTAL', **tot, 'concilia_descriptivo_predictivo_agregado_postgresql': not problemas})
    res = {'periodos': len(filas), 'periodos_esperados': len(PERIODOS), 'problemas': problemas, 'totales': tot,
           'controles_establecidos': CONTROLES, 'k03_k05_desde_la_proyeccion': [float(x) if x is not None else None for x in kpis],
           'k03_k05_auditoria_previa': list(K03_K05_AUDITORIA),
           'fuentes': ['proyección descriptiva', 'proyección predictiva', 'agg_ruta_mensual.parquet (BI)', 'control.v_transformacion_vigente (PostgreSQL)']}
    (c / 'conciliacion_consumo.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(res, ensure_ascii=False))
    return 1 if problemas else 0


if __name__ == '__main__':
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
