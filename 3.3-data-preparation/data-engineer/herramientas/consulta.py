"""Consulta SQL de solo lectura contra la base del proyecto (diagnóstico): python -I herramientas/consulta.py "SELECT ..." """
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from bts_etl.config import cargar_todo
from bts_etl.bd import consultar
cfg, _, _ = cargar_todo()
for fila in consultar(cfg['postgres'], sys.argv[1]):
    print(' | '.join(fila))
