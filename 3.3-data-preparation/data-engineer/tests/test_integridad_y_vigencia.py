"""Pruebas de regresión sin base de datos: integridad de la exportación BI en ambos formatos,
detección de un CSV original modificado sin cambiar su tamaño, vigencia de las capas de origen de las exportaciones,
códigos de salida de la prueba integral y de la conciliación del paquete de consumo."""
from pathlib import Path
import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'src'))

from bts_etl.control import raw_modificado, sha256_archivo, verificar_raw_periodo, IntegridadRawNoVerificable


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class TestIntegridadBI(unittest.TestCase):
    """problemas_bi: faltantes, sobrantes, duplicados y SHA-256 de Parquet y CSV.gz frente al manifiesto."""
    def setUp(self):
        try:
            from bts_etl import exportar as E
        except ImportError as e:                     # pyarrow solo existe en el entorno de exportación (.venv)
            self.skipTest(f'entorno de exportación no disponible: {e}')
        self.E = E
        self.tmp = tempfile.TemporaryDirectory(); self.dir = Path(self.tmp.name)
        self.man = {'archivos': []}
        for esq, tab in E.BI_TABLAS:
            for ext in ('parquet', 'csv.gz'):
                (self.dir / f'{tab}.{ext}').write_bytes(f'{esq}.{tab}.{ext}'.encode())
            self.man['archivos'].append({'objeto': f'{esq}.{tab}', 'parquet': f'{tab}.parquet', 'csv_gz': f'{tab}.csv.gz',
                                         'parquet_sha256': _sha(self.dir / f'{tab}.parquet'),
                                         'csv_gz_sha256': _sha(self.dir / f'{tab}.csv.gz')})

    def tearDown(self):
        self.tmp.cleanup()

    def test_integra(self):
        self.assertEqual(self.E.problemas_bi(self.dir, self.man), [])
        self.assertEqual(len(self.man['archivos']), 23)

    def test_csv_gz_alterado(self):
        a = self.man['archivos'][0]
        (self.dir / a['csv_gz']).write_bytes(b'otro contenido')
        self.assertTrue(any('csv_gz alterado' in p for p in self.E.problemas_bi(self.dir, self.man)))

    def test_parquet_ausente(self):
        a = self.man['archivos'][1]
        (self.dir / a['parquet']).unlink()
        self.assertTrue(any('parquet ausente' in p for p in self.E.problemas_bi(self.dir, self.man)))

    def test_faltante_y_duplicado(self):
        self.man['archivos'][2] = dict(self.man['archivos'][3])
        probs = self.E.problemas_bi(self.dir, self.man)
        self.assertTrue(any(p.startswith('faltante:') for p in probs))
        self.assertTrue(any(p.startswith('duplicado:') for p in probs))

    def test_manifiesto_vacio(self):
        self.assertEqual(len([p for p in self.E.problemas_bi(self.dir, {}) if p.startswith('faltante:')]), 23)


class TestIntegridadRAW(unittest.TestCase):
    def test_modificacion_mismo_tamano(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'sintetico_2011_1.csv'
            f.write_bytes(b'"Year","Month"\n2011,1\n')
            tam, sha = f.stat().st_size, sha256_archivo(f)
            self.assertIsNone(raw_modificado(f, tam, sha, exhaustivo=True))
            f.write_bytes(b'"Year","Month"\n2011,2\n')               # mismo número de bytes, contenido distinto
            self.assertEqual(f.stat().st_size, tam)
            self.assertIsNone(raw_modificado(f, tam, sha))             # la comprobación habitual no lo ve
            self.assertEqual(raw_modificado(f, tam, sha, exhaustivo=True), 'sha256_distinto')
            f.write_bytes(b'x')
            self.assertEqual(raw_modificado(f, tam, sha), 'tamano_distinto')
            self.assertEqual(raw_modificado(Path(d) / 'no_existe.csv', tam, sha), 'ausente')


class TestPruebaIntegral(unittest.TestCase):
    """Las comprobaciones finales de la prueba integral deben terminar con código de error si no se cumplen."""
    def setUp(self):
        self.txt = (BASE / 'herramientas' / 'prueba_integral_docker.sh').read_text(encoding='utf-8')

    def test_modo_estricto(self):
        self.assertRegex(self.txt, r'set -euo pipefail')

    def test_verificaciones_con_codigo_de_error(self):
        self.assertIn('exigir()', self.txt)
        for clave in ('conteos', 'calidad', 'idempotencia', 'vigencia', 'exportaciones'):
            self.assertRegex(self.txt, rf'exigir [\'"]?{clave}', clave)



class TestCadenaConAlcanceExplicito(unittest.TestCase):
    """Una prueba de un mes no debe poder disparar la cadena de 132 meses: el alcance es obligatorio."""
    def test_sin_todos_por_defecto(self):
        txt = (BASE / 'herramientas' / 'ejecutar_cadena.sh').read_text(encoding='utf-8')
        self.assertIn('Indicar --periodos AAAAMM [...] o --todos', txt)
        self.assertNotRegex(txt, r'paso \w+ [\w-]+ --todos')          # ningún paso fija --todos
        self.assertIn('"${ALCANCE[@]}"', txt)


class TestRawExhaustivoExplicito(unittest.TestCase):
    """--verificar-raw: la ausencia del CSV o de sus metadatos, o metadatos inválidos, nunca se omiten en silencio."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = Path(self.tmp.name)
        self.raw = d / 'raw'; self.raw.mkdir(); self.cal = d / 'calidad_201101.json'
        self.csv = self.raw / 'On_Time_sintetico_2011_1.csv'
        self.csv.write_bytes(b'"Year","Month"\n2011,1\n')
        self.cal.write_text(json.dumps({'bytes_fuente': self.csv.stat().st_size, 'sha256_fuente': sha256_archivo(self.csv)}), encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def test_hash_correcto(self):
        self.assertIsNone(verificar_raw_periodo(self.raw, 201101, self.cal, exhaustivo=True))

    def test_mismo_tamano_hash_incorrecto(self):
        self.csv.write_bytes(b'"Year","Month"\n2011,2\n')
        self.assertEqual(verificar_raw_periodo(self.raw, 201101, self.cal, exhaustivo=True), 'sha256_distinto')
        self.assertIsNone(verificar_raw_periodo(self.raw, 201101, self.cal, exhaustivo=False))   # habitual: solo tamaño

    def test_tamano_distinto(self):
        self.csv.write_bytes(b'x')
        self.assertEqual(verificar_raw_periodo(self.raw, 201101, self.cal, exhaustivo=False), 'tamano_distinto')

    def test_csv_faltante(self):
        self.csv.unlink()
        with self.assertRaises(IntegridadRawNoVerificable):
            verificar_raw_periodo(self.raw, 201101, self.cal, exhaustivo=True)
        self.assertIsNone(verificar_raw_periodo(self.raw, 201101, self.cal, exhaustivo=False))

    def test_metadatos_faltantes(self):
        self.cal.unlink()
        with self.assertRaises(IntegridadRawNoVerificable):
            verificar_raw_periodo(self.raw, 201101, self.cal, exhaustivo=True)
        self.assertIsNone(verificar_raw_periodo(self.raw, 201101, self.cal, exhaustivo=False))

    def test_metadatos_invalidos(self):
        for contenido in ('{no es json', json.dumps({'bytes_fuente': 10}), json.dumps({'bytes_fuente': 'diez', 'sha256_fuente': 'a' * 64}),
                          json.dumps({'bytes_fuente': 10, 'sha256_fuente': 'corto'})):
            self.cal.write_text(contenido, encoding='utf-8')
            for modo in (True, False):
                with self.assertRaises(IntegridadRawNoVerificable):
                    verificar_raw_periodo(self.raw, 201101, self.cal, exhaustivo=modo)


class TestVigenciaCapasExportaciones(unittest.TestCase):
    """Una exportación íntegra frente a su manifiesto no es vigente si su capa de origen dejó de estarlo."""
    def setUp(self):
        try:
            from bts_etl import exportar as E
        except ImportError as e:
            self.skipTest(f'entorno de exportación no disponible: {e}')
        from bts_etl import dependencias as D
        self.E, self.D = E, D
        self.orig = (D.estado, E.esperada_bi)
        self.tmp = tempfile.TemporaryDirectory(); self.sal = Path(self.tmp.name); bi = self.sal / 'bi'; bi.mkdir()
        man = {'archivos': [], 'huella_dependencias': 'H'}
        for esq, tab in E.BI_TABLAS:
            for ext in ('parquet', 'csv.gz'):
                (bi / f'{tab}.{ext}').write_bytes(tab.encode() + ext.encode())
            man['archivos'].append({'objeto': f'{esq}.{tab}', 'parquet': f'{tab}.parquet', 'csv_gz': f'{tab}.csv.gz',
                                    'parquet_sha256': _sha(bi / f'{tab}.parquet'), 'csv_gz_sha256': _sha(bi / f'{tab}.csv.gz')})
        (bi / '_manifiesto.json').write_text(json.dumps(man), encoding='utf-8')
        E.esperada_bi = lambda pg: ('H', 'A')

    def tearDown(self):
        self.D.estado, self.E.esperada_bi = self.orig
        self.tmp.cleanup()

    def _estado(self, cur=(), hec=(), agg=True):
        self.D.estado = lambda pg, vr: {'curado': {'vigentes': 132 - len(cur), 'no_vigentes': list(cur)},
                                         'hechos': {'vigentes': 132 - len(hec), 'no_vigentes': list(hec)}, 'agregados_vigentes': agg}

    def test_todo_vigente(self):
        self._estado()
        self.assertEqual(self.E.verificar_bi({}, self.sal)['problemas'], [])

    def test_agregados_no_vigentes(self):
        self._estado(agg=False)
        self.assertTrue(any('agregados no vigentes' in p for p in self.E.verificar_bi({}, self.sal)['problemas']))

    def test_hechos_o_curado_no_vigentes(self):
        self._estado(cur=[201101], hec=[201102])
        probs = self.E.verificar_bi({}, self.sal)['problemas']
        self.assertTrue(any('capa curado' in p for p in probs) and any('capa hechos' in p for p in probs))

    def test_huella_distinta(self):
        self._estado()
        self.E.esperada_bi = lambda pg: ('OTRA', 'A')
        self.assertIn('huella de dependencias no vigente', self.E.verificar_bi({}, self.sal)['problemas'])

    def test_capas_para_hechos_sin_agregados(self):
        self._estado(agg=False)
        self.assertEqual(self.E.capas_no_vigentes({}, incluir_agregados=False), [])


class TestConciliacionConsumo(unittest.TestCase):
    """conciliar_consumo.py: exige los 132 periodos en las cuatro fuentes, los controles establecidos y termina con
    código 1 ante cualquier diferencia (fuentes sintéticas; no requiere DuckDB ni PostgreSQL)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(BASE / 'herramientas' / 'paquete_grupo'))
        import conciliar_consumo as C
        cls.C = C

    def _fuentes(self):
        C = self.C
        n = len(C.PERIODOS)
        def reparto(total):            # reparte un total entero entre los 132 periodos
            base, resto = divmod(total, n)
            return [base + (1 if i < resto else 0) for i in range(n)]
        cols = {k: reparto(v) for k, v in C.CONTROLES.items()}
        desc, pred, agg, pg = {}, {}, {}, {}
        for i, per in enumerate(C.PERIODOS):
            t, b, r, s = cols['total'][i], cols['n_b'][i], cols['n_r'][i], cols['n_s'][i]
            desc[per] = (t, b, r, s, cols['fuera_de_b'][i], cols['b_fuera_de_r'][i])
            pred[per] = (t, b, r, cols['n_r_horario_completo'][i])
            agg[per] = pg[per] = (t, b, r, s)
        return desc, pred, agg, pg, C.K03_K05_AUDITORIA

    def test_todo_concilia(self):
        filas, tot, problemas = self.C.conciliar(*self._fuentes())
        self.assertEqual((len(filas), problemas), (132, []))
        self.assertEqual(tot, self.C.CONTROLES)

    def test_falta_un_periodo_en_una_fuente(self):
        desc, pred, agg, pg, k = self._fuentes()
        del agg[202012]
        problemas = self.C.conciliar(desc, pred, agg, pg, k)[2]
        self.assertTrue(any('agregado BI: faltan 1' in p for p in problemas))
        self.assertTrue(any(p.startswith('202012') for p in problemas))

    def test_diferencia_en_un_periodo(self):
        desc, pred, agg, pg, k = self._fuentes()
        t, b, r, s = pg[201906]
        pg[201906] = (t, b, r - 1, s)
        self.assertTrue(any(p.startswith('201906') for p in self.C.conciliar(desc, pred, agg, pg, k)[2]))

    def test_total_distinto_del_control(self):
        desc, pred, agg, pg, k = self._fuentes()
        for fuente in (desc, pred, agg, pg):          # misma diferencia en todas: concilian entre sí, pero no con el control
            fila = list(fuente[201101]); fila[0] += 1; fuente[201101] = tuple(fila)
        problemas = self.C.conciliar(desc, pred, agg, pg, k)[2]
        self.assertTrue(any('total total' in p for p in problemas))

    def test_kpi_distinto_de_la_auditoria(self):
        desc, pred, agg, pg, _ = self._fuentes()
        self.assertTrue(any(p.startswith('K03') for p in self.C.conciliar(desc, pred, agg, pg, (81.9, 1.934013))[2]))

    def test_codigo_de_salida(self):
        C = self.C
        original = C.leer_fuentes
        with tempfile.TemporaryDirectory() as d:
            try:
                C.leer_fuentes = lambda c, s: self._fuentes()
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(C.main(Path(d), Path(d)), 0)
                desc, pred, agg, pg, k = self._fuentes(); del pred[201507]
                C.leer_fuentes = lambda c, s: (desc, pred, agg, pg, k)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(C.main(Path(d), Path(d)), 1)
                self.assertTrue(json.loads((Path(d) / 'conciliacion_consumo.json').read_text(encoding='utf-8'))['problemas'])
            finally:
                C.leer_fuentes = original


if __name__ == '__main__':
    unittest.main()
