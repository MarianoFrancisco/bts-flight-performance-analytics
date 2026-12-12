"""Extracción secuencial de un CSV mensual, con memoria acotada y ordinal por registro.

- Valida la cabecera contra el contrato (110 campos, mismos nombres y orden).
- Entrega (ordinal, fila) con ordinal = número de registro CSV después de la cabecera (1..n),
  la misma referencia que usa el Data Administrator (`Fxxx:n`).
- No carga el archivo completo: el lector CSV avanza fila a fila; el consumidor agrupa en lotes.
"""
import csv

from .esquema import CABECERA_ESPERADA


class ErrorEstructura(Exception):
    """Fallo a nivel de archivo (cabecera distinta, codificación o CSV ilegible)."""


def validar_cabecera(cabecera):
    if cabecera == CABECERA_ESPERADA:
        return
    faltan = [c for c in CABECERA_ESPERADA if c and c not in cabecera]
    sobran = [c for c in cabecera if c and c not in CABECERA_ESPERADA]
    raise ErrorEstructura(f'Cabecera distinta del contrato: {len(cabecera)} campos '
                          f'(esperados {len(CABECERA_ESPERADA)}); faltan={faltan[:10]} sobran={sobran[:10]}; '
                          f'orden_distinto={not faltan and not sobran}')


def leer_registros(ruta, codificacion='utf-8-sig', delimitador=','):
    """Generador de (ordinal, fila). Lanza ErrorEstructura ante fallos de archivo."""
    try:
        with open(ruta, newline='', encoding=codificacion) as f:
            lector = csv.reader(f, delimiter=delimitador, strict=True)
            try:
                cabecera = next(lector)
            except StopIteration:
                raise ErrorEstructura('Archivo vacío: no hay cabecera')
            validar_cabecera(cabecera)
            ordinal = 0
            try:
                for fila in lector:
                    ordinal += 1
                    yield ordinal, fila
            except csv.Error as e:
                raise ErrorEstructura(f'CSV ilegible después del registro {ordinal}: {e}') from e
    except UnicodeDecodeError as e:
        raise ErrorEstructura(f'Codificación inválida ({codificacion}): {e}') from e


def en_lotes(iterable, tamanio):
    lote = []
    for x in iterable:
        lote.append(x)
        if len(lote) >= tamanio:
            yield lote
            lote = []
    if lote:
        yield lote
