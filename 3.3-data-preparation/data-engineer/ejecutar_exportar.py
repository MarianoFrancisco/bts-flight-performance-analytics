r"""Lanzador del exportador (usar con el entorno del proyecto: .venv\Scripts\python -I ejecutar_exportar.py ...)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from bts_etl.exportar import main
sys.exit(main())
