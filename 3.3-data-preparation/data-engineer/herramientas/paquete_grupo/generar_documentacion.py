"""Genera la documentación, diccionarios y diagrama del paquete Data_Engineering_Grupo_3 en una carpeta pequeña
(indicada como argumento). Los datos NO se copian: el ZIP los toma directamente de salidas/.
Uso (con .venv): python -I herramientas/paquete_grupo/generar_documentacion.py <carpeta_destino>"""
from pathlib import Path
import csv, json, sys, shutil
import pyarrow.parquet as pq

DE = Path(__file__).resolve().parents[2]
REPO = DE.parent / 'coordinacion' / 'test' / 'data-analysis-project'
SAL = DE / 'salidas'
DEST = Path(sys.argv[1])
if DEST.exists():
    shutil.rmtree(DEST)
DEST.mkdir(parents=True)


def leer_csv(p):
    with open(p, encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- fuentes de descripciones
dic_bts = {r['columna']: r for r in leer_csv(REPO / '1-data-administrator/metadatos/diccionario_datos_definitivo.csv')}
cons2bts = {r['nombre_consumo']: r['columna_bts'] for r in leer_csv(REPO / '1-data-administrator/metadatos/mapeo_descriptivo.csv')}
derivadas = {r['variable']: r['definicion'] for r in leer_csv(REPO / '1-data-administrator/metadatos/diccionario_variables_derivadas.csv')}
pred_uso = {r['columna']: (r['uso_en_modelo'], r.get('clasificacion_checklist', ''), r.get('detalle', ''))
            for r in leer_csv(REPO / '4-data-analyst-predictivo/docs/columnas_seleccionadas.csv')}
modelo_bi = {(r['tabla'], r['campo']): r for r in leer_csv(REPO / '2-bi-analyst/modelo/diccionario_modelo.csv')}
EXTRA = {
    'vuelo_id': ('Identificador técnico de la operación: periodo × 10^7 + ordinal del registro en el CSV mensual', 'ETL', 'Clave primaria; permite volver al archivo y línea original'),
    'periodo': ('Año y mes del archivo de origen (AAAAMM)', 'ETL', 'Partición'),
    'registro_ordinal': ('Posición del registro en el CSV mensual (1 = primera fila de datos)', 'ETL', 'Linaje'),
    'elegible_s': ('Población S: B, no cancelado y terna de salida presente y coherente', 'ETL (definición BI, contrato DA rev. 1.2)', 'Aceptada para validación técnica; aceptación final pendiente del tablero; no modifica B/R'),
    'elegible_s_propuesta_bi': ('Población S (ver elegible_s); el nombre de la columna se conserva', 'ETL (definición BI, contrato DA rev. 1.2)', 'Aceptada para validación técnica; aceptación final pendiente del tablero'),
    'clave_incompleta': ('Falta algún componente de la clave candidata', 'ETL (RD09)', 'Fila fuera de B/R'),
    'copia_exacta': ('El registro es idéntico a otro (misma huella SHA-256)', 'ETL (RD04)', 'En el histórico: 0 casos'),
    'llegada_incoherente': ('Regular con terna de llegada presente pero incoherente', 'ETL (Q07)', 'Fila fuera de R'),
    'demora_extrema': ('DepDelay, ArrDelay o DivArrDelay > 1.440 min', 'ETL (RD05)', 'Advertencia; no se recorta'),
    'medidas_inhabilitadas': ('Lista de duraciones inhabilitadas (campo:negativa | campo:cero)', 'ETL (RD06)', 'El valor original se conserva'),
    'velocidad_elevada': ('Velocidad implícita > 700 mph', 'ETL (RD05/C11)', 'Advertencia'),
    'hora_salida_programada': ('Hora programada de salida 0–23 (2400 → 0); equivale a dep_hour', 'ETL', ''),
    'hora_llegada_programada': ('Hora programada de llegada 0–23; equivale a arr_hour', 'ETL', ''),
    'periodo_comparacion': ('2011-2019 o 2020-2021', 'ETL', 'Comparación pre/post pandemia'),
    'crs_elapsed_time_an': ('CRSElapsedTime analítico: valor si > 0, si no NULL', 'ETL (RD06)', 'Usar en cálculos de duración'),
    'actual_elapsed_time_an': ('ActualElapsedTime analítico: valor si > 0', 'ETL (RD06)', ''),
    'air_time_an': ('AirTime analítico: valor si > 0', 'ETL (RD06)', ''),
    'salida_programada_local': ('Fecha y hora local de salida programada (2400 = día siguiente)', 'ETL (RD12)', ''),
    'salida_programada_utc': ('Salida programada en UTC (zona IANA del origen, con DST)', 'ETL', 'NULL si la hora no existe o es ambigua sin resolver'),
    'estado_hora_salida': ('Resultado de la normalización de la salida', 'ETL', 'normalizada | ambigua_dst_resuelta | hora_inexistente_dst | ...'),
    'llegada_programada_local': ('Fecha y hora local de llegada programada, deducida con CRSElapsedTime', 'ETL', ''),
    'llegada_programada_utc': ('Llegada programada en UTC', 'ETL', 'Solo si reproduce CRSArrTime en la zona del destino'),
    'estado_hora_llegada': ('Resultado de la normalización de la llegada', 'ETL', 'resuelta_por_duracion | sin_duracion_valida | incoherente_con_duracion'),
    'salida_real_utc': ('Salida real UTC = programada UTC + DepDelay (verificada contra DepTime)', 'ETL', ''),
    'llegada_real_utc': ('Llegada real UTC = programada UTC + ArrDelay (verificada contra ArrTime)', 'ETL', ''),
    'carrier_name': ('Nombre de la aerolínea según L_UNIQUE_CARRIERS', 'Catálogo BTS', ''),
    'horario_programado_completo': ('CRSDepTime, CRSArrTime y CRSElapsedTime presentes', 'ETL', 'Población del modelo = elegible_R y horario completo'),
    'elegible_B': ('Pertenece a la población B (contrato DA v1.1)', 'ETL', ''), 'elegible_R': ('Pertenece a la población R', 'ETL', ''),
    'velocidad_implicita': ('60 × Distance / AirTime (mph), solo con ambas > 0', 'ETL', 'No aditiva'),
}
GEN = {
    'elegible_b': 'Pertenece a la población B (contrato DA v1.1)', 'elegible_r': 'Pertenece a la población R (contrato DA v1.1)',
    'mes_key': 'Primer día del mes (AAAAMM01), FK a dim_fecha', 'aerolinea_key': 'FK a dim_aerolinea (versión SCD2)',
    'aeropuerto_origen_key': 'FK a dim_aeropuerto, rol origen (= AirportSeqID)', 'aeropuerto_destino_key': 'FK a dim_aeropuerto, rol destino (= AirportSeqID)',
    'grupo_retraso_key': 'FK a dim_grupo_retraso (grupo BTS de 15 min; -99 no evaluable)', 'causa': 'aerolinea | clima | nas | seguridad | avion_tardio',
    'version_datos': 'Versión de datos del ETL que generó la fila', 'version_reglas': 'Versión de las reglas de negocio (RD-1.1)',
    'nivel': 'Nivel de agregación de la mediana (total, anio, anio_aerolinea, anio_origen, anio_destino, mes)', 'clave_nivel': 'Valor de la clave del nivel (código de aerolínea, airport_id o total)',
    'dia_semana': 'Día ISO (1 = lunes … 7 = domingo)', 'franja': 'madrugada (0–5), mañana (6–11), tarde (12–17), noche (18–23) de la salida programada',
    'rango_distancia': 'corta (<500 mi), media (500–1.499), larga (≥1.500)', 'nombre_dot': 'Nombre del DOT_ID en L_AIRLINE_ID',
    'tramo_catalogo': 'Ordinal(es) de L_CARRIER_HISTORY que originan la versión', 'es_transicion': 'Versión de año de transición entre dos tramos del mismo código',
    'primera_fecha_observada': 'Primera FlightDate observada para la versión', 'ultima_fecha_observada': 'Última FlightDate observada',
    'origen_vigencia': 'Origen de las fechas de vigencia', 'pais_iso': 'País ISO del aeropuerto', 'zona_iana': 'Zona horaria IANA asignada al aeropuerto',
    'nota': 'Nota de interpretación (p. ej. código D y COVID-19)', 'filas': 'Filas cargadas del archivo mensual',
    'id_ejecucion_staging': 'Ejecución que generó el staging', 'id_ejecucion_curado': 'Ejecución que generó el curado',
    'grupo_distancia_ref': 'Grupo de distancia más frecuente de la ruta', 'anio': 'Año', 'mes': 'Mes', 'anio_mes': 'AAAA-MM',
    'codigo_aerolinea': 'Código de aerolínea (Reporting_Airline)', 'aerolinea': 'Nombre actual de la aerolínea', 'aerolinea_historica': 'Nombre del tramo histórico',
    'tipo_operador': 'red_principal | bajo_costo | regional (convención BI)', 'grupo_corporativo_actual': 'Código absorbente tras fusiones (convención BI)',
    'origen_airport_id': 'AirportID estable del origen', 'origen_codigo': 'Código IATA del origen', 'minutos': 'Minutos atribuidos a la causa',
    'airport_id': 'AirportID estable', 'codigo_aeropuerto': 'Código IATA', 'estado_codigo': 'Estado (abreviatura)',
    'offset_estandar_catalogo': 'Offset UTC estándar según Master Coordinate', 'regla_asignacion': 'Regla usada para asignar la zona',
    'offset_estandar_zona': 'Offset estándar de la zona IANA (verificación)', 'coincide_offset': 'La zona coincide con el catálogo',
    'fecha': 'Fecha', 'dia_mes': 'Día del mes', 'dia_semana_iso': 'Día ISO de la semana', 'nombre_festivo': 'Festivos observados ese día',
    'nombre_festivo_nominal': 'Festivos en su fecha nominal', 'cobertura_validada': 'La fecha está en la cobertura validada 2011–2021',
    'codigo': 'Código', 'ordinal': 'Línea del catálogo', 'nombre': 'Nombre', 'anio_inicio': 'Año de inicio del tramo', 'anio_fin': 'Año de fin del tramo (vacío = vigente)',
    'catalogo': 'Catálogo BTS', 'archivo': 'Archivo', 'url': 'URL de descarga', 'filas_datos': 'Filas', 'bytes': 'Tamaño', 'sha256': 'SHA-256',
    'sha256_verificado': 'SHA-256 recalculado coincide', 'fecha_descarga_utc': 'Fecha de descarga', 'version_catalogos': 'Versión del conjunto de catálogos',
    'fuente': 'Fuente', 'evento': 'Festivo', 'anio_nominal': 'Año del festivo', 'fecha_nominal': 'Fecha nominal', 'fecha_observada': 'Fecha observada (federal)',
    'regla_nominal': 'Regla de fecha nominal', 'regla_observancia': 'Regla de observancia', 'version': 'Versión', 'poblacion': 'Población afectada (B o R)',
    'regla': 'Regla del contrato', 'clase': 'error | advertencia | informativo', 'descripcion': 'Descripción', 'cargado_utc': 'Momento de carga',
}
UNIDADES = {'retraso': 'minutos', 'demora': 'minutos', 'tiempo': 'minutos', 'duracion': 'minutos', 'taxi': 'minutos',
            'distancia': 'millas', 'diferencia': 'minutos', 'recuperacion': 'minutos'}


def unidad_de(nombre, bts=None):
    if bts and bts in dic_bts and dic_bts[bts].get('unidad') not in (None, '', 'no corresponde'):
        return dic_bts[bts]['unidad']
    for k, v in UNIDADES.items():
        if k in nombre:
            return v
    return ''


def fila(nombre, tipo, bts=None, tabla=None):
    if bts and bts in dic_bts:
        d = dic_bts[bts]
        return [nombre, tipo, d['descripcion'], unidad_de(nombre, bts), f'BTS: {bts}', d.get('tratamiento_definitivo', '')]
    if nombre in EXTRA:
        e = EXTRA[nombre]
        return [nombre, tipo, e[0], unidad_de(nombre), e[1], e[2]]
    if nombre in derivadas:
        return [nombre, tipo, derivadas[nombre], unidad_de(nombre), 'Derivada (contrato DA v1.1)', '']
    if nombre in GEN:
        return [nombre, tipo, GEN[nombre], unidad_de(nombre), 'ETL / modelo dimensional', '']
    otro = next((m for (t, c), m in modelo_bi.items() if c == nombre), None)
    if tabla and (tabla, nombre) not in modelo_bi and otro:
        return [nombre, tipo, otro['descripcion'], unidad_de(nombre), otro['origen'], otro['rol']]
    if tabla and (tabla, nombre) in modelo_bi:
        m = modelo_bi[(tabla, nombre)]
        return [nombre, tipo, m['descripcion'], unidad_de(nombre), m['origen'], m['rol']]
    if nombre.startswith('n_'):
        return [nombre, tipo, f'Conteo de operaciones ({nombre[2:].replace("_", " ")})', 'operaciones', 'Agregado de fact_vuelos', 'Aditivo: sumar y dividir sumas']
    if nombre.startswith('sum_'):
        return [nombre, tipo, f'Suma de {nombre[4:].replace("_", " ")}', unidad_de(nombre), 'Agregado de fact_vuelos', 'Aditivo']
    if nombre.startswith('k') and nombre[1:3].isdigit():
        k = int(nombre[1:3])
        estado = ('Contrato DA 1.1 (aprobado); mediana: solo en niveles precalculados' if k == 11 else 'Contrato DA 1.1 (aprobado)' if k <= 11
                  else 'Aceptado para validación técnica (contrato DA rev. 1.2); aceptación final pendiente del tablero')
        return [nombre, tipo, 'Indicador ' + nombre.upper().split('_')[0] + ' (ver poblaciones_e_indicadores.md)', '', 'Vista de KPI', estado]
    for rol in ('origen', 'destino'):
        if nombre.startswith(rol + '_'):
            base = nombre[len(rol) + 1:]
            return [nombre, tipo, f'{GEN.get(base, base.replace("_", " "))} del aeropuerto de {rol} (vista de rol)', '', 'dim_aeropuerto', '']
    if nombre.startswith('version_'):
        return [nombre, tipo, f'Versión ({nombre[8:]})', '', 'ETL', 'Trazabilidad']
    return [nombre, tipo, '', '', '', '']


CAB = ['columna', 'tipo', 'descripcion', 'unidad', 'origen', 'tratamiento_o_uso']
dicdir = DEST / 'documentacion' / 'diccionarios'
dicdir.mkdir(parents=True)


def escribir_dic(nombre, filas, extra_cab=None):
    with open(dicdir / f'{nombre}.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(CAB + (extra_cab or []))
        w.writerows(filas)


def esquema(p):
    return [(f.name, str(f.type)) for f in pq.read_schema(p)]


desc = next((SAL / 'parquet/descriptivo').rglob('*.parquet'))
escribir_dic('descriptivo', [fila(n, t, cons2bts.get(n)) for n, t in esquema(desc)])
pred = next((SAL / 'parquet/predictivo').rglob('*.parquet'))
filas = []
for n, t in esquema(pred):
    base = fila(n, t, n if n in dic_bts else None)
    u = pred_uso.get(n, ('', '', ''))
    filas.append(base + [u[0], u[1]])
escribir_dic('predictivo', filas, ['uso_en_modelo', 'clasificacion_predictivo'])
for p in sorted((SAL / 'bi').glob('*.parquet')):
    escribir_dic(f'modelo_dimensional_{p.stem}', [fila(n, t, tabla=p.stem) for n, t in esquema(p)])
fv = next((SAL / 'parquet/hechos/fact_vuelos').rglob('*.parquet'))
escribir_dic('modelo_dimensional_fact_vuelos', [fila(n, t, tabla='fact_vuelos') for n, t in esquema(fv)])
escribir_dic('modelo_dimensional_fact_desvio_aterrizaje',
             [fila(n, t, tabla='fact_desvio_aterrizaje') for n, t in esquema(SAL / 'parquet/hechos/fact_desvio_aterrizaje.parquet')])
for p in sorted((SAL / 'parquet/hechos/referencias').glob('*.parquet')):
    escribir_dic(f'referencia_{p.stem}', [fila(n, t) for n, t in esquema(p)])
# Diccionario BTS completo del Data Administrator (109 campos) como referencia única
shutil.copy2(REPO / '1-data-administrator/metadatos/diccionario_datos_definitivo.csv', dicdir / 'campos_bts_109_data_administrator.csv')
shutil.copy2(REPO / '1-data-administrator/metadatos/diccionario_variables_derivadas.csv', dicdir / 'variables_derivadas_contrato.csv')
print('diccionarios:', len(list(dicdir.glob('*.csv'))))
