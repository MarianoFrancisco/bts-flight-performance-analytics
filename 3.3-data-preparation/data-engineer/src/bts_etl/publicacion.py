"""Genera sql/ddl/09_publica.sql (vistas de consumo) a partir de las especificaciones de los consumidores:
  * mapeo_descriptivo.csv (Data Administrator, 51 campos confirmados por el Data Analyst descriptivo);
  * columnas_seleccionadas.csv (Data Analyst predictivo, 48 columnas con tipo Parquet y clasificación).
Una sola fuente de verdad: si cambia una especificación, se regenera el DDL y una prueba detecta la diferencia.
"""
from pathlib import Path
import csv

from .esquema import nombre_sql, HORAS

DERIVADAS_COMUNES = [
    'estado_vuelo', 'elegible_b', 'elegible_r', 'motivos_exclusion', 'clave_duplicada', 'clave_incompleta',
    'copia_exacta', 'sin_dato_llegada', 'llegada_incoherente', 'demora_extrema', 'medidas_inhabilitadas',
    'categoria_retraso', 'severidad_retraso', 'retraso_total', 'indicador_puntualidad', 'causas_evaluables',
    'retraso_total_causas', 'diferencia_causas_llegada', 'causa_principal', 'semana_iso', 'anio_iso', 'trimestre',
    'es_fin_de_semana', 'es_festivo_nominal', 'es_festivo_observado', 'es_dia_festivo', 'ruta_dirigida',
    'velocidad_implicita', 'velocidad_elevada', 'indicador_retorno_aereo_cancelado', 'conteo_aterrizajes_desvio',
    'hora_salida_programada', 'hora_llegada_programada', 'periodo_comparacion',
    'crs_elapsed_time_an', 'actual_elapsed_time_an', 'air_time_an',
    'salida_programada_local', 'salida_programada_utc', 'estado_hora_salida', 'llegada_programada_local',
    'llegada_programada_utc', 'estado_hora_llegada', 'salida_real_utc', 'llegada_real_utc']
TIPO_PARQUET_SQL = {'int8': 'smallint', 'int16': 'smallint', 'int32': 'integer', 'int64': 'bigint',
                    'float32': 'real', 'float64': 'double precision', 'string': 'text', 'str': 'text',
                    'date': 'date', 'date32': 'date', 'date32[day]': 'date', 'bool': 'boolean'}


def columna_curado(bts):
    return 'day_of_month' if bts == 'DayofMonth' else nombre_sql(bts)


def _leer(p):
    with open(p, encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def vista_descriptiva(mapeo):
    cols = [f'    v.{columna_curado(r["columna_bts"])} AS {r["nombre_consumo"]}' for r in mapeo]
    cols += [f'    v.{d}' for d in DERIVADAS_COMUNES]
    return ('CREATE OR REPLACE VIEW publica.v_vuelos_descriptivo AS\nSELECT\n'
            '    v.vuelo_id, v.periodo, v.registro_ordinal,\n'
            + ',\n'.join(cols) + ',\n'
            '    lu.descripcion AS carrier_name,   -- L_UNIQUE_CARRIERS (pedido del Data Analyst descriptivo)\n'
            '    v.elegible_s AS elegible_s_propuesta_bi\n'
            'FROM curado.vuelo v\n'
            "LEFT JOIN ref.lookup lu ON lu.catalogo = 'L_UNIQUE_CARRIERS' AND lu.codigo = v.reporting_airline;\n"
            "COMMENT ON VIEW publica.v_vuelos_descriptivo IS 'Consumo descriptivo: 51 campos de mapeo_descriptivo.csv "
            "(nombres de consumo) + derivadas comunes y banderas del contrato DA v1.1. Una fila por operación reportada.';\n")


def vista_predictiva(cols):
    sel = []
    for r in cols:
        bts, tipo = r['columna'], TIPO_PARQUET_SQL.get(r['tipo_parquet'].strip().lower(), None)
        expr = f'v.{columna_curado(bts)}'
        if bts in HORAS:                                 # HHMM local -> entero (0910 -> 910), como el script 01 del analista
            expr = f"CASE WHEN {expr} ~ '^[0-9]{{4}}$' THEN {expr}::smallint END"
        elif tipo:
            expr = f'{expr}::{tipo}'
        sel.append(f'    {expr} AS "{bts}"')
    return ('CREATE OR REPLACE VIEW publica.v_vuelos_predictivo AS\nSELECT\n'
            '    v.vuelo_id, v.periodo, v.registro_ordinal,\n'
            + ',\n'.join(sel) + ',\n'
            '    v.elegible_b AS "elegible_B", v.elegible_r AS "elegible_R", v.motivos_exclusion,\n'
            '    (v.crs_dep_time IS NOT NULL AND v.crs_arr_time IS NOT NULL AND v.crs_elapsed_time IS NOT NULL) AS horario_programado_completo,\n'
            '    v.clave_duplicada, v.estado_vuelo, v.semana_iso, v.anio_iso, v.trimestre, v.es_fin_de_semana,\n'
            '    v.es_festivo_nominal, v.es_dia_festivo, v.hora_salida_programada, v.hora_llegada_programada,\n'
            '    v.crs_elapsed_time_an, v.salida_programada_utc, v.llegada_programada_utc\n'
            'FROM curado.vuelo v;\n'
            "COMMENT ON VIEW publica.v_vuelos_predictivo IS 'Consumo predictivo: 48 columnas de columnas_seleccionadas.csv "
            "con sus nombres BTS y tipos Parquet, banderas B/R, motivos y derivadas genéricas. Las variables de congestión "
            "y rotación las calcula el Data Analyst predictivo (03_build_features.py).';\n")


def escribir_ddl_publica(rutas):
    texto, mapeo, pred = generar_ddl_publica(rutas)
    destino = Path(__file__).resolve().parents[2] / 'sql' / 'ddl' / '09_publica.sql'
    destino.write_text(texto, encoding='utf-8')
    return {'archivo': str(destino), 'campos_descriptivo': len(mapeo), 'columnas_predictivo': len(pred)}


def generar_ddl_publica(rutas):
    mapeo = _leer(rutas['mapeo_descriptivo'])
    pred = _leer(rutas['columnas_predictivo'])
    if len(mapeo) != 51 or len(pred) != 48:
        raise ValueError(f'Especificaciones inesperadas: mapeo={len(mapeo)} (51), predictivo={len(pred)} (48)')
    fijo = (Path(__file__).resolve().parents[2] / 'sql' / 'ddl' / '09_publica_fijo.sql').read_text(encoding='utf-8')
    texto = ('-- GENERADO por bts_etl.publicacion (no editar a mano): vistas de consumo.\n'
             f'-- Fuentes: {Path(rutas["mapeo_descriptivo"]).name} (51 campos), {Path(rutas["columnas_predictivo"]).name} (48 columnas).\n\n'
             '-- Las vistas de consumo se recrean completas (CREATE OR REPLACE no admite reordenar columnas).\n'
             "DO $$ DECLARE r record; BEGIN\n  FOR r IN SELECT viewname FROM pg_views WHERE schemaname = 'publica' LOOP\n"
             "    EXECUTE format('DROP VIEW IF EXISTS publica.%I CASCADE', r.viewname);\n  END LOOP;\nEND $$;\n\n"
             + vista_descriptiva(mapeo) + '\n' + vista_predictiva(pred) + '\n' + fijo + '\n' + vistas_kpi())
    return texto, mapeo, pred


# KPIs K01-K22 desde agg_ruta_mensual: una sola definición de fórmulas reutilizada en cada nivel de agrupación.
# Tasas = cociente de sumas; denominador cero -> NULL; K11 solo en agg_mediana (no aditiva).
FORMULAS_KPI = {
    'k01_volumen_b': 'sum(g.n_b)',
    'k02_llegadas_r': 'sum(g.n_r)',
    'k03_puntualidad_llegada_pct': '100 * sum(g.n_p)::numeric / nullif(sum(g.n_r), 0)',
    'k04_llegadas_retrasadas_pct': '100 * sum(g.n_t)::numeric / nullif(sum(g.n_r), 0)',
    'k05_cancelaciones_pct': '100 * sum(g.n_cancelados)::numeric / nullif(sum(g.n_b), 0)',
    'k06_desvios_pct': '100 * sum(g.n_desviados)::numeric / nullif(sum(g.n_b), 0)',
    'k07_cumplimiento_programado_pct': '100 * sum(g.n_p)::numeric / nullif(sum(g.n_b), 0)',
    'k08_demora_media_no_negativa_min': 'sum(g.sum_retraso_llegada_min)::numeric / nullif(sum(g.n_r), 0)',
    'k09_diferencia_media_con_signo_min': 'sum(g.sum_retraso_llegada)::numeric / nullif(sum(g.n_r), 0)',
    'k10_severidad_media_retrasados_min': 'sum(g.sum_retraso_retrasados)::numeric / nullif(sum(g.n_t), 0)',
    'k12_puntualidad_salida_pct_propuesto': '100 * sum(g.n_s_puntual)::numeric / nullif(sum(g.n_s), 0)',
    'k13_demora_media_salida_min_propuesto': 'sum(g.sum_retraso_salida_min)::numeric / nullif(sum(g.n_s), 0)',
    'k14_llegadas_anticipadas_pct_propuesto': '100 * sum(g.n_anticipados)::numeric / nullif(sum(g.n_r), 0)',
    'k15_retrasos_severos_pct_propuesto': '100 * sum(g.n_severos)::numeric / nullif(sum(g.n_r), 0)',
    'k17_rodaje_salida_medio_min_propuesto': 'sum(g.sum_taxi_out)::numeric / nullif(sum(g.n_taxi_out), 0)',
    'k18_diferencia_duracion_min_propuesto': 'sum(g.sum_diferencia_duracion)::numeric / nullif(sum(g.n_duracion_eval), 0)',
    'k19_recuperacion_en_vuelo_min_propuesto': 'sum(g.sum_recuperacion)::numeric / nullif(sum(g.n_recuperacion_eval), 0)',
    'k20a_cancel_aerolinea_pct_propuesto': '100 * sum(g.n_cancel_a)::numeric / nullif(sum(g.n_cancelados), 0)',
    'k20b_cancel_clima_pct_propuesto': '100 * sum(g.n_cancel_b)::numeric / nullif(sum(g.n_cancelados), 0)',
    'k20c_cancel_nas_pct_propuesto': '100 * sum(g.n_cancel_c)::numeric / nullif(sum(g.n_cancelados), 0)',
    'k20d_cancel_seguridad_pct_propuesto': '100 * sum(g.n_cancel_d)::numeric / nullif(sum(g.n_cancelados), 0)',
    'k21_retornos_puerta_pct_propuesto': '100 * sum(g.n_retorno_puerta)::numeric / nullif(sum(g.n_b), 0)',
    'k22_minutos_retraso_llegada_propuesto': 'sum(g.sum_retraso_llegada_min)',
}
DENOMINADORES = ['n_b', 'n_r', 'n_p', 'n_t', 'n_s', 'n_cancelados', 'n_desviados', 'n_excluidos', 'n_filas']
NIVELES_KPI = {
    'global': ([], []),
    'anual': (['d.anio'], ['anio']),
    'mensual': (['d.anio_mes'], ['anio_mes']),
    'periodo_comparacion': (['d.periodo_comparacion'], ['periodo_comparacion']),
    'anual_aerolinea': (['d.anio', 'a.codigo_aerolinea', 'a.nombre_actual'], ['anio', 'codigo_aerolinea', 'aerolinea']),
    'anual_origen': (['d.anio', 'o.airport_id', 'o.codigo_aeropuerto'], ['anio', 'origen_airport_id', 'origen_codigo']),
}


def vistas_kpi():
    out = []
    for nivel, (exprs, alias) in NIVELES_KPI.items():
        sel = [f'{e} AS {a}' for e, a in zip(exprs, alias)]
        sel += [f'sum(g.{c}) AS {c}' for c in DENOMINADORES]
        sel += [f'{f} AS {k}' for k, f in FORMULAS_KPI.items()]
        grupo = f"\nGROUP BY {', '.join(exprs)}" if exprs else ''
        out.append(f"CREATE OR REPLACE VIEW publica.v_kpi_{nivel} AS\nSELECT {', '.join(sel)}\n"
                   "FROM dw.agg_ruta_mensual g\nJOIN dw.dim_fecha d ON d.fecha_key = g.mes_key\n"
                   "JOIN dw.dim_aerolinea a ON a.aerolinea_key = g.aerolinea_key\n"
                   f"JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = g.aeropuerto_origen_key{grupo};\n")
    return '\n'.join(out)
