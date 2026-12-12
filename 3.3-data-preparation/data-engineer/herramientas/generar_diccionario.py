"""Genera docs/diccionario_de_datos.md desde el catálogo real de PostgreSQL y las especificaciones de consumo.
Uso: python -I herramientas/generar_diccionario.py
"""
from pathlib import Path
import csv
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'src'))
from bts_etl.config import cargar_todo
from bts_etl.bd import consultar
from bts_etl.esquema import COLUMNAS, nombre_sql, tipo_sql, MINUTOS, HORAS, FLAGS
from bts_etl.publicacion import columna_curado

# Hechos <- curado (40_hechos_periodo.sql)
FACT = {'numero_vuelo': 'flight_number_reporting_airline', 'matricula': 'tail_number', 'hora_salida_programada': 'crs_dep_time',
        'hora_llegada_programada': 'crs_arr_time', 'hora_salida_real': 'dep_time', 'hora_llegada_real': 'arr_time',
        'hora_despegue': 'wheels_off', 'hora_aterrizaje': 'wheels_on', 'hora_primera_salida': 'first_dep_time',
        'cancelado': 'cancelled', 'desviado': 'diverted', 'llegada_retrasada_15': 'arr_del15 (solo R)',
        'salida_retrasada_15': 'dep_del15', 'retraso_salida': 'dep_delay', 'retraso_salida_min': 'dep_delay_minutes',
        'retraso_llegada': 'arr_delay', 'retraso_llegada_min': 'arr_delay_minutes', 'taxi_out': 'taxi_out', 'taxi_in': 'taxi_in',
        'duracion_programada': 'crs_elapsed_time_an', 'duracion_real': 'actual_elapsed_time_an', 'tiempo_aire': 'air_time_an',
        'distancia': 'distance', 'demora_aerolinea': 'carrier_delay', 'demora_clima': 'weather_delay', 'demora_nas': 'nas_delay',
        'demora_seguridad': 'security_delay', 'demora_avion_tardio': 'late_aircraft_delay',
        'tiempo_retorno_puerta_total': 'total_add_g_time', 'tiempo_retorno_puerta_max': 'longest_add_g_time',
        'desvio_llego_destino': 'div_reached_dest', 'desvio_duracion_real': 'div_actual_elapsed_time_an',
        'desvio_retraso_llegada': 'div_arr_delay', 'desvio_distancia': 'div_distance'}
INTRO = ['# Diccionario de datos',
         '',
         'Este diccionario describe los datos tal como quedaron en la base: el mapeo de los 109 campos de BTS a cada capa y a cada dataset, y las tablas de cada esquema con sus columnas, tipos, nulabilidad y comentarios. Se generó con `herramientas/generar_diccionario.py` desde el catálogo de PostgreSQL (`bts_vuelos`) y las especificaciones de consumo, así que refleja la estructura real y no una descripción aparte.',
         '',
         'Unidades: minutos en demoras y duraciones, millas en distancias y HHMM en hora local del aeropuerto en las horas originales. Las horas normalizadas son `timestamptz` en UTC.',
         '',
         '| Documento complementario | Contenido |',
         '|---|---|',
         '| `1-data-administrator` (diccionario de 109 campos) | Significado de negocio de cada campo BTS; el paquete de datos lo incluye como `campos_bts_109_data_administrator.csv` |',
         '| Diccionarios del paquete de datos (`descriptivo.csv`, `predictivo.csv`, `modelo_dimensional_*.csv`, `referencia_*.csv`) | Una fila por columna de cada archivo exportado, con tipo, descripción, unidad, origen y tratamiento; el predictivo agrega el uso en el modelo |',
         '| `variables_derivadas_contrato.csv` (paquete de datos) | Definición de cada variable derivada del contrato |',
         '| `datasets.md` | Qué columnas trae cada dataset y qué banderas usa |',
         '| `calidad_de_datos.md` | Reglas aplicadas a cada campo |',
         '']
INV_FACT = {}
for k, v in FACT.items():
    INV_FACT.setdefault(v.split(' ')[0], k)


def main():
    cfg, _, rutas = cargar_todo()
    pg = cfg['postgres']
    mapeo = {r['columna_bts']: r['nombre_consumo'] for r in csv.DictReader(open(rutas['mapeo_descriptivo'], encoding='utf-8-sig'))}
    pred = {r['columna']: r['uso_en_modelo'] for r in csv.DictReader(open(rutas['columnas_predictivo'], encoding='utf-8-sig'))}
    cur_cols = {r[0]: r[1] for r in consultar(pg, """SELECT a.attname, format_type(a.atttypid, a.atttypmod) FROM pg_attribute a
        WHERE a.attrelid = 'curado.vuelo'::regclass AND a.attnum > 0 AND NOT a.attisdropped""")}
    out = list(INTRO) + [
           '## 1. Mapeo de los 109 campos BTS', '',
           '| # | Campo BTS | Staging (tipo) | Curado (tipo) | Hecho dw | Descriptivo (51) | Predictivo (48) | Tratamiento |',
           '|---|---|---|---|---|---|---|---|']
    for i, c in enumerate(COLUMNAS, 1):
        st = nombre_sql(c); cu = columna_curado(c)
        en_cur = cu in cur_cols
        trat = []
        if c.startswith(('Div4', 'Div5')):
            trat.append('excluido de consumo (RD13: vacío en 132 meses)')
        if c in ('CRSElapsedTime', 'ActualElapsedTime', 'AirTime', 'DivActualElapsedTime'):
            trat.append(f'RD06: {cu}_an (> 0)')
        if c in HORAS:
            trat.append('HHMM local conservado; 2400 = día siguiente (RD12)')
        if c in MINUTOS or c in ('Distance', 'DivDistance', 'Flights'):
            trat.append('entero verificado → smallint')
        if c in ('DepDelay', 'ArrDelay'):
            trat.append('signo conservado (RD03)')
        if c == 'DivAirportLandings':
            trat.append('9 = retorno aéreo y cancelación (RD10)')
        if c == 'CancellationCode':
            trat.append('D = seguridad (contexto COVID-19 2020)')
        out.append(f'| {i} | {c} | {st} ({tipo_sql(c)}) | {cu + " (" + cur_cols[cu] + ")" if en_cur else "—"} | '
                   f'{INV_FACT.get(cu, "")} | {mapeo.get(c, "")} | {pred.get(c, "")} | {"; ".join(trat)} |')
    out += ['', 'Columna física 110 (sin nombre): conservada en staging (`col_110_sin_nombre`), excluida de curado y consumo (RD13).', '']
    for esquema, titulo in (('curado', '2. Capa curada'), ('dw', '3. Modelo dimensional'), ('ref', '4. Referencias'),
                            ('control', '5. Control'), ('calidad', '6. Calidad'), ('clima', '7. Clima (piloto)')):
        out += [f'## {titulo} (`{esquema}`)', '']
        tablas = consultar(pg, f"""SELECT c.relname, coalesce(obj_description(c.oid), '') FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = '{esquema}' AND c.relkind IN ('r','p')
              AND NOT c.relispartition ORDER BY 1""")
        for t, desc in tablas:
            out += [f'### `{esquema}.{t}`' + (f' — {desc}' if desc else ''), '', '| Columna | Tipo | Nulo | Comentario |', '|---|---|---|---|']
            for col, tipo, nn, com in consultar(pg, f"""SELECT a.attname, format_type(a.atttypid, a.atttypmod),
                    CASE WHEN a.attnotnull THEN 'no' ELSE 'sí' END, coalesce(col_description(a.attrelid, a.attnum), '')
                    FROM pg_attribute a WHERE a.attrelid = '{esquema}.{t}'::regclass AND a.attnum > 0 AND NOT a.attisdropped
                    ORDER BY a.attnum"""):
                out.append(f'| {col} | {tipo} | {nn} | {com.replace("|", "/")} |')
            out.append('')
    out += ['## 8. Vistas de consumo (`publica`)', '']
    for v, in consultar(pg, "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                            "WHERE n.nspname = 'publica' AND c.relkind = 'v' ORDER BY 1"):
        n = consultar(pg, f"SELECT count(*) FROM pg_attribute WHERE attrelid = 'publica.{v}'::regclass AND attnum > 0")[0][0]
        out.append(f'- `publica.{v}` ({n} columnas)')
    (BASE / 'docs' / 'diccionario_de_datos.md').write_text('\n'.join(out) + '\n', encoding='utf-8')
    print('docs/diccionario_de_datos.md', len(out), 'líneas')


if __name__ == '__main__':
    main()
