"""Pruebas de INTEGRACIÓN contra PostgreSQL real (base aislada `bts_pruebas` de la instancia del proyecto).

Ejecutan el DDL y las plantillas SQL reales (identidad, curado, dimensiones, hechos, agregados, controles globales)
sobre filas sintéticas que cubren cada regla RD01-RD14, poblaciones B/R/S, causas, calendario, DST y 2400.
Se omiten si la instancia del proyecto no está disponible. Nunca tocan `bts_vuelos` ni el PostgreSQL nativo.
Uso: python -I -B -m unittest discover -s tests/integracion -v
"""
from pathlib import Path
import hashlib
import sys
import unittest

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / 'src'))

from bts_etl.config import cargar_todo
from bts_etl.bd import psql, consultar, DestinoNoPermitido
from bts_etl import transformar as T
from bts_etl.orquestador import inicializar

CFG, _, RUTAS = cargar_todo()
PG = dict(CFG['postgres'], base='bts_pruebas')
ESQUEMAS = ['clima', 'publica', 'dw', 'curado', 'ref', 'staging', 'calidad', 'control']


def disponible():
    try:
        consultar(PG, 'SELECT 1', base='bts_pruebas')
        return True
    except Exception:
        return False


def h(x):
    return "'\\x" + hashlib.sha256(str(x).encode()).hexdigest() + "'::bytea"


COLS = ['periodo', 'registro_ordinal', 'huella_fila', 'year', 'quarter', 'month', 'dayof_month', 'day_of_week', 'flight_date',
        'reporting_airline', 'dot_id_reporting_airline', 'tail_number', 'flight_number_reporting_airline',
        'origin_airport_id', 'origin_airport_seq_id', 'origin', 'dest_airport_id', 'dest_airport_seq_id', 'dest',
        'crs_dep_time', 'dep_time', 'dep_delay', 'dep_delay_minutes', 'dep_del15', 'departure_delay_groups', 'dep_time_blk',
        'taxi_out', 'crs_arr_time', 'arr_time', 'arr_delay', 'arr_delay_minutes', 'arr_del15', 'arrival_delay_groups',
        'arr_time_blk', 'cancelled', 'cancellation_code', 'diverted', 'crs_elapsed_time', 'actual_elapsed_time', 'air_time',
        'flights', 'distance', 'distance_group', 'carrier_delay', 'weather_delay', 'nas_delay', 'security_delay',
        'late_aircraft_delay', 'div_airport_landings', 'div1_airport', 'div1_airport_id', 'div1_airport_seq_id']


@unittest.skipUnless(disponible(), 'instancia PostgreSQL del proyecto no disponible (127.0.0.1:5433)')
class TestFlujoCompletoSintetico(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert PG['base'] == 'bts_pruebas'
        psql(PG, ' '.join(f'DROP SCHEMA IF EXISTS {e} CASCADE;' for e in ESQUEMAS), exigir_marcador=False)
        inicializar(PG, marcar_docker=True)
        T.cargar_referencias(PG, RUTAS, 'prueba')
        seq = {r[0]: int(r[1]) for r in consultar(PG, """SELECT airport, airport_seq_id FROM ref.master_cord
               WHERE airport IN ('JFK','LAX','ORD','PHX') AND airport_start_date <= '2017-03-15'
                 AND coalesce(airport_thru_date, '9999-12-31') >= '2017-03-15' AND airport_country_code_iso = 'US'""")}
        ids = {r[0]: int(r[1]) for r in consultar(PG, "SELECT airport, airport_id FROM ref.master_cord WHERE airport_seq_id IN ("
                                                       + ','.join(map(str, seq.values())) + ')')}
        cls.ids, cls.seq = ids, seq

        def fila(p, o, fecha, ori='JFK', des='LAX', huella=None, **k):
            y, m, d = map(int, fecha.split('-'))
            import datetime
            dt = datetime.date(y, m, d)
            base = dict(periodo=p, registro_ordinal=o, huella_fila=h(huella or (p, o)), year=y, quarter=1 + (m - 1) // 3,
                        month=m, dayof_month=d, day_of_week=dt.isoweekday(), flight_date=f"'{fecha}'",
                        reporting_airline="'AA'", dot_id_reporting_airline=19805, tail_number="'N1'",
                        flight_number_reporting_airline="'100'", origin_airport_id=ids[ori], origin_airport_seq_id=seq[ori],
                        origin=f"'{ori}'", dest_airport_id=ids[des], dest_airport_seq_id=seq[des], dest=f"'{des}'",
                        crs_dep_time="'0800'", dep_time="'0810'", dep_delay=10, dep_delay_minutes=10, dep_del15=0,
                        departure_delay_groups=0, dep_time_blk="'0800-0859'", taxi_out=15, crs_arr_time="'1115'",
                        arr_time="'1135'", arr_delay=20, arr_delay_minutes=20, arr_del15=1, arrival_delay_groups=1,
                        arr_time_blk="'1100-1159'", cancelled=0, cancellation_code='NULL', diverted=0, crs_elapsed_time=375,
                        actual_elapsed_time=385, air_time=330, flights=1, distance=2475, distance_group=10,
                        carrier_delay=0, weather_delay=0, nas_delay=20, security_delay=0, late_aircraft_delay=0,
                        div_airport_landings='NULL', div1_airport='NULL', div1_airport_id='NULL', div1_airport_seq_id='NULL')
            base.update(k)
            return '(' + ', '.join(str(base[c]) for c in COLS) + ')'

        N = 'NULL'
        lleg_nula = dict(arr_time=N, arr_delay=N, arr_delay_minutes=N, arr_del15=N, arrival_delay_groups=N, actual_elapsed_time=N,
                         air_time=N, carrier_delay=N, weather_delay=N, nas_delay=N, security_delay=N, late_aircraft_delay=N)
        f = [
            fila(201703, 1, '2017-03-01'),                                                         # regular válido
            fila(201703, 2, '2017-03-01', cancelled=1, cancellation_code="'B'", dep_time=N, dep_delay=N, dep_delay_minutes=N,
                 dep_del15=N, departure_delay_groups=N, taxi_out=N, **lleg_nula, flight_number_reporting_airline="'2'"),
            fila(201703, 3, '2017-03-01', diverted=1, div_airport_landings=1, div1_airport="'ORD'", div1_airport_id=ids['ORD'],
                 div1_airport_seq_id=seq['ORD'], flight_number_reporting_airline="'3'", **lleg_nula),
            fila(201703, 4, '2017-03-01', cancelled=1, diverted=1, cancellation_code="'A'", flight_number_reporting_airline="'4'", **lleg_nula),
            fila(201703, 5, '2017-03-01', crs_dep_time=N, flight_number_reporting_airline="'5'"),          # clave incompleta
            fila(201703, 6, '2017-03-02', flight_number_reporting_airline="'6'", tail_number="'N6A'"),     # colisión de clave
            fila(201703, 7, '2017-03-02', flight_number_reporting_airline="'6'", tail_number="'N6B'"),
            fila(201703, 8, '2017-03-03', flight_number_reporting_airline="'8'", huella='copia'),          # copia exacta
            fila(201703, 9, '2017-03-03', flight_number_reporting_airline="'8'", huella='copia'),
            fila(201703, 10, '2017-03-04', arr_delay=N, flight_number_reporting_airline="'10'"),           # sin dato llegada
            fila(201703, 11, '2017-03-04', arr_del15=0, flight_number_reporting_airline="'11'"),           # terna incoherente
            fila(201703, 12, '2017-03-05', crs_elapsed_time=-30, flight_number_reporting_airline="'12'"),  # RD06 negativa
            fila(201703, 13, '2017-03-05', air_time=0, flight_number_reporting_airline="'13'"),            # RD06 cero
            fila(201703, 14, '2017-03-06', dep_delay=1500, dep_delay_minutes=1500, dep_del15=1, departure_delay_groups=12,
                 arr_delay=1500, arr_delay_minutes=1500, arrival_delay_groups=12, dep_time="'0820'", arr_time="'1135'",
                 carrier_delay=1500, nas_delay=0, flight_number_reporting_airline="'14'"),                 # RD05 extrema
            fila(201703, 15, '2017-03-15', 'ORD', 'JFK', crs_dep_time="'2400'", crs_arr_time="'0330'", crs_elapsed_time=150,
                 dep_time=N, arr_time=N, flight_number_reporting_airline="'15'"),                           # RD12 2400
            fila(201703, 16, '2017-03-12', crs_dep_time="'0230'", flight_number_reporting_airline="'16'"), # DST inexistente
            fila(201703, 17, '2017-03-07', arr_delay=30, arr_delay_minutes=30, arrival_delay_groups=2, weather_delay=N,
                 nas_delay=30, arr_time="'1145'", flight_number_reporting_airline="'17'"),                 # causa ausente
            fila(201703, 18, '2017-03-07', arr_delay=30, arr_delay_minutes=30, arrival_delay_groups=2, nas_delay=29,
                 arr_time="'1145'", flight_number_reporting_airline="'18'"),                               # suma fuera de tolerancia
            fila(201703, 19, '2017-03-08', cancelled=1, cancellation_code="'A'", div_airport_landings=9,
                 flight_number_reporting_airline="'19'", **lleg_nula),                                     # código 9
            fila(201703, 20, '2017-03-20', 'PHX', 'LAX', crs_dep_time="'1000'", crs_arr_time="'1120'", crs_elapsed_time=80,
                 dep_time=N, arr_time=N, flight_number_reporting_airline="'20'"),                          # Arizona sin DST
            fila(201703, 21, '2017-04-01', flight_number_reporting_airline="'21'"),                        # fuera de periodo
            fila(201703, 22, '2017-03-09', arr_delay=-5, arr_delay_minutes=0, arr_del15=0, arrival_delay_groups=-1,
                 arr_time="'1110'", carrier_delay=N, weather_delay=N, nas_delay=N, security_delay=N, late_aircraft_delay=N,
                 flight_number_reporting_airline="'22'"),                                                   # anticipado
            fila(201711, 1, '2017-11-05', crs_dep_time="'0130'", crs_arr_time="'0330'", crs_elapsed_time=360,
                 dep_time=N, arr_time=N, flight_number_reporting_airline="'31'"),                          # DST ambigua
            fila(202106, 1, '2021-06-18', flight_number_reporting_airline="'41'"),                         # Juneteenth observado
            fila(202106, 2, '2021-06-19', flight_number_reporting_airline="'42'"),                         # Juneteenth nominal
        ]
        partes = ' '.join(f'CREATE TABLE IF NOT EXISTS staging.vuelos_p{p} PARTITION OF staging.vuelos FOR VALUES IN ({p});'
                          for p in (201703, 201711, 202106))
        psql(PG, partes + f"INSERT INTO staging.vuelos ({', '.join(COLS)}) VALUES " + ',\n'.join(f) + ';')
        cls.n = {201703: 22, 201711: 1, 202106: 2}
        psql(PG, ' '.join(
            f"INSERT INTO control.archivo_fuente VALUES ({p}, {p // 100}, {p % 100}, 'sintetico_{p}.csv', 1, '{hashlib.sha256(str(p).encode()).hexdigest()}', "
            f"NULL, NULL, 'prueba', now()); INSERT INTO control.carga_periodo (periodo, id_ejecucion, sha256_fuente, clave_idempotencia, "
            f"filas_esperadas, filas_cargadas, hallazgos_esperados, hallazgos_cargados, reglas_esperadas, reglas_cargadas) VALUES "
            f"({p}, 'prueba', '{'0' * 64}', '{'1' * 64}', {n}, {n}, 0, 0, 0, 0);" for p, n in cls.n.items()))
        T.calcular_zonas(PG, 'prueba')
        T.identidad_global(PG, 'prueba')
        r = T.curar(PG, CFG, list(cls.n), 1, True, 'prueba')
        assert all(isinstance(v, float) for v in r['procesados'].values()), r
        T.dimensiones(PG, 'prueba')
        r = T.hechos(PG, CFG, list(cls.n), 1, True, 'prueba')
        assert all(isinstance(v, float) for v in r['procesados'].values()), r
        T.agregados(PG, True, 'prueba')

    def v(self, p, o, cols):
        return consultar(PG, f"SELECT {cols} FROM curado.vuelo WHERE periodo = {p} AND registro_ordinal = {o}")[0]

    # --- RD01/RD11: conservación y trazabilidad
    def test_conservacion_e_identidad_tecnica(self):
        for p, n in self.n.items():
            self.assertEqual(int(consultar(PG, f'SELECT count(*) FROM curado.vuelo WHERE periodo = {p}')[0][0]), n)
            self.assertEqual(int(consultar(PG, f'SELECT count(*) FROM dw.fact_vuelos WHERE periodo = {p}')[0][0]), n)
        self.assertEqual(self.v(201703, 7, 'vuelo_id')[0], str(201703 * 10**7 + 7))

    # --- Estados y poblaciones (RD07, RD08, doc 08)
    def test_poblaciones_por_caso(self):
        esperado = {1: ('regular', 't', 't', '{}'), 2: ('cancelado', 't', 'f', '{cancelado}'),
                    3: ('desviado', 't', 'f', '{desviado}'), 4: ('contradictorio', 'f', 'f', '{estado_compuesto}'),
                    10: ('regular', 't', 'f', '{sin_dato_llegada}'), 11: ('regular', 't', 'f', '{llegada_incoherente}'),
                    21: ('regular', 'f', 'f', '{fuera_de_periodo}')}
        for o, (est, b, r, mot) in esperado.items():
            self.assertEqual(self.v(201703, o, 'estado_vuelo, elegible_b, elegible_r, motivos_exclusion'), (est, b, r, mot), o)

    def test_identidad_rd04_rd09(self):
        self.assertEqual(self.v(201703, 5, 'clave_incompleta, elegible_b, motivos_exclusion'), ('t', 'f', '{clave_incompleta}'))
        for o in (6, 7):                                   # colisión: ambas fuera de B, ninguna eliminada
            self.assertEqual(self.v(201703, o, 'clave_duplicada, elegible_b, motivos_exclusion'), ('t', 'f', '{identidad_no_conciliada}'))
        self.assertEqual(self.v(201703, 8, 'copia_exacta, representante_copia, elegible_b'), ('t', 't', 't'))
        self.assertEqual(self.v(201703, 9, 'copia_exacta, representante_copia, elegible_b, motivos_exclusion'),
                         ('t', 'f', 'f', '{copia_exacta_no_representante}'))
        self.assertEqual(self.v(201703, 8, 'clave_duplicada')[0], 'f')     # copia exacta != clave repetida distinta

    def test_rd06_duraciones_y_rd05_extremos(self):
        self.assertEqual(self.v(201703, 12, 'crs_elapsed_time, crs_elapsed_time_an, medidas_inhabilitadas, elegible_r'),
                         ('-30', '', '{crs_elapsed_time:negativa}', 't'))   # llegada coherente sigue en R
        self.assertEqual(self.v(201703, 13, 'air_time_an, medidas_inhabilitadas, velocidad_implicita'), ('', '{air_time:cero}', ''))
        self.assertEqual(self.v(201703, 14, 'demora_extrema, elegible_r, severidad_retraso, categoria_retraso'),
                         ('t', 't', 'severo_180_mas', 'retrasado'))
        self.assertEqual(self.v(201703, 22, 'categoria_retraso, severidad_retraso, retraso_total, indicador_puntualidad'),
                         ('anticipado', '', '0', '1'))                       # RD03: anticipación válida

    def test_causas_condiciones_exactas(self):
        self.assertEqual(self.v(201703, 1, 'causas_evaluables, retraso_total_causas, causa_principal'), ('t', '20', 'nas'))
        self.assertEqual(self.v(201703, 17, 'causas_evaluables, retraso_total_causas, diferencia_causas_llegada'), ('f', '', ''))
        self.assertEqual(self.v(201703, 18, 'causas_evaluables, retraso_total_causas, diferencia_causas_llegada'), ('f', '', '-1'))

    def test_codigo_9_rd10(self):
        self.assertEqual(self.v(201703, 19, 'indicador_retorno_aereo_cancelado, conteo_aterrizajes_desvio, elegible_b, elegible_r'),
                         ('t', '', 't', 'f'))
        self.assertEqual(self.v(201703, 3, 'conteo_aterrizajes_desvio')[0], '1')

    def test_horas_utc_2400_dst(self):
        self.assertEqual(self.v(201703, 1, 'salida_programada_utc, llegada_programada_utc, estado_hora_llegada, salida_real_utc'),
                         ('2017-03-01 13:00:00+00', '2017-03-01 19:15:00+00', 'resuelta_por_duracion', '2017-03-01 13:10:00+00'))
        self.assertEqual(self.v(201703, 15, 'salida_programada_local, salida_programada_utc, llegada_programada_local'),
                         ('2017-03-16 00:00:00', '2017-03-16 05:00:00+00', '2017-03-16 03:30:00'))   # 2400 -> día siguiente
        self.assertEqual(self.v(201703, 16, 'estado_hora_salida, salida_programada_utc'), ('hora_inexistente_dst', ''))
        self.assertEqual(self.v(201711, 1, 'estado_hora_salida, salida_programada_utc'), ('ambigua_dst_resuelta', '2017-11-05 05:30:00+00'))
        self.assertEqual(self.v(201703, 20, 'estado_hora_llegada, llegada_programada_utc'), ('resuelta_por_duracion', '2017-03-20 18:20:00+00'))
        self.assertEqual(self.v(201703, 12, 'estado_hora_llegada')[0], 'sin_duracion_valida')     # no se inventa la llegada

    def test_calendario_juneteenth(self):
        self.assertEqual(self.v(202106, 1, 'es_dia_festivo, es_festivo_nominal'), ('t', 'f'))
        self.assertEqual(self.v(202106, 2, 'es_dia_festivo, es_festivo_nominal'), ('f', 't'))

    def test_s_propuesta_no_altera_b_r(self):
        self.assertEqual(self.v(201703, 1, 'elegible_s')[0], 't')
        self.assertEqual(self.v(201703, 3, 'elegible_s, elegible_r')[0:2], ('t', 'f'))           # desviado salió: en S, fuera de R
        self.assertEqual(int(consultar(PG, 'SELECT count(*) FROM curado.vuelo WHERE elegible_s AND NOT elegible_b')[0][0]), 0)

    # --- Modelo dimensional
    def test_hechos_dimensiones_y_cardinalidad(self):
        f = consultar(PG, f"""SELECT a.codigo_aerolinea, o.codigo_aeropuerto, d.codigo_aeropuerto, e.estado_vuelo, f.grupo_retraso_llegada_key,
                                     f.fecha_key, b.franja FROM dw.fact_vuelos f JOIN dw.dim_aerolinea a USING (aerolinea_key)
                              JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = f.aeropuerto_origen_key
                              JOIN dw.dim_aeropuerto d ON d.aeropuerto_key = f.aeropuerto_destino_key
                              JOIN dw.dim_estado_vuelo e USING (estado_vuelo_key)
                              JOIN dw.dim_bloque_horario b ON b.bloque_horario_key = f.bloque_salida_key
                              WHERE f.vuelo_id = {201703 * 10**7 + 1}""")[0]
        self.assertEqual(f, ('AA', 'JFK', 'LAX', 'regular', '1', '20170301', 'mañana'))
        self.assertEqual(consultar(PG, f'SELECT grupo_retraso_llegada_key FROM dw.fact_vuelos WHERE vuelo_id = {201703 * 10**7 + 2}')[0][0], '-99')
        self.assertEqual(consultar(PG, f'SELECT estado_vuelo_key FROM dw.fact_vuelos WHERE vuelo_id = {201703 * 10**7 + 2}')[0][0], '3')  # cancelado B
        # Regresión: el código BTS -1 (-15 a -1 min) es 'anticipado', no el miembro desconocido (-98).
        self.assertEqual(consultar(PG, f'''SELECT f.grupo_retraso_llegada_key, g.categoria_retraso FROM dw.fact_vuelos f
            JOIN dw.dim_grupo_retraso g ON g.grupo_retraso_key = f.grupo_retraso_llegada_key WHERE f.vuelo_id = {201703 * 10**7 + 22}''')[0],
            ('-1', 'anticipado'))
        des = consultar(PG, 'SELECT vuelo_id, secuencia, aeropuerto_key FROM dw.fact_desvio_aterrizaje')
        self.assertEqual([(d[0], d[1]) for d in des], [(str(201703 * 10**7 + 3), '1')])
        self.assertEqual(int(des[0][2]), self.seq['ORD'])

    def test_agregados_y_kpis(self):
        g = consultar(PG, 'SELECT k01_volumen_b, k02_llegadas_r, k03_puntualidad_llegada_pct FROM publica.v_kpi_global')[0]
        d = consultar(PG, 'SELECT k01, k02, k03 FROM publica.v_kpi_global_detalle')[0]
        self.assertEqual(g, d)
        b, r = (int(x) for x in consultar(PG, 'SELECT count(*) FILTER (WHERE elegible_b), count(*) FILTER (WHERE elegible_r) FROM curado.vuelo')[0])
        self.assertEqual((int(g[0]), int(g[1])), (b, r))
        self.assertEqual(consultar(PG, 'SELECT sum(minutos) FROM dw.agg_causas_mensual')[0][0],
                         consultar(PG, 'SELECT sum(retraso_total_causas) FROM curado.vuelo')[0][0])

    def test_controles_globales_de_error_cumplen(self):
        r = T.sql_global(PG, '60_calidad_global.sql', 'calidad_global', 'prueba-cg', una_transaccion=False)
        estados = dict(x.split(' ', 1) for x in r['salida'] if x.startswith('CG'))
        self.assertNotIn('INCUMPLE', estados.values(), estados)

    def test_dimensiones_idempotentes_claves_estables(self):
        q_r = 'SELECT ruta_key, origen_airport_id, destino_airport_id FROM dw.dim_ruta ORDER BY 1'
        q_a = 'SELECT aerolinea_key, dot_id_aerolinea, codigo_aerolinea, fecha_inicio_vigencia FROM dw.dim_aerolinea ORDER BY 1'
        r0, a0 = consultar(PG, q_r), consultar(PG, q_a)
        T.sql_global(PG, '30_dimensiones.sql', 'dimensiones', 'prueba-dim-2')          # repetir no cambia claves
        self.assertEqual((consultar(PG, q_r), consultar(PG, q_a)), (r0, a0))

    # --- Idempotencia, reanudación y protección
    def test_idempotencia_y_reanudacion(self):
        antes = int(consultar(PG, "SELECT count(*) FROM control.transformacion_periodo WHERE capa = 'curado' AND periodo = 201711")[0][0])
        T.curar(PG, CFG, [201711], 1, True, 'prueba-rep'); T.hechos(PG, CFG, [201711], 1, True, 'prueba-rep')
        self.assertEqual(int(consultar(PG, 'SELECT count(*) FROM curado.vuelo WHERE periodo = 201711')[0][0]), 1)
        self.assertEqual(int(consultar(PG, 'SELECT count(*) FROM dw.fact_vuelos WHERE periodo = 201711')[0][0]), 1)
        self.assertEqual(int(consultar(PG, "SELECT count(*) FROM control.transformacion_periodo WHERE capa = 'curado' AND periodo = 201711")[0][0]), antes + 1)
        self.assertEqual(T.curar(PG, CFG, [201711], 1, False, 'x')['omitidos_vigentes'], 1)       # reanudación: no repite
        # Interrupción: una medida no entera aborta la transacción y la partición vigente queda intacta.
        psql(PG, 'UPDATE staging.vuelos SET dep_delay = 10.5 WHERE periodo = 201711')
        r = T.curar(PG, CFG, [201711], 1, True, 'prueba-fallo')
        self.assertTrue(str(r['procesados'][201711]).startswith('ERROR'))
        self.assertEqual(int(consultar(PG, 'SELECT count(*) FROM curado.vuelo WHERE periodo = 201711')[0][0]), 1)
        psql(PG, 'UPDATE staging.vuelos SET dep_delay = NULL WHERE periodo = 201711')
        self.assertIsInstance(T.curar(PG, CFG, [201711], 1, True, 'prueba-ok')['procesados'][201711], float)

    def test_proteccion_nativo_y_marcador(self):
        with self.assertRaises(DestinoNoPermitido):
            consultar(dict(PG, puerto=5432), 'SELECT 1')
        with self.assertRaises(RuntimeError):                    # base sin marcador: aborta antes de escribir
            psql(dict(PG, base='postgres'), 'CREATE TABLE no_debe_existir (x int);')
        self.assertEqual(consultar(dict(PG, base='postgres'), "SELECT to_regclass('public.no_debe_existir') IS NULL")[0][0], 't')

    # --- Control de dependencias entre capas (pruebas de regresión) ---------------------
    def _recargar(self, p, clave):
        """Simula una recarga de staging (nueva clave de idempotencia), como haría cargar-todo tras cambiar el RAW."""
        psql(PG, f"INSERT INTO control.carga_periodo (periodo, id_ejecucion, sha256_fuente, clave_idempotencia, filas_esperadas, "
                 f"filas_cargadas, hallazgos_esperados, hallazgos_cargados, reglas_esperadas, reglas_cargadas) "
                 f"SELECT periodo, 'recarga', sha256_fuente, '{clave}', filas_esperadas, filas_cargadas, 0, 0, 0, 0 "
                 f"FROM control.carga_periodo WHERE periodo = {p} ORDER BY id DESC LIMIT 1;")

    def test_zz1_cambio_de_valor_invalida_en_cascada_sin_cambiar_filas(self):
        from bts_etl import dependencias as D
        T.curar(PG, CFG, list(self.n), 1, False, 'z'); T.hechos(PG, CFG, list(self.n), 1, False, 'z'); T.agregados(PG, False, 'z')
        e0 = D.estado(PG, T.VERSION_REGLAS_NEGOCIO)
        self.assertEqual((e0['curado']['vigentes'], e0['hechos']['vigentes'], e0['agregados_vigentes']), (3, 3, True))
        n0 = consultar(PG, 'SELECT count(*) FROM curado.vuelo WHERE periodo = 201703')[0][0]
        psql(PG, 'UPDATE staging.vuelos SET arr_delay = 21, arr_delay_minutes = 21 WHERE periodo = 201703 AND registro_ordinal = 1')
        self._recargar(201703, '2' * 64)
        e1 = D.estado(PG, T.VERSION_REGLAS_NEGOCIO)
        self.assertEqual(e1['curado']['no_vigentes'], [201703])            # solo el periodo afectado
        self.assertEqual(e1['hechos']['no_vigentes'], [201703])            # hechos dependen del curado vigente
        self.assertFalse(e1['agregados_vigentes'])                         # agregados dependen de todos los hechos
        r = T.curar(PG, CFG, list(self.n), 1, False, 'z2')
        self.assertEqual((r['omitidos_vigentes'], list(r['procesados'])), (2, [201703]))
        self.assertEqual(consultar(PG, 'SELECT count(*) FROM curado.vuelo WHERE periodo = 201703')[0][0], n0)   # mismas filas
        self.assertEqual(self.v(201703, 1, 'retraso_total')[0], '21')                                         # valor nuevo
        with self.assertRaises(T.EjecucionIncompleta):                     # no se agregan hechos desactualizados
            T.agregados(PG, False, 'z2')
        r = T.hechos(PG, CFG, list(self.n), 1, False, 'z2')
        self.assertEqual(list(r['procesados']), [201703])
        self.assertNotEqual(T.agregados(PG, False, 'z2').get('estado'), 'omitido_vigente')
        self.assertTrue(D.estado(PG, T.VERSION_REGLAS_NEGOCIO)['agregados_vigentes'])

    def test_zz2_identidad_y_dimensiones_invalidan(self):
        from bts_etl import dependencias as D
        psql(PG, "INSERT INTO curado.identidad_fila VALUES (202106, 2, true, false, true)")    # identidad cambia en 202106
        try:
            self.assertEqual(D.estado(PG, T.VERSION_REGLAS_NEGOCIO)['curado']['no_vigentes'], [202106])
            T.curar(PG, CFG, [202106], 1, False, 'z3')
            self.assertEqual(self.v(202106, 2, 'clave_duplicada, elegible_b'), ('t', 'f'))
        finally:
            psql(PG, "DELETE FROM curado.identidad_fila WHERE periodo = 202106 AND registro_ordinal = 2")
            T.curar(PG, CFG, [202106], 1, False, 'z3b')
        T.hechos(PG, CFG, list(self.n), 1, False, 'z3'); T.agregados(PG, False, 'z3')
        psql(PG, "UPDATE dw.dim_ruta SET codigo_ruta = codigo_ruta || '*' WHERE ruta_key = (SELECT min(ruta_key) FROM dw.dim_ruta WHERE ruta_key > 0)")
        e = D.estado(PG, T.VERSION_REGLAS_NEGOCIO)
        self.assertEqual(e['hechos']['vigentes'], 0)                       # dimensiones cambiadas: todos los hechos dependen
        self.assertEqual(e['curado']['vigentes'], 3)                       # el curado no depende de dw
        T.dimensiones(PG, 'z3')                                            # restaura atributos desde las fuentes
        T.hechos(PG, CFG, list(self.n), 1, False, 'z3'); T.agregados(PG, False, 'z3')

    def test_zz3_insumos_faltantes_no_se_declaran_completos(self):
        from bts_etl.orquestador import cargar_todo
        r = T.curar(PG, CFG, [201703, 201801], 1, False, 'z4')
        self.assertEqual(r['sin_insumo'], [201801])
        self.assertTrue(str(r['procesados'][201801]).startswith('ERROR'))
        r = cargar_todo(PG, RUTAS, CFG, [209912], 1, False)                  # periodo sin staging publicado
        self.assertTrue(str(r['resultados'][209912]).startswith('ERROR'))

    def test_zz4_exportacion_se_invalida_con_el_curado(self):
        try:
            import pyarrow  # noqa: F401
            from bts_etl.exportar import exportar_vuelos
        except ImportError:
            self.skipTest('pyarrow no disponible: ejecutar con .venv\\Scripts\\python')
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            r1 = exportar_vuelos(PG, d, 'predictivo', [201703, 201711], False)
            self.assertTrue(all(isinstance(v, float) for v in r1.values()), r1)
            self.assertEqual(exportar_vuelos(PG, d, 'predictivo', [201703, 201711], False), {201703: 'vigente', 201711: 'vigente'})
            from bts_etl.exportar import verificar_y_sellar          # contenido Parquet = PostgreSQL (9 métricas)
            v = verificar_y_sellar(PG, d, 'predictivo', solo_verificar=True)
            self.assertEqual(v['verificados_iguales'], 2)
            self.assertEqual(v['no_coinciden'], {202106: 'archivo ausente o alterado'})
            psql(PG, 'UPDATE staging.vuelos SET arr_delay = 22, arr_delay_minutes = 22 WHERE periodo = 201703 AND registro_ordinal = 1')
            self._recargar(201703, '3' * 64)
            self.assertEqual(exportar_vuelos(PG, d, 'predictivo', [201703], False)[201703], 'ERROR: curado inexistente o no vigente')
            T.curar(PG, CFG, [201703], 1, False, 'z5')
            r3 = exportar_vuelos(PG, d, 'predictivo', [201703, 201711], False)
            self.assertIsInstance(r3[201703], float)                       # mismas filas, valores nuevos -> se regenera
            self.assertEqual(r3[201711], 'vigente')
            import json
            man = json.loads((Path(d) / 'predictivo' / '_manifiesto.json').read_text(encoding='utf-8'))
            self.assertEqual(set(man['archivos']['201703']) >= {'huella_dependencias', 'id_ejecucion_curado', 'version_reglas',
                                                                 'version_datos', 'huella_vista', 'periodo'}, True)


if __name__ == '__main__':
    unittest.main()
