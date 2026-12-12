"""Pruebas de ACEPTACIÓN sobre los datos reales cargados en `bts_vuelos` (132 meses).

Verifican, con consultas de solo lectura, los criterios de aceptación del contrato DA v1.1 y del diseño BI.
Las cifras de referencia del diagnóstico del Data Administrator se usan como CONTRASTE: si el procesamiento
independiente de DE produjera otro valor, la prueba falla y obliga a documentar la causa (nunca se ajustan datos).
Uso: python -I -B -m unittest discover -s tests/aceptacion -v      (requiere la carga completa)
"""
from pathlib import Path
import json
import sys
import unittest

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / 'src'))
from bts_etl.config import cargar_todo
from bts_etl.bd import consultar

CFG, _, RUTAS = cargar_todo()
PG = CFG['postgres']


def q(sql):
    return consultar(PG, sql)


def q1(sql):
    return q(sql)[0][0]


def completo():
    try:
        return int(q1("SELECT count(*) FROM control.v_transformacion_vigente WHERE capa = 'fact'")) == 132
    except Exception:
        return False


@unittest.skipUnless(completo(), 'requiere los 132 meses transformados en bts_vuelos')
class TestAceptacion(unittest.TestCase):
    def test_cobertura_y_conservacion(self):
        man = json.loads((RUTAS['manifiestos'] / 'manifiesto_raw_132.json').read_text(encoding='utf-8'))
        esperados = sum(a['registros_estimados'] for a in man['archivos'])
        self.assertEqual(esperados, 66794677)
        self.assertEqual(int(q1('SELECT count(DISTINCT periodo) FROM control.v_carga_vigente')), 132)
        for tabla in ('staging.vuelos', 'curado.vuelo', 'dw.fact_vuelos'):
            self.assertEqual(int(q1(f'SELECT count(*) FROM {tabla}')), esperados, tabla)
        self.assertEqual(int(q1('SELECT sum(filas_cargadas) FROM control.v_carga_vigente')), esperados)

    def test_identidad_contrastada_con_diagnostico(self):
        self.assertEqual(int(q1('SELECT count(*) FROM curado.copia_exacta')), 0)
        self.assertEqual(int(q1('SELECT count(*) FROM curado.clave_repetida WHERE n_huellas > 1')), 4)
        self.assertEqual(int(q1('SELECT count(*) FROM curado.vuelo WHERE clave_duplicada')), 8)
        self.assertEqual(int(q1('SELECT count(*) FROM curado.vuelo WHERE clave_incompleta')), 1)
        self.assertEqual(int(q1("SELECT count(*) FROM curado.vuelo WHERE estado_vuelo = 'contradictorio'")), 13)
        grupos = {tuple(r) for r in q("SELECT flight_date::text, reporting_airline, flight_number_reporting_airline FROM curado.clave_repetida WHERE n_huellas > 1")}
        self.assertEqual(grupos, {('2017-05-21', 'F9', '170'), ('2017-07-05', 'AS', '608'), ('2017-11-16', 'OO', '4529'),
                                  ('2018-06-21', 'YX', '3624')})

    def test_medidas_negativas_rd06(self):
        neg = dict(q("SELECT m, count(*) FROM curado.vuelo, unnest(medidas_inhabilitadas) m WHERE m LIKE '%negativa' GROUP BY m"))
        self.assertEqual(neg, {'crs_elapsed_time:negativa': '8', 'div_actual_elapsed_time:negativa': '9'})

    def test_poblaciones_coherentes(self):
        r = q("""SELECT count(*) FILTER (WHERE elegible_r AND NOT elegible_b), count(*) FILTER (WHERE elegible_s AND NOT elegible_b),
                        count(*) FILTER (WHERE elegible_b AND (clave_duplicada OR clave_incompleta OR estado_vuelo IN ('contradictorio','no_determinado'))),
                        count(*) FILTER (WHERE elegible_r AND (cancelled <> 0 OR diverted <> 0 OR arr_delay IS NULL
                                      OR arr_delay_minutes <> greatest(arr_delay, 0) OR arr_del15 <> (arr_delay >= 15)::int))
                 FROM curado.vuelo""")[0]
        self.assertEqual(tuple(int(x) for x in r), (0, 0, 0, 0))

    def test_causas_y_kpis(self):
        self.assertEqual(int(q1("""SELECT count(*) FROM curado.vuelo WHERE causas_evaluables AND
               (abs(retraso_total_causas - arr_delay_minutes) > 0.5 OR NOT elegible_r OR arr_delay < 15)""")), 0)
        d = q('SELECT k01, k02, k03, k10, k11 FROM publica.v_kpi_global_detalle')[0]
        g = q('SELECT k01_volumen_b, k02_llegadas_r, k03_puntualidad_llegada_pct, k10_severidad_media_retrasados_min FROM publica.v_kpi_global')[0]
        self.assertEqual(d[:4], g)
        self.assertEqual(float(d[4]), float(q1("SELECT mediana_retraso_retrasados FROM dw.agg_mediana WHERE nivel = 'total'")))

    def test_controles_globales_ultima_ejecucion(self):
        ult = q1("SELECT id_ejecucion FROM calidad.control_global ORDER BY registrado_utc DESC LIMIT 1")
        inc = q(f"SELECT control FROM calidad.control_global WHERE id_ejecucion = '{ult}' AND estado = 'incumple' AND clase = 'error'")
        self.assertEqual(inc, [])
        self.assertEqual(int(q1(f"SELECT count(*) FROM calidad.control_global WHERE id_ejecucion = '{ult}'")), 20)

    def test_dimensiones_sin_multiplicar(self):
        self.assertEqual(int(q1("""SELECT count(*) FROM dw.fact_vuelos f JOIN dw.dim_fecha USING (fecha_key)
              JOIN dw.dim_aerolinea USING (aerolinea_key) JOIN dw.dim_aeropuerto o ON o.aeropuerto_key = f.aeropuerto_origen_key
              JOIN dw.dim_aeropuerto d ON d.aeropuerto_key = f.aeropuerto_destino_key JOIN dw.dim_ruta USING (ruta_key)
              JOIN dw.dim_estado_vuelo USING (estado_vuelo_key) JOIN dw.dim_grupo_distancia USING (grupo_distancia_key)
              JOIN dw.dim_lote_carga USING (lote_key)""")), 66794677)

    def test_salidas_parquet(self):
        for consumidor in ('descriptivo', 'predictivo'):
            p = BASE / CFG['salidas']['parquet'] / consumidor / '_manifiesto.json'
            if not p.exists():
                self.skipTest(f'exportación {consumidor} no ejecutada')
            man = json.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(len(man['archivos']), 132, consumidor)
            self.assertEqual(sum(a['filas'] for a in man['archivos'].values()), 66794677, consumidor)


if __name__ == '__main__':
    unittest.main()
