"""Controles de calidad fila a fila. Detectan y registran; NUNCA corrigen, excluyen ni imputan.

- Q01–Q15: misma semántica e identificadores que el diagnóstico del Data Administrator
  (data_administrator/scripts/diagnostico.py v1.0.0), reimplementados para ejecutarse dentro del
  flujo de extracción con referencia (periodo, ordinal) por hallazgo.
- C01–C12: controles complementarios de Data Engineering derivados del diagnóstico inicial de los 132 archivos
  (estados contradictorios, demoras extremas, 2400, duplicados, colisiones, etc.).
"""
from collections import Counter, defaultdict
from datetime import date
import math

from .esquema import COLUMNAS, FLAGS, HORAS, TEXTO, MEDIDAS, CON_SIGNO, FECHA, CAUSAS

I = {c: i for i, c in enumerate(COLUMNAS)}
IDX_SIN_NOMBRE = 109

# id: (area, descripcion, severidad, origen, unidad_de_evaluacion)
REGLAS = {
    'Q01': ('Estructura', 'Número de campos igual a la cabecera.', 'Alta', 'DA', 'registro'),
    'Q02': ('Calendario', 'Fecha válida y consistente con año, trimestre, mes, día y día ISO de semana.', 'Alta', 'DA', 'registro'),
    'Q03': ('Cobertura', 'Fecha del registro correspondiente al año-mes del nombre del archivo.', 'Alta', 'DA', 'registro'),
    'Q04': ('Estado', 'Indicadores no vacíos representables por 0 o 1.', 'Alta', 'DA', 'celda'),
    'Q05': ('Horario', 'Hora local HHMM de cuatro dígitos; 2400 válida sin convertir.', 'Media', 'DA', 'celda'),
    'Q06': ('Salida', 'DepDelayMinutes=max(DepDelay,0) y DepDel15=(DepDelay>=15), si los tres están disponibles.', 'Media', 'DA', 'registro'),
    'Q07': ('Llegada', 'ArrDelayMinutes=max(ArrDelay,0) y ArrDel15=(ArrDelay>=15), si los tres están disponibles.', 'Media', 'DA', 'registro'),
    'Q08': ('Desvío', 'ArrDelay y ActualElapsedTime ausentes en vuelos desviados, según README.', 'Media', 'DA', 'registro'),
    'Q09': ('Cancelación', 'Motivo informado en vuelos cancelados.', 'Media', 'DA', 'registro'),
    'Q10': ('Identificación', 'Componentes de la clave candidata presentes.', 'Alta', 'DA', 'registro'),
    'Q11': ('Columna sin nombre', 'Celda adicional sin nombre vacía.', 'Baja', 'DA', 'registro'),
    'Q12': ('Llegada regular', 'ArrDelay informado en vuelos no cancelados ni desviados.', 'Media', 'DA', 'registro'),
    'Q13': ('Dominio numérico', 'Medidas e identificadores numéricos finitos; enteros donde corresponde.', 'Alta', 'DA', 'celda'),
    'Q14': ('Medidas', 'Duraciones y distancias no negativas (demoras con signo excluidas).', 'Media', 'DA', 'celda'),
    'Q15': ('Estado', 'Cancelled y Diverted presentes.', 'Alta', 'DA', 'registro'),
    'C01': ('Estado', 'Estado contradictorio: Cancelled=1 y Diverted=1.', 'Alta', 'DE', 'registro'),
    'C02': ('Demora', 'Demora estrictamente mayor que el umbral configurado (minutos).', 'Media', 'DE', 'celda'),
    'C03': ('Horario', 'Hora especial 2400 (se conserva; informativo).', 'Info', 'DE', 'celda'),
    'C04': ('Desvío', 'DivAirportLandings=9: código especial (cancelado tras despegar), no un conteo.', 'Info', 'DE', 'registro'),
    'C05': ('Cancelación', 'Cancelado con evidencia de salida (DepTime o WheelsOff presentes).', 'Info', 'DE', 'registro'),
    'C06': ('Duplicados', 'Duplicado exacto: fila idéntica a otra del mismo archivo.', 'Alta', 'DE', 'registro'),
    'C07': ('Identificación', 'Colisión de clave candidata con contenido diferente.', 'Alta', 'DE', 'registro'),
    'C08': ('Salida regular', 'DepDelay informado en vuelos no cancelados ni desviados.', 'Media', 'DE', 'registro'),
    'C09': ('Causas', 'Con ArrDel15=1: causas presentes y su suma igual a ArrDelay (±0,5).', 'Media', 'DE', 'registro'),
    'C10': ('Duración', 'ActualElapsedTime = AirTime + TaxiIn + TaxiOut (±0,5), si los cuatro existen.', 'Baja', 'DE', 'registro'),
    'C11': ('Medidas', 'Velocidad implícita Distance/(AirTime/60) por encima del umbral (mph).', 'Baja', 'DE', 'registro'),
    'C12': ('Identificación', 'Origen igual a destino.', 'Media', 'DE', 'registro'),
}
CONTEXTOS = ('regular', 'cancelado', 'desviado', 'cancelado_y_desviado', 'estado_indeterminado')
CLAVE_POR_DEFECTO = ('FlightDate', 'Reporting_Airline', 'Flight_Number_Reporting_Airline',
                     'OriginAirportID', 'DestAirportID', 'CRSDepTime')


def num(v):
    """float finito o None (vacío, texto, NaN, inf)."""
    if v == '':
        return None
    try:
        x = float(v)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def hora_valida(v):
    return len(v) == 4 and v.isascii() and v.isdigit() and (v == '2400' or (int(v[:2]) < 24 and int(v[2:]) < 60))


def contexto(cancelled, diverted):
    """Contexto técnico para evaluar reglas (equivale a context_of del DA). No es `estado_vuelo`."""
    a, b = num(cancelled), num(diverted)
    if a not in (0, 1) or b not in (0, 1):
        return 'estado_indeterminado'
    if a == 1 and b == 1:
        return 'cancelado_y_desviado'
    return 'cancelado' if a == 1 else 'desviado' if b == 1 else 'regular'


def demora_coherente(d, m, f):
    a, b, c = num(d), num(m), num(f)
    if None in (a, b, c):
        return None
    return math.isclose(b, max(a, 0), abs_tol=1e-8) and c == (1 if a >= 15 else 0)


class Registro:
    """Acumula evaluados/incumplimientos por (regla, columna) y escribe hallazgos fila a fila."""

    def __init__(self, periodo, escritor_hallazgos=None, max_por_regla=100000):
        self.periodo = periodo
        self.stats = defaultdict(lambda: [0, 0])
        self.escritos = Counter()
        self.max = max_por_regla
        self.w = escritor_hallazgos
        self.ausentes_contexto = defaultdict(lambda: [0] * 110)
        self.filas_contexto = Counter()

    def add(self, regla, ok, ordinal=None, columna='', valor=''):
        if ok is None:          # regla no aplicable: no cuenta como evaluada
            return
        s = self.stats[(regla, columna)]
        s[0] += 1
        if not ok:
            s[1] += 1
            if self.w is not None and ordinal is not None and self.escritos[(regla, columna)] < self.max:
                self.escritos[(regla, columna)] += 1
                self.w.writerow([self.periodo, ordinal, regla, columna, valor])

    def exportar(self):
        filas = []
        for (regla, col), (ev, inc) in sorted(self.stats.items()):
            area, desc, sev, origen, unidad = REGLAS[regla]
            filas.append({'periodo': self.periodo, 'regla': regla, 'columna': col, 'area': area,
                          'descripcion': desc, 'severidad': sev, 'origen': origen, 'unidad': unidad,
                          'evaluados': ev, 'incumplimientos': inc,
                          'hallazgos_escritos': self.escritos[(regla, col)],
                          'truncado': self.escritos[(regla, col)] < inc})
        return filas


class Evaluador:
    def __init__(self, registro, periodo_nominal, umbrales, clave=CLAVE_POR_DEFECTO):
        self.r = registro
        self.anio_nom, self.mes_nom = divmod(periodo_nominal, 100) if periodo_nominal else (None, None)
        self.demora_ext = float(umbrales.get('demora_extrema_min', 1440))
        self.vel_max = float(umbrales.get('velocidad_maxima_mph', 700))
        self.ik = [I[c] for c in clave]
        # clave completa -> (ordinal, huella) mientras la clave aparece una sola vez;
        # al repetirse pasa a {huella: [primer_ordinal, conteo]} (permite A, B, B: B se reconoce como duplicado exacto).
        self.claves = {}
        self.huellas_sin_clave = {}  # huella -> [primer_ordinal, conteo] (filas con clave incompleta)
        self.claves_repetidas = set()
        self.cache_fechas = {}
        self.ok_celda = defaultdict(dict)  # cache de validez por (col, valor)

    # ---- Controles por celda (Q04, Q05, Q13, Q14, C02, C03) ----
    def celdas(self, fila, ordinal):
        r = self.r
        for col in COLUMNAS:
            v = fila[I[col]]
            # Flight_Number se guarda como texto, pero su dominio se valida como entero (paridad con Q13 del DA).
            if v == '' or (col in TEXTO and col != 'Flight_Number_Reporting_Airline') or col in FECHA:
                continue
            cache = self.ok_celda[col]
            res = cache.get(v)
            if res is None:
                if col in FLAGS:
                    res = ('Q04', num(v) in (0, 1))
                elif col in HORAS:
                    res = ('Q05', hora_valida(v))
                else:
                    x = num(v)
                    res = ('Q13', x is not None and (col in MEDIDAS or x.is_integer()))
                if len(cache) < 50000:
                    cache[v] = res
            r.add(res[0], res[1], ordinal, col, v)
            if col in HORAS and v == '2400':
                r.add('C03', False, ordinal, col, v)
            if col in MEDIDAS:
                x = num(v)
                if x is not None:
                    if col not in CON_SIGNO and col != 'Flights':   # mismo alcance de Q14 que el DA
                        r.add('Q14', x >= 0, ordinal, col, v)
                    if col in ('DepDelay', 'ArrDelay', 'DivArrDelay'):
                        r.add('C02', x <= self.demora_ext, ordinal, col, v)

    # ---- Controles por registro ----
    def fila(self, f, ordinal, huella):
        r = self.r
        g = lambda c: f[I[c]]
        a, b = g('Cancelled'), g('Diverted')
        ctx = contexto(a, b)
        r.add('Q15', a != '' and b != '', ordinal)
        r.add('C01', ctx != 'cancelado_y_desviado', ordinal)
        # Calendario y cobertura
        ds = g('FlightDate')
        if ds not in self.cache_fechas:
            try:
                self.cache_fechas[ds] = date.fromisoformat(ds)
            except ValueError:
                self.cache_fechas[ds] = None
        d = self.cache_fechas[ds]
        if d:
            esperado = (d.year, (d.month - 1) // 3 + 1, d.month, d.day, d.isoweekday())
            real = tuple(num(g(c)) for c in ('Year', 'Quarter', 'Month', 'DayofMonth', 'DayOfWeek'))
            r.add('Q02', real == esperado, ordinal, '', ds)
        else:
            r.add('Q02', False, ordinal, 'FlightDate', ds)
        if self.anio_nom:
            r.add('Q03', d is not None and (d.year, d.month) == (self.anio_nom, self.mes_nom), ordinal, 'FlightDate', ds)
        r.add('Q06', demora_coherente(g('DepDelay'), g('DepDelayMinutes'), g('DepDel15')), ordinal)
        r.add('Q07', demora_coherente(g('ArrDelay'), g('ArrDelayMinutes'), g('ArrDel15')), ordinal)
        if num(b) == 1:
            r.add('Q08', g('ArrDelay') == '' and g('ActualElapsedTime') == '', ordinal)
        if num(a) == 1:
            r.add('Q09', g('CancellationCode') != '', ordinal)
            r.add('C05', g('DepTime') == '' and g('WheelsOff') == '', ordinal, 'DepTime', g('DepTime'))
        if ctx == 'regular':
            r.add('Q12', g('ArrDelay') != '', ordinal)
            r.add('C08', g('DepDelay') != '', ordinal)
        r.add('Q11', f[IDX_SIN_NOMBRE] == '', ordinal, '__sin_nombre_110', f[IDX_SIN_NOMBRE])
        dal = g('DivAirportLandings')
        r.add('C04', num(dal) != 9, ordinal, 'DivAirportLandings', dal)
        # Causas de demora (solo si la llegada tiene ArrDel15=1)
        if num(g('ArrDel15')) == 1:
            causas = [g(c) for c in CAUSAS]
            if all(c != '' for c in causas):
                ad = num(g('ArrDelay'))
                s = sum(num(c) or 0 for c in causas)
                r.add('C09', ad is not None and abs(s - ad) <= 0.5, ordinal, 'suma_causas', str(s))
            else:
                r.add('C09', False, ordinal, 'causas', 'ausentes')
        ae, at, ti, to = (num(g(c)) for c in ('ActualElapsedTime', 'AirTime', 'TaxiIn', 'TaxiOut'))
        if None not in (ae, at, ti, to):
            r.add('C10', abs(ae - (at + ti + to)) <= 0.5, ordinal, 'ActualElapsedTime', g('ActualElapsedTime'))
        dist = num(g('Distance'))
        if dist is not None and at is not None and at > 0:
            r.add('C11', dist / (at / 60) <= self.vel_max, ordinal, 'Distance/AirTime', f'{dist}/{at}')
        r.add('C12', g('OriginAirportID') != g('DestAirportID'), ordinal, 'OriginAirportID', g('OriginAirportID'))
        # Identificación, duplicados exactos y colisiones (dentro del archivo).
        key = tuple(f[i] for i in self.ik)
        completa = all(k != '' for k in key)
        r.add('Q10', completa, ordinal)
        if completa:
            previo = self.claves.get(key)
            if previo is None:
                self.claves[key] = (ordinal, huella)
                r.add('C06', True); r.add('C07', True)
                return ctx
            if isinstance(previo, tuple):                 # segunda aparición de la clave
                previo = {previo[1]: [previo[0], 1]}
                self.claves[key] = previo
                self.claves_repetidas.add(key)
            primer_ordinal_clave = min(v[0] for v in previo.values())
            if huella in previo:                           # mismo contenido que una fila anterior
                previo[huella][1] += 1
                r.add('C06', False, ordinal, 'duplicado_de_ordinal', str(previo[huella][0]))
                r.add('C07', True)
            else:                                          # misma clave, contenido distinto
                previo[huella] = [ordinal, 1]
                r.add('C06', True)
                r.add('C07', False, ordinal, 'colision_con_ordinal', str(primer_ordinal_clave))
        else:
            previo = self.huellas_sin_clave.get(huella)
            if previo is None:
                self.huellas_sin_clave[huella] = [ordinal, 1]
                r.add('C06', True)
            else:
                previo[1] += 1
                r.add('C06', False, ordinal, 'duplicado_de_ordinal', str(previo[0]))
        return ctx

    def resumen_identificacion(self):
        """Distingue grupos de clave repetida, filas involucradas, duplicados exactos y colisiones."""
        grupos = filas = exactos = colisiones = grupos_colision = grupos_exactos = 0
        for key in self.claves_repetidas:
            huellas = self.claves[key]
            n = sum(c for _, c in huellas.values())
            grupos += 1; filas += n
            exc = sum(c - 1 for _, c in huellas.values())
            exactos += exc; grupos_exactos += exc > 0
            colisiones += len(huellas) - 1; grupos_colision += len(huellas) > 1
        sin_clave = list(self.huellas_sin_clave.values())
        return {
            'grupos_clave_repetida': grupos,
            'filas_en_grupos_clave_repetida': filas,
            'grupos_con_duplicado_exacto': grupos_exactos,
            'duplicados_exactos_excedentes': exactos,            # copias idénticas adicionales
            'grupos_con_colision': grupos_colision,
            'colisiones_contenido_distinto': colisiones,          # versiones distintas adicionales
            'filas_clave_incompleta': sum(c for _, c in sin_clave),
            'duplicados_exactos_excedentes_clave_incompleta': sum(c - 1 for _, c in sin_clave),
        }
