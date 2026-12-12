"""Pruebas de robustez del staging: duplicados con varias huellas, idempotencia por SHA-256, recuperación de una
publicación interrumpida, fechas reales, cruce entre archivos y protecciones del cargador."""
from pathlib import Path
import gzip
import json
import os
import shutil
import sys
import tempfile
import unittest

from sinteticos import vuelo, escribir_csv, BASE
from bts_etl.config import cargar
from bts_etl.control import Bitacora, ya_procesado, limpiar_temporales, publicar_atomico, artefactos_integros
from bts_etl.pipeline import procesar_periodo
from bts_etl.esquema import normalizar, ValorNoRepresentable
from bts_etl.cruces import cruzar
from bts_etl import cargador_pg as cpg

CFG = cargar('pipeline.toml')
REGLAS = cargar('reglas_calidad.toml')
PG = dict(CFG['postgres'])


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.dir = Path(self.tmp.name)
        self.raw = self.dir / 'raw'; self.raw.mkdir()
        self.stg = self.dir / 'staging'; self.ctl = self.dir / 'control'
        self.bit = Bitacora(self.ctl, 'T-REC')

    def tearDown(self):
        self.tmp.cleanup()

    def correr(self, filas, anio=2011, mes=1, forzar=False):
        ruta = escribir_csv(self.raw, filas, anio, mes)
        return ruta, procesar_periodo(ruta, self.stg, REGLAS, CFG, self.bit, forzar)

    def cal(self, p=201101):
        return json.loads((self.stg / f'periodo={p}' / f'calidad_{p}.json').read_text(encoding='utf-8'))


class TestDuplicadosVariasHuellas(Base):
    def test_secuencia_A_B_B(self):
        self.correr([vuelo(), vuelo(Tail_Number='NB'), vuelo(Tail_Number='NB')])
        c = self.cal()
        self.assertEqual(c['resumen_reglas']['C07']['incumplimientos'], 1)   # B es colisión con A
        self.assertEqual(c['resumen_reglas']['C06']['incumplimientos'], 1)   # el segundo B es copia exacta del primero
        self.assertEqual(c['identificacion'], {
            'grupos_clave_repetida': 1, 'filas_en_grupos_clave_repetida': 3,
            'grupos_con_duplicado_exacto': 1, 'duplicados_exactos_excedentes': 1,
            'grupos_con_colision': 1, 'colisiones_contenido_distinto': 1,
            'filas_clave_incompleta': 0, 'duplicados_exactos_excedentes_clave_incompleta': 0})

    def test_A_A_B_B_B_y_grupo_independiente(self):
        filas = [vuelo(), vuelo(), vuelo(Tail_Number='NB'), vuelo(Tail_Number='NB'), vuelo(Tail_Number='NB'),
                 vuelo(Flight_Number_Reporting_Airline='2'), vuelo(Flight_Number_Reporting_Airline='2', DepTime='0907')]
        self.correr(filas)
        i = self.cal()['identificacion']
        self.assertEqual((i['grupos_clave_repetida'], i['filas_en_grupos_clave_repetida']), (2, 7))
        self.assertEqual((i['duplicados_exactos_excedentes'], i['grupos_con_duplicado_exacto']), (3, 1))
        self.assertEqual((i['colisiones_contenido_distinto'], i['grupos_con_colision']), (2, 2))

    def test_duplicado_con_clave_incompleta(self):
        self.correr([vuelo(CRSDepTime=''), vuelo(CRSDepTime='')])
        i = self.cal()['identificacion']
        self.assertEqual((i['filas_clave_incompleta'], i['duplicados_exactos_excedentes_clave_incompleta']), (2, 1))
        self.assertEqual(i['grupos_clave_repetida'], 0)


class TestIdempotenciaSHA(Base):
    def test_corrupcion_del_mismo_tamano_se_detecta(self):
        ruta, _ = self.correr([vuelo()])
        d = self.stg / 'periodo=201101'
        arch = d / 'hallazgos_201101.csv.gz'
        b = bytearray(arch.read_bytes()); b[-5] ^= 0xFF; arch.write_bytes(bytes(b))   # mismo tamaño
        marca = json.loads((d / '_EXITO.json').read_text(encoding='utf-8'))
        self.assertFalse(ya_procesado(d, marca['clave_idempotencia']))
        self.assertTrue(ya_procesado(d, marca['clave_idempotencia'], verificar_sha=False))  # solo tamaño: no lo vería
        r = procesar_periodo(ruta, self.stg, REGLAS, CFG, self.bit)
        self.assertEqual(r['estado'], 'exitoso')


class TestRecuperacionPublicacion(Base):
    def test_interrupcion_entre_renombrados_restaura_version_anterior(self):
        self.correr([vuelo()])
        final = self.stg / 'periodo=201101'
        sha_antes = json.loads((final / '_EXITO.json').read_text(encoding='utf-8'))['artefactos']
        nuevo = self.stg / 'periodo=201101.tmp-NUEVA'; shutil.copytree(final, nuevo)
        with self.assertRaises(RuntimeError):
            publicar_atomico(nuevo, final, _fallo_entre_renombrados=True)
        self.assertFalse(final.exists())                                       # estado intermedio
        acciones = limpiar_temporales(self.stg)
        self.assertTrue(any(a.startswith('restaurado:') for a in acciones), acciones)
        self.assertTrue(final.exists())
        self.assertEqual(json.loads((final / '_EXITO.json').read_text(encoding='utf-8'))['artefactos'], sha_antes)
        self.assertIsNotNone(artefactos_integros(final))
        self.assertEqual(sorted(p.name for p in self.stg.iterdir()), ['periodo=201101'])

    def test_old_sobrante_con_final_integro_se_elimina(self):
        self.correr([vuelo()])
        shutil.copytree(self.stg / 'periodo=201101', self.stg / 'periodo=201101.old-abc123')
        acciones = limpiar_temporales(self.stg)
        self.assertEqual(acciones, ['eliminado:periodo=201101.old-abc123'])

    def test_fallo_en_publicacion_dentro_del_pipeline_no_pierde_datos(self):
        ruta, _ = self.correr([vuelo()])
        import bts_etl.pipeline as pl
        original = pl.publicar_atomico
        pl.publicar_atomico = lambda t, f: original(t, f, _fallo_entre_renombrados=True)
        try:
            with self.assertRaises(RuntimeError):
                procesar_periodo(ruta, self.stg, REGLAS, CFG, self.bit, forzar=True)
        finally:
            pl.publicar_atomico = original
        limpiar_temporales(self.stg)
        self.assertIsNotNone(artefactos_integros(self.stg / 'periodo=201101'))


class TestFechasReales(Base):
    def test_normalizar_rechaza_fechas_inexistentes(self):
        for v in ('2011-02-30', '2011-13-01', '2011-01-32', '2011-00-10'):
            with self.assertRaises(ValorNoRepresentable, msg=v):
                normalizar('FlightDate', v)
        self.assertEqual(normalizar('FlightDate', '2012-02-29'), '2012-02-29')   # bisiesto válido

    def test_fila_con_fecha_inexistente_se_rechaza_sin_romper_conciliacion(self):
        self.correr([vuelo(), vuelo(FlightDate='2011-01-32', Flight_Number_Reporting_Airline='5')])
        c = self.cal()
        self.assertEqual(c['conciliacion'], {'leidos': 2, 'staging': 1, 'rechazados': 1, 'cuadra': True})
        self.assertEqual(c['resumen_reglas']['Q02']['incumplimientos'], 1)


class TestCruceEntreArchivos(Base):
    def test_registro_fuera_de_periodo_coincide_con_otro_archivo(self):
        feb = dict(FlightDate='2011-02-01', Month='2', DayofMonth='1', DayOfWeek='2')
        self.correr([vuelo(), vuelo(**feb)])                                  # enero trae un vuelo de febrero
        self.assertEqual(self.cal()['registros_fuera_de_periodo'], 1)
        self.correr([vuelo(**feb), vuelo(**feb, Flight_Number_Reporting_Airline='3'),
                     vuelo(**{**feb, 'Flight_Number_Reporting_Airline': '3', 'DepTime': '0911'})], anio=2011, mes=2)
        # febrero: el vuelo 1 es copia exacta del de enero; vuelo 3 no tiene par en enero
        r = cruzar(self.stg)
        self.assertEqual(r['registros_fuera_de_periodo'], 1)
        self.assertEqual([(c['periodo_a'], c['ordinal_a'], c['periodo_b'], c['ordinal_b'], c['tipo']) for c in r['coincidencias']],
                         [('201101', '2', '201102', '1', 'duplicado_exacto')])

    def test_colision_entre_archivos(self):
        feb = dict(FlightDate='2011-02-01', Month='2', DayofMonth='1', DayOfWeek='2')
        self.correr([vuelo(**feb)])
        self.correr([vuelo(**feb, Tail_Number='NOTRO')], anio=2011, mes=2)
        tipos = [c['tipo'] for c in cruzar(self.stg)['coincidencias']]
        self.assertEqual(tipos, ['colision'])

    def test_destino_no_procesado_se_informa(self):
        self.correr([vuelo(FlightDate='2011-03-01', Month='3', DayofMonth='1', DayOfWeek='2', Quarter='1')])
        self.assertEqual(cruzar(self.stg)['periodos_destino_no_procesados'], [201103])


class TestProteccionCargador(Base):
    def test_puerto_nativo_y_host_remoto_rechazados(self):
        with self.assertRaises(cpg.DestinoNoPermitido):
            cpg.validar_destino({**PG, 'puerto': 5432})
        with self.assertRaises(cpg.DestinoNoPermitido):
            cpg.validar_destino({**PG, 'host': '192.168.1.10'})
        self.assertEqual(cpg.validar_destino(PG), 5433)

    def test_variables_de_entorno_no_redirigen_la_conexion(self):
        os.environ['PGPORT'] = '5432'; os.environ['PGHOST'] = 'otro'
        try:
            env = cpg.entorno_psql(PG)
            self.assertNotIn('PGPORT', env); self.assertNotIn('PGHOST', env)
            args = cpg.argumentos_conexion(PG)
            self.assertEqual(args[args.index('-p') + 1], '5433')
            self.assertIn('-w', args)                                         # nunca pide contraseña interactiva
        finally:
            del os.environ['PGPORT']; del os.environ['PGHOST']

    def test_paquete_y_script_completos_sin_conectarse(self):
        self.correr([vuelo(), vuelo(ArrTime='2400', Flight_Number_Reporting_Airline='4')])
        r = cpg.cargar_periodo(self.stg / 'periodo=201101', self.ctl, PG, None, ejecutar=False)
        paq = self.stg / 'periodo=201101' / '_carga'
        self.assertEqual(sorted(p.name for p in paq.iterdir()),
                         ['archivo_fuente.csv', 'carga_201101.sql', 'ejecucion.csv', 'hallazgos.csv', 'reglas.csv', 'resumen.csv'])
        s = Path(r['script']).read_text(encoding='utf-8')
        orden = ["control.instancia WHERE id = ANY (ARRAY['bts-grupo3-docker'", 'INSERT INTO control.archivo_fuente',
                 'INSERT INTO control.ejecucion', 'TRUNCATE staging.vuelos_p201101', 'FROM pstdin',
                 'TRUNCATE calidad.hallazgo_p201101', 'DELETE FROM calidad.resultado_regla WHERE periodo = 201101',
                 'INSERT INTO calidad.resumen_periodo', 'INSERT INTO control.carga_periodo', "'reglas 201101 completas'"]
        posiciones = [s.index(x) for x in orden]
        self.assertEqual(posiciones, sorted(posiciones))                     # orden transaccional correcto
        self.assertIn('-1', r['comando']); self.assertIn('5433', r['comando'])
        ejec = (paq / 'ejecucion.csv').read_text(encoding='utf-8')
        self.assertIn('T-REC', ejec)
        with open(paq / 'hallazgos.csv', encoding='utf-8') as f:
            self.assertEqual(sum(1 for _ in f) - 1, 1)                        # el 2400 (C03)

    def test_manifiesto_con_sha_distinto_aborta(self):
        self.correr([vuelo()])
        man = self.dir / 'man.json'
        man.write_text(json.dumps({'archivos': [{'periodo': 201101, 'sha256': '0' * 64}]}), encoding='utf-8')
        with self.assertRaises(RuntimeError):
            cpg.preparar_paquete(self.stg / 'periodo=201101', self.ctl, man)

    @unittest.skipUnless(sys.platform == 'win32', 'psql simulado como .bat (Windows)')
    def test_fallo_de_psql_se_propaga(self):
        self.correr([vuelo()])
        falso = self.dir / 'psql_falso.bat'
        falso.write_text('@echo off\r\nmore > NUL\r\nexit /b 3\r\n', encoding='ascii')
        with self.assertRaises(RuntimeError) as cm:
            cpg.cargar_periodo(self.stg / 'periodo=201101', self.ctl, {**PG, 'psql': str(falso)}, None)
        self.assertIn('código 3', str(cm.exception))

    def test_verificacion_recibe_criterios_desde_calidad(self):
        self.correr([vuelo(), vuelo(), vuelo(Cancelled='1.00', Diverted='1.00', Flight_Number_Reporting_Airline='8')])
        r = cpg.verificar_periodo(self.stg / 'periodo=201101', PG, BASE / 'sql' / 'verificacion' / '01_verificar_carga_periodo.sql', ejecutar=False)
        self.assertEqual(r['variables'], {'periodo': 201101, 'esperadas': 3, 'regulares': 2, 'cancelados': 0, 'desviados': 0,
                                          'contradictorios': 1, 'exactos': 1, 'grupos_clave': 1})
        self.assertIn('ON_ERROR_STOP=1', r['comando'])

    def test_sql_de_verificacion_usa_aserciones(self):
        s = (BASE / 'sql' / 'verificacion' / '01_verificar_carga_periodo.sql').read_text(encoding='utf-8')
        self.assertGreaterEqual(s.count('control.afirmar('), 14)
        self.assertNotIn('DELETE', s.upper().replace('DELETED', ''))
        ddl = (BASE / 'sql' / 'ddl' / '02_control.sql').read_text(encoding='utf-8')
        self.assertIn("RAISE EXCEPTION 'FALLO DE VERIFICACIÓN", ddl)
        self.assertNotIn("'bts-grupo3-docker'", ddl)          # el marcador lo inserta 90_marcador_docker.sql
        self.assertIn("'bts-grupo3-docker'", (BASE / 'sql' / 'ddl' / '90_marcador_docker.sql').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
