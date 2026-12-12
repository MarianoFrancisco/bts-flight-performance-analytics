"""Pruebas de extracción, calidad, staging, conciliación e idempotencia con datos sintéticos.
Ejecutar: python -I -B -m unittest discover -s tests -v   (desde la carpeta del componente)"""
from pathlib import Path
import csv
import gzip
import json
import tempfile
import unittest

from sinteticos import vuelo, cancelado, desviado, escribir_csv, BASE  # noqa: F401
from bts_etl.config import cargar
from bts_etl.control import Bitacora, sha256_archivo, limpiar_temporales
from bts_etl.extraccion import ErrorEstructura, leer_registros
from bts_etl.pipeline import procesar_periodo, CABECERA_STAGING
from bts_etl.esquema import CABECERA_ESPERADA

CFG = cargar('pipeline.toml')
REGLAS = cargar('reglas_calidad.toml')


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.raw = self.dir / 'raw'; self.raw.mkdir()
        self.stg = self.dir / 'staging'
        self.bit = Bitacora(self.dir / 'control', 'TEST-0001')

    def tearDown(self):
        self.tmp.cleanup()

    def correr(self, filas, forzar=False, **kw):
        ruta = escribir_csv(self.raw, filas, **kw) if filas is not None else None
        return ruta, procesar_periodo(ruta, self.stg, REGLAS, CFG, self.bit, forzar)

    def salida(self, periodo=201101):
        d = self.stg / f'periodo={periodo}'
        cal = json.loads((d / f'calidad_{periodo}.json').read_text(encoding='utf-8'))
        with gzip.open(d / f'hallazgos_{periodo}.csv.gz', 'rt', encoding='utf-8') as f:
            hall = list(csv.DictReader(f))
        with gzip.open(d / f'staging_{periodo}.csv.gz', 'rt', encoding='utf-8') as f:
            stg = list(csv.DictReader(f))
        with open(d / f'rechazos_{periodo}.csv', encoding='utf-8') as f:
            rech = list(csv.DictReader(f))
        return cal, hall, stg, rech

    def incumple(self, cal, regla):
        return cal['resumen_reglas'].get(regla, {}).get('incumplimientos', 0)


class TestCasos(Base):
    def test_registro_valido(self):
        _, r = self.correr([vuelo()])
        cal, hall, stg, rech = self.salida()
        self.assertEqual(r['estado'], 'exitoso')
        self.assertEqual(cal['conciliacion'], {'leidos': 1, 'staging': 1, 'rechazados': 0, 'cuadra': True})
        self.assertEqual(hall, [])
        self.assertEqual(cal['contextos']['regular'], 1)
        self.assertEqual(stg[0]['cancelled'], '0')          # "0.00" -> 0 (sin pérdida)
        self.assertEqual(stg[0]['dep_delay'], '-4.00')       # numérico conservado con signo
        self.assertEqual(stg[0]['dest_state_fips'], '06')    # texto con cero inicial intacto
        self.assertTrue(stg[0]['huella_fila'].startswith('\\x') and len(stg[0]['huella_fila']) == 66)
        self.assertEqual(list(stg[0].keys()), CABECERA_STAGING)

    def test_cancelado(self):
        self.correr([cancelado()])
        cal, hall, _, _ = self.salida()
        self.assertEqual(cal['contextos']['cancelado'], 1)
        self.assertEqual(self.incumple(cal, 'Q09'), 0)
        self.assertNotIn('Q12', cal['resumen_reglas'])       # Q12 solo aplica a regulares
        self.assertEqual(cal['ausencias_por_contexto']['cancelado']['ausentes']['ArrDelay'], 1)

    def test_cancelado_sin_motivo_y_con_salida(self):
        self.correr([cancelado(CancellationCode='', DepTime='1811', WheelsOff='1830', DivAirportLandings='9')])
        cal, hall, _, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'Q09'), 1)
        self.assertEqual(self.incumple(cal, 'C05'), 1)
        self.assertEqual(self.incumple(cal, 'C04'), 1)       # código especial 9 identificado

    def test_desviado(self):
        self.correr([desviado()])
        cal, _, _, _ = self.salida()
        self.assertEqual(cal['contextos']['desviado'], 1)
        self.assertEqual(self.incumple(cal, 'Q08'), 0)
        self.correr([desviado(ArrDelay='10.00')], forzar=True)
        cal, hall, _, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'Q08'), 1)
        self.assertIn('Q08', {h['regla'] for h in hall})

    def test_cancelado_y_desviado(self):
        self.correr([cancelado(Diverted='1.00')])
        cal, hall, stg, _ = self.salida()
        self.assertEqual(cal['contextos']['cancelado_y_desviado'], 1)
        self.assertEqual(self.incumple(cal, 'C01'), 1)
        self.assertEqual(len(stg), 1)                        # se registra, no se elimina

    def test_retraso_negativo_no_es_error(self):
        self.correr([vuelo(DepDelay='-30.00', DepDelayMinutes='0.00', DepDel15='0.00')])
        cal, hall, _, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'Q06'), 0)
        self.assertEqual(self.incumple(cal, 'Q14'), 0)
        self.assertEqual(hall, [])

    def test_retraso_mayor_24h(self):
        self.correr([vuelo(ArrDelay='1500.00', ArrDelayMinutes='1500.00', ArrDel15='1.00',
                           CarrierDelay='1500.00', WeatherDelay='0.00', NASDelay='0.00',
                           SecurityDelay='0.00', LateAircraftDelay='0.00')])
        cal, hall, stg, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'C02'), 1)
        self.assertEqual(self.incumple(cal, 'Q07'), 0)
        self.assertEqual(stg[0]['arr_delay'], '1500.00')     # no se recorta

    def test_duracion_negativa(self):
        self.correr([vuelo(CRSElapsedTime='-56.00')])
        cal, hall, stg, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'Q14'), 1)
        h = [x for x in hall if x['regla'] == 'Q14'][0]
        self.assertEqual((h['registro_ordinal'], h['columna'], h['valor']), ('1', 'CRSElapsedTime', '-56.00'))
        self.assertEqual(stg[0]['crs_elapsed_time'], '-56.00')

    def test_hora_2400(self):
        self.correr([vuelo(ArrTime='2400')])
        cal, hall, stg, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'Q05'), 0)       # 2400 es válida
        self.assertEqual(self.incumple(cal, 'C03'), 1)       # pero se identifica
        self.assertEqual(stg[0]['arr_time'], '2400')         # sin convertir

    def test_numero_de_vuelo_texto_con_dominio_entero(self):
        self.correr([vuelo(Flight_Number_Reporting_Airline='12A')])
        cal, _, stg, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'Q13'), 1)       # detectado como en el DA
        self.assertEqual(stg[0]['flight_number_reporting_airline'], '12A')   # conservado

    def test_hora_invalida(self):
        self.correr([vuelo(DepTime='0960')])
        cal, _, _, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'Q05'), 1)

    def test_clave_incompleta(self):
        self.correr([vuelo(CRSDepTime='')])
        cal, hall, stg, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'Q10'), 1)
        self.assertEqual(stg[0]['crs_dep_time'], '')         # no se imputa 0000

    def test_duplicado_exacto(self):
        self.correr([vuelo(), vuelo()])
        cal, hall, stg, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'C06'), 1)
        self.assertEqual(self.incumple(cal, 'C07'), 0)
        h = [x for x in hall if x['regla'] == 'C06'][0]
        self.assertEqual((h['registro_ordinal'], h['valor']), ('2', '1'))
        self.assertEqual(len(stg), 2)                        # ambas copias se conservan
        self.assertEqual(stg[0]['huella_fila'], stg[1]['huella_fila'])

    def test_colision_de_clave(self):
        self.correr([vuelo(), vuelo(Tail_Number='N999ZZ')])
        cal, hall, _, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'C07'), 1)
        self.assertEqual(self.incumple(cal, 'C06'), 0)

    def test_calendario_y_periodo(self):
        self.correr([vuelo(DayOfWeek='7'), vuelo(FlightDate='2011-02-01', Month='2', DayofMonth='1',
                                                  DayOfWeek='2', Flight_Number_Reporting_Airline='2')])
        cal, _, _, _ = self.salida()
        self.assertEqual(self.incumple(cal, 'Q02'), 1)       # día de semana incoherente
        self.assertEqual(self.incumple(cal, 'Q03'), 1)       # fecha fuera del mes del archivo

    def test_fila_con_campos_incorrectos_se_rechaza_y_concilia(self):
        self.correr([vuelo(), vuelo()[:50]])
        cal, _, stg, rech = self.salida()
        self.assertEqual(cal['conciliacion'], {'leidos': 2, 'staging': 1, 'rechazados': 1, 'cuadra': True})
        self.assertEqual(self.incumple(cal, 'Q01'), 1)
        self.assertEqual((rech[0]['registro_ordinal'], rech[0]['motivo']), ('2', 'numero_de_campos'))

    def test_valor_no_representable_se_rechaza(self):
        self.correr([vuelo(Cancelled='0.50')])
        cal, _, stg, rech = self.salida()
        self.assertEqual(len(stg), 0)
        self.assertEqual((rech[0]['motivo'], rech[0]['columna']), ('valor_no_representable', 'Cancelled'))
        self.assertTrue(cal['conciliacion']['cuadra'])


class TestArchivo(Base):
    def test_cabecera_invalida_falla_sin_publicar(self):
        cab = list(CABECERA_ESPERADA); cab[0], cab[1] = cab[1], cab[0]
        ruta = escribir_csv(self.raw, [vuelo()], cabecera=cab)
        with self.assertRaises(ErrorEstructura):
            procesar_periodo(ruta, self.stg, REGLAS, CFG, self.bit)
        self.assertFalse((self.stg / 'periodo=201101').exists())
        self.assertEqual(list(self.stg.iterdir()), [])        # el temporal se eliminó
        eventos = (self.dir / 'control' / 'eventos_archivo.jsonl').read_text(encoding='utf-8')
        self.assertIn('"fallido"', eventos)

    def test_archivo_vacio(self):
        ruta = self.raw / 'On_Time_Reporting_Carrier_On_Time_Performance_(1987_present)_2011_1.csv'
        ruta.write_text('', encoding='utf-8')
        with self.assertRaises(ErrorEstructura):
            list(leer_registros(ruta))

    def test_original_no_se_modifica(self):
        ruta = escribir_csv(self.raw, [vuelo(), cancelado(Flight_Number_Reporting_Airline='7')])
        antes = sha256_archivo(ruta)
        procesar_periodo(ruta, self.stg, REGLAS, CFG, self.bit)
        self.assertEqual(sha256_archivo(ruta), antes)


class TestIdempotencia(Base):
    def test_reprocesar_se_omite_y_forzar_reemplaza(self):
        ruta, r1 = self.correr([vuelo()])
        marca1 = (self.stg / 'periodo=201101' / '_EXITO.json').read_text(encoding='utf-8')
        r2 = procesar_periodo(ruta, self.stg, REGLAS, CFG, self.bit)
        self.assertEqual(r2['estado'], 'omitido_idempotente')
        r3 = procesar_periodo(ruta, self.stg, REGLAS, CFG, Bitacora(self.dir / 'control', 'TEST-0002'), forzar=True)
        self.assertEqual(r3['estado'], 'exitoso')
        marca3 = json.loads((self.stg / 'periodo=201101' / '_EXITO.json').read_text(encoding='utf-8'))
        self.assertEqual(marca3['id_ejecucion'], 'TEST-0002')
        self.assertEqual(json.loads(marca1)['clave_idempotencia'], marca3['clave_idempotencia'])
        self.assertEqual(len([p for p in self.stg.iterdir()]), 1)   # sin restos ni duplicados

    def test_fuente_cambiada_reprocesa(self):
        ruta, _ = self.correr([vuelo()])
        escribir_csv(self.raw, [vuelo(), vuelo(Flight_Number_Reporting_Airline='9')])
        r = procesar_periodo(ruta, self.stg, REGLAS, CFG, self.bit)
        self.assertEqual(r['estado'], 'exitoso')
        self.assertEqual(r['leidos'], 2)

    def test_artefacto_danado_reprocesa(self):
        ruta, _ = self.correr([vuelo()])
        (self.stg / 'periodo=201101' / 'staging_201101.csv.gz').write_bytes(b'corrupto')
        r = procesar_periodo(ruta, self.stg, REGLAS, CFG, self.bit)
        self.assertEqual(r['estado'], 'exitoso')

    def test_recuperacion_de_temporales(self):
        (self.stg / 'periodo=201101.tmp-CORTADA').mkdir(parents=True)
        self.assertEqual(limpiar_temporales(self.stg), ['eliminado:periodo=201101.tmp-CORTADA'])
        self.assertEqual(list(self.stg.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
