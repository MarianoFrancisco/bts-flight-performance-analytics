"""Pruebas unitarias sin base de datos: calendario, zonas, catálogos, publicación, clima,
protección de destino y plantillas SQL."""
from datetime import date, datetime, timezone
from pathlib import Path
import csv
import io
import re
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'src'))

from bts_etl import referencias as R
from bts_etl import clima as C
from bts_etl import publicacion as P
from bts_etl import transformar as T
from bts_etl.bd import validar_destino, entorno, sql_marcador, argumentos, DestinoNoPermitido
from bts_etl.config import cargar_todo

REGLAS_FESTIVOS = cargar_todo()[2]['reglas_festivos']


class TestCalendario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = R.eventos_festivos(REGLAS_FESTIVOS)
        cls.cal = {f['fecha']: f for f in R.calendario(cls.ev)}

    def test_festivos_moviles(self):
        casos = {('Martin_Luther_King_Jr_Day', 2011): date(2011, 1, 17), ('Washingtons_Birthday', 2016): date(2016, 2, 15),
                 ('Memorial_Day', 2011): date(2011, 5, 30), ('Labor_Day', 2020): date(2020, 9, 7),
                 ('Columbus_Day', 2019): date(2019, 10, 14), ('Thanksgiving_Day', 2021): date(2021, 11, 25)}
        idx = {(e['evento'], e['anio_nominal']): e for e in self.ev}
        for k, esperado in casos.items():
            self.assertEqual(idx[k]['fecha_nominal'], esperado, k)
            self.assertEqual(idx[k]['fecha_observada'], esperado, k)

    def test_observancia_fin_de_semana_y_cambio_de_anio(self):
        idx = {(e['evento'], e['anio_nominal']): e for e in self.ev}
        self.assertEqual(idx[('Juneteenth', 2021)]['fecha_observada'], date(2021, 6, 18))      # sábado -> viernes
        self.assertEqual(idx[('Independence_Day', 2021)]['fecha_observada'], date(2021, 7, 5))  # domingo -> lunes
        self.assertEqual(idx[('New_Years_Day', 2022)]['fecha_observada'], date(2021, 12, 31))   # año adyacente
        self.assertEqual(idx[('New_Years_Day', 2011)]['fecha_observada'], date(2010, 12, 31))
        self.assertNotIn(('Juneteenth', 2020), idx)                                             # solo desde 2021

    def test_indicadores_por_fecha(self):
        self.assertFalse(self.cal[date(2011, 1, 1)]['es_festivo_observado'])
        self.assertTrue(self.cal[date(2011, 1, 1)]['es_festivo_nominal'])
        self.assertTrue(self.cal[date(2021, 12, 31)]['es_festivo_observado'])
        self.assertIsNone(self.cal[date(2010, 12, 31)]['es_festivo_observado'])                # fuera de cobertura
        self.assertEqual(self.cal[date(2021, 6, 18)]['nombre_festivo'], 'Juneteenth')

    def test_conteos_por_anio(self):
        for anio in range(2012, 2021):
            n = sum(1 for d, f in self.cal.items() if d.year == anio and f['es_festivo_observado'])
            self.assertEqual(n, 10, anio)
        self.assertEqual(sum(1 for d, f in self.cal.items() if d.year == 2021 and f['es_festivo_observado']), 12)

    def test_iso_y_unicidad(self):
        f = self.cal[date(2021, 1, 1)]
        self.assertEqual((f['anio_iso'], f['semana_iso'], f['dia_semana_iso']), (2020, 53, 5))
        self.assertEqual(len(self.cal), len(set(self.cal)))                                    # una fila por fecha
        self.assertEqual(self.cal[date(2016, 2, 29)]['trimestre'], 1)


class TestZonas(unittest.TestCase):
    def test_reglas(self):
        self.assertEqual(R.asignar_zona('PHX', 'AZ', '-0700')[0], 'America/Phoenix')
        self.assertEqual(R.asignar_zona('DEN', 'CO', '-0700')[0], 'America/Denver')
        self.assertEqual(R.asignar_zona('IND', 'IN', '-0500')[0], 'America/Indiana/Indianapolis')
        self.assertEqual(R.asignar_zona('HNL', 'HI', '-1000')[0], 'Pacific/Honolulu')
        self.assertEqual(R.asignar_zona('ADK', 'AK', '-1000')[0], 'America/Adak')
        self.assertEqual(R.asignar_zona('GUM', 'TT', '+1000')[0], 'Pacific/Guam')
        self.assertEqual(R.asignar_zona('SJU', 'PR', '-0400')[0], 'America/Puerto_Rico')
        self.assertEqual(R.asignar_zona('XXX', 'ZZ', '+0530'), (None, 'sin_regla'))


class TestCatalogos(unittest.TestCase):
    def test_tramo(self):
        self.assertEqual(R.parsear_tramo('Endeavor Air Inc. (2013 - )'), ('Endeavor Air Inc.', 2013, None))
        self.assertEqual(R.parsear_tramo('Pinnacle Airlines Inc. (2002 - 2013)'), ('Pinnacle Airlines Inc.', 2002, 2013))
        self.assertIsNone(R.parsear_tramo('Sin años'))

    def test_fecha_y_codificacion(self):
        self.assertEqual(R.fecha_bts('7/1/2007 12:00:00 AM'), '2007-07-01')
        self.assertEqual(R.fecha_bts(''), '')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'x.csv'
            p.write_bytes('Code,Description\n"A","Aeropuerto Óscar"\n'.encode('cp1252'))
            texto, enc = R.leer_texto(p)
            self.assertEqual(enc, 'cp1252'); self.assertIn('Óscar', texto)

    def test_manifiesto_catalogos_verificado(self):
        cfg, _, rutas = cargar_todo()
        _, version, verif = R.verificar_catalogos(rutas['catalogos_bi'])
        self.assertEqual(len(verif), 20)
        self.assertTrue(all(v['verificado'] for v in verif))
        self.assertEqual(len(version), 64)


class TestPublicacion(unittest.TestCase):
    def test_ddl_publica_coincide_con_generador(self):
        cfg, _, rutas = cargar_todo()
        previo = (BASE / 'sql/ddl/09_publica.sql').read_text(encoding='utf-8')
        self.assertEqual(previo, P.generar_ddl_publica(rutas)[0],
                         'sql/ddl/09_publica.sql desactualizado: ejecutar `ejecutar.py publica-generar`')

    def test_vistas_contienen_especificaciones(self):
        cfg, _, rutas = cargar_todo()
        mapeo, pred = P._leer(rutas['mapeo_descriptivo']), P._leer(rutas['columnas_predictivo'])
        d, p = P.vista_descriptiva(mapeo), P.vista_predictiva(pred)
        for r in mapeo:
            self.assertRegex(d, rf'AS {r["nombre_consumo"]}\b')
        for r in pred:
            self.assertIn(f'AS "{r["columna"]}"', p)
        self.assertIn('"elegible_B"', p); self.assertIn('"elegible_R"', p)
        self.assertNotIn('origin_dep_hour_n', p)               # congestión/rotación: responsabilidad del predictivo

    def test_formulas_kpi_cociente_de_sumas(self):
        for k, f in P.FORMULAS_KPI.items():
            if '/' in f:
                self.assertIn('nullif(', f, k)                  # denominador cero -> NULL
                self.assertNotIn('avg(', f.lower(), k)          # nunca promedio de tasas
        self.assertNotIn('k11', ' '.join(P.FORMULAS_KPI))       # K11 solo en agg_mediana


class TestPlantillas(unittest.TestCase):
    def test_sin_marcadores_pendientes(self):
        for nombre in ('20_curado_periodo.sql', '40_hechos_periodo.sql'):
            s = T.plantilla(nombre, P=201101, ID='x', VR='RD-1.1', VC='3', HUELLA='h', CHEQUEO_ENTEROS=T.chequeo_enteros())
            self.assertIsNone(re.search(r'__[A-Z_]+__', s), nombre)

    def test_chequeo_enteros_cubre_medidas(self):
        c = T.chequeo_enteros()
        for col in ('dep_delay', 'arr_delay', 'crs_elapsed_time', 'distance', 'div3_total_g_time', 'carrier_delay'):
            self.assertIn(f's.{col} ', c)
        self.assertNotIn('div4', c); self.assertNotIn('div5', c)


class TestProteccion(unittest.TestCase):
    pg = {'host': '127.0.0.1', 'puerto': 5433, 'base': 'bts_vuelos', 'usuario': 'bts_etl', 'puertos_prohibidos': [5432],
          'marcadores_aceptados': ['bts-grupo3-docker']}

    def test_rechaza_nativo_y_remoto(self):
        with self.assertRaises(DestinoNoPermitido):
            validar_destino(dict(self.pg, puerto=5432))
        with self.assertRaises(DestinoNoPermitido):
            validar_destino(dict(self.pg, host='192.168.1.10'))
        with self.assertRaises(DestinoNoPermitido):
            validar_destino(dict(self.pg, marcadores_aceptados=[]))

    def test_entorno_sin_variables_implicitas(self):
        import os
        os.environ['PGPORT'] = '5432'
        try:
            env = entorno(self.pg)
            self.assertNotIn('PGPORT', env)
            self.assertIn('-p', argumentos(self.pg)); self.assertIn('5433', argumentos(self.pg))
        finally:
            del os.environ['PGPORT']
        self.assertIn("'bts-grupo3-docker'", sql_marcador(self.pg))


class TestClima(unittest.TestCase):
    CAB = '"STATION","DATE","SOURCE","REPORT_TYPE","WND","CIG","VIS","TMP","DEW","SLP","AA1"\n'

    def test_parseo_y_faltantes(self):
        datos = (self.CAB +
                 '"72219013874","2011-01-01T00:52:00","7","FM-15","110,1,N,0046,1","22000,1,9,N","016000,1,N,1","+0156,1","+0089,1","10201,1","01,0005,9,1"\n'
                 '"72219013874","2011-01-01T01:00:00","4","FM-12","110,1,N,0046,1","99999,9,9,N","016000,1,N,1","+0156,1","+0089,1","10201,1",\n'
                 '"72219013874","2011-01-01T01:52:00","7","FM-15","999,9,C,0000,1","99999,9,9,N","999999,9,N,9","+9999,9","+0089,3","99999,9",\n').encode()
        f = C.parsear_horario(datos, 'x.csv', date(2011, 1, 1), date(2011, 1, 2))
        self.assertEqual(len(f), 2)                                      # FM-12 (SYNOP) descartado
        self.assertEqual(f[0][3:13], [15.6, 8.9, 110, 4.6, 16000, 22000, 1020.1, 0.5, 1, 'x.csv'])
        self.assertEqual(f[1][3], None); self.assertEqual(f[1][4], None)  # 9999 y calidad 3 (errónea) -> NULL
        self.assertIsNone(f[1][5]); self.assertIsNone(f[1][7])

    def test_mapeo_por_icao_y_distancia(self):
        est = [{'estacion_id': '72219013874', 'icao': 'KATL', 'lat': 33.63, 'lon': -84.44, 'inicio': date(1973, 1, 1), 'fin': date(2026, 1, 1)},
               {'estacion_id': '99999999999', 'icao': 'KATL', 'lat': 35.0, 'lon': -84.44, 'inicio': date(1973, 1, 1), 'fin': date(2026, 1, 1)}]
        m = C.mapear(est, [{'airport_id': 10397, 'codigo': 'ATL', 'estado': 'GA', 'lat': 33.64, 'lon': -84.43},
                           {'airport_id': 1, 'codigo': 'ZZZ', 'estado': 'GA', 'lat': 0.0, 'lon': 0.0}])
        self.assertEqual(m[0]['estacion_id'], '72219013874'); self.assertTrue(m[0]['cubre'])
        self.assertEqual(m[1]['metodo'], 'sin_estacion')
        self.assertAlmostEqual(C.haversine_km(0, 0, 0, 1), 111.19, places=1)


class TestDependenciasYReproducibilidad(unittest.TestCase):
    """Huellas de dependencias, versiones lógicas, rutas configurables y vigencia de exportaciones."""
    def test_huella_cambia_con_cualquier_insumo(self):
        from bts_etl import dependencias as D
        base = D.h('curado', 'v1', 'f1', 'RD-1.1', 'stg', 'ide', 'ref')
        self.assertEqual(base, D.h('curado', 'v1', 'f1', 'RD-1.1', 'stg', 'ide', 'ref'))          # determinista
        for i in range(1, 7):
            partes = ['curado', 'v1', 'f1', 'RD-1.1', 'stg', 'ide', 'ref']; partes[i] += 'x'
            self.assertNotEqual(base, D.h(*partes), partes)

    def test_versiones_logicas_declaradas(self):
        from bts_etl import dependencias as D
        for f in ('20_curado_periodo.sql', '30_dimensiones.sql', '40_hechos_periodo.sql', '50_agregados.sql'):
            self.assertRegex(D.vl(f), r'^[a-z]+-\d+\.\d+\.\d+$')
        self.assertTrue(D.vl('07_curado.sql', 'ddl').startswith('curado-funciones-'))

    def test_rutas_configurables_por_entorno(self):
        import os
        os.environ['BTS_REPO_EQUIPO'] = str(BASE / 'otro_repo'); os.environ['BTS_RAW_CSV'] = str(BASE / 'otro_raw')
        try:
            _, _, rutas = cargar_todo()
            self.assertEqual(rutas['catalogos_bi'], (BASE / 'otro_repo' / '3.4-modeling' / 'diseno_bi' / 'catalogos' / 'raw').resolve())
            self.assertEqual(rutas['readme_bts'], (BASE / 'otro_raw' / 'readme.html').resolve())
        finally:
            del os.environ['BTS_REPO_EQUIPO'], os.environ['BTS_RAW_CSV']
        txt = (BASE / 'config' / 'pipeline.toml').read_text(encoding='utf-8')
        self.assertNotIn('coordinacion', txt)                       # sin rutas de este equipo en la configuración versionada
        self.assertNotRegex(txt, r'[A-Z]:[/\\]')                   # ni rutas absolutas

    def test_exportacion_no_vigente_si_cambia_la_huella(self):
        try:
            from bts_etl.exportar import vigente
        except ImportError:
            self.skipTest('pyarrow no disponible (ejecutar con .venv)')
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'x.parquet'; f.write_bytes(b'contenido')
            import hashlib
            previo = {'huella_dependencias': 'H1', 'sha256': hashlib.sha256(b'contenido').hexdigest(), 'filas': 10}
            self.assertTrue(vigente(previo, f, 'H1'))
            self.assertFalse(vigente(previo, f, 'H2'))          # mismo archivo y mismas filas, otra versión del curado
            self.assertFalse(vigente({k: v for k, v in previo.items() if k != 'huella_dependencias'}, f, 'H1'))  # sin huella registrada
            f.write_bytes(b'alterado')
            self.assertFalse(vigente(previo, f, 'H1'))           # archivo modificado

    def test_exportacion_conserva_textos_tipo_nulo(self):
        """Regresión (RD02): '#N/A', 'NA', 'NULL' son valores reales; solo el vacío sin comillas es NULL."""
        try:
            import pyarrow as pa
            from bts_etl.exportar import a_tabla
        except ImportError:
            self.skipTest('pyarrow no disponible (ejecutar con .venv)')
        csv_ = b'tail,n\n#N/A,1\nNA,2\nNULL,3\n"",4\n,5\n'
        t = a_tabla(csv_, [('tail', pa.string(), pa.string()), ('n', pa.int16(), pa.int16())], [])
        self.assertEqual(t.column('tail').to_pylist(), ['#N/A', 'NA', 'NULL', '', None])


if __name__ == '__main__':
    unittest.main()
