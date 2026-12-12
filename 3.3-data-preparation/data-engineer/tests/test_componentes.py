"""Pruebas de esquema, inventario, DDL generado, cargador (sin BD) y equivalencia con el DA."""
from pathlib import Path
import csv
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest

from sinteticos import vuelo, escribir_csv, BASE
from bts_etl import esquema
from bts_etl.esquema import normalizar, ValorNoRepresentable, COLUMNAS, COLUMNAS_SQL
from bts_etl.inventario import huella_archivo, periodo_de, construir_manifiesto, validar_cobertura, comparar_con_inventario_da
from bts_etl.ddl import ddl_staging, semillas_reglas
from bts_etl.cargador_pg import script_carga
from bts_etl import calidad

from bts_etl.config import cargar_todo as _ct
DA_SCRIPTS = _ct()[2]['scripts_da']   # {repo_equipo}/1-data-administrator/scripts (configurable)


class TestEsquema(unittest.TestCase):
    def test_normalizacion_sin_perdida(self):
        self.assertEqual(normalizar('Cancelled', '1.00'), '1')
        self.assertEqual(normalizar('DepartureDelayGroups', '-2'), '-2')
        self.assertEqual(normalizar('DepDelay', '-4.00'), '-4.00')
        self.assertEqual(normalizar('OriginStateFips', '06'), '06')
        self.assertEqual(normalizar('ArrTime', '2400'), '2400')
        self.assertEqual(normalizar('Distance', ''), '')
        for col, v in [('Cancelled', '0.5'), ('Year', 'abc'), ('ArrTime', '900'), ('FlightDate', '20110101'),
                       ('DepDelay', '1.234'), ('DepDelay', '12345678.00'), ('DepDelay', 'NaN'), ('Month', '99999')]:
            with self.assertRaises(ValorNoRepresentable, msg=(col, v)):
                normalizar(col, v)

    def test_nombres_sql_unicos_y_trazables(self):
        self.assertEqual(len(set(COLUMNAS_SQL)), 109)
        self.assertEqual(esquema.nombre_sql('CRSDepTime'), 'crs_dep_time')
        self.assertEqual(esquema.nombre_sql('OriginAirportID'), 'origin_airport_id')

    def test_ddl_versionado_coincide_con_generador(self):
        self.assertEqual((BASE / 'sql' / 'ddl' / '04_staging.sql').read_text(encoding='utf-8'), ddl_staging())
        self.assertEqual((BASE / 'sql' / 'ddl' / '05_semillas_calidad.sql').read_text(encoding='utf-8'), semillas_reglas())


class TestInventario(unittest.TestCase):
    def test_huella_y_lineas(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = escribir_csv(d, [vuelo(), vuelo(Flight_Number_Reporting_Airline='2')])
            h = huella_archivo(ruta)
            self.assertEqual(h['sha256'], hashlib.sha256(ruta.read_bytes()).hexdigest())
            self.assertEqual(h['lineas_fisicas'], 3)
            self.assertEqual(h['cabecera_campos'], 110)
            m = construir_manifiesto(d, procesos=1)
            self.assertEqual(m['archivos'][0]['periodo'], 201101)
            self.assertEqual(m['archivos'][0]['registros_estimados'], 2)
            cob = validar_cobertura(m)
            self.assertEqual(cob['periodos_presentes'], 1)
            self.assertEqual(len(cob['faltantes']), 131)

    def test_periodo_de_nombre(self):
        self.assertEqual(periodo_de('On_Time_Reporting_Carrier_On_Time_Performance_(1987_present)_2021_12.csv'), (2021, 12, 202112))
        self.assertIsNone(periodo_de('readme.html'))

    def test_comparacion_con_inventario_da(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = escribir_csv(d, [vuelo()])
            m = construir_manifiesto(d, procesos=1)
            inv = Path(d) / 'inv.csv'
            r = m['archivos'][0]
            with open(inv, 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f); w.writerow(['id_archivo', 'archivo', 'sha256', 'bytes', 'filas_csv', 'cabecera_sha256'])
                w.writerow(['F001', ruta.name, r['sha256'], r['bytes'], 1, r['cabecera_sha256']])
            c = comparar_con_inventario_da(m, inv)[0]
            self.assertTrue(c['sha256_coincide'] and c['registros_coinciden'] and c['cabecera_sha256_coincide'])


class TestCargador(unittest.TestCase):
    def test_script_idempotente_y_conciliado(self):
        meta = {'periodo': 201101, 'paquete': Path('C:/x/_carga'), 'hallazgos': 10, 'reglas': 5,
                'cal': {'version_reglas': 'QC'},
                'exito': {'conciliacion': {'staging': 494400}, 'id_ejecucion': 'RUN', 'sha256_fuente': 'a' * 64,
                          'clave_idempotencia': 'b' * 64}}
        s = script_carga(meta, {'marcadores_aceptados': ['bts-grupo3-docker']})
        self.assertIn('PARTITION OF staging.vuelos FOR VALUES IN (201101)', s)
        self.assertLess(s.index('TRUNCATE staging.vuelos_p201101'), s.index('\\copy staging.vuelos'))
        self.assertIn('FROM pstdin WITH (FORMAT csv, HEADER true)', s)
        # Regresión: hallazgos de reglas por registro llevan columna vacía, que COPY no debe convertir en NULL.
        self.assertIn('FORCE_NOT_NULL (columna)', s)
        self.assertIn('control.afirmar(filas_cargadas = filas_esperadas', s)
        self.assertNotIn('PASSWORD', s.upper())


@unittest.skipUnless((DA_SCRIPTS / 'diagnostico.py').exists(), 'scripts del DA no disponibles')
class TestEquivalenciaConDA(unittest.TestCase):
    """Las funciones base de Q05/Q06-Q07/contexto dan el mismo resultado que las del DA."""
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(DA_SCRIPTS))
        spec = importlib.util.spec_from_file_location('diagnostico_da', DA_SCRIPTS / 'diagnostico.py')
        cls.da = importlib.util.module_from_spec(spec); spec.loader.exec_module(cls.da)

    def test_horas(self):
        for v in ['0000', '2400', '2359', '2401', '1260', '900', '09a0', '', '0960', '1200']:
            self.assertEqual(calidad.hora_valida(v), self.da.valid_hour(v), v)

    def test_demoras_y_contexto(self):
        casos = [('-6', '0', '0'), ('15', '15', '1'), ('15', '15', '0'), ('', '', ''), ('NaN', '0', '0'),
                 ('14.99', '14.99', '0'), ('-0.00', '0.00', '0.00')]
        for c in casos:
            self.assertEqual(calidad.demora_coherente(*c), self.da.delay_consistent(*c), c)
        for a, b in [('0.00', '1.00'), ('1', '1'), ('', '0'), ('1.00', '0.00'), ('0', '0'), ('2', '0')]:
            self.assertEqual(calidad.contexto(a, b), self.da.context_of(a, b), (a, b))

    def test_huella_fila_compatible(self):
        from bts_etl.pipeline import huella_fila
        fila = vuelo()
        self.assertEqual(huella_fila(fila), hashlib.sha256(self.da.canonical(fila).encode()).hexdigest())


if __name__ == '__main__':
    unittest.main()
