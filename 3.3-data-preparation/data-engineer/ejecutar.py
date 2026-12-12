"""Lanzador: python -I ejecutar.py <staging|estado|cargar|sql-staging> [...]
(-I aísla el intérprete de PYTHONPATH y del directorio actual; este archivo añade src/ explícitamente)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from bts_etl.cli import main  # noqa: E402

sys.exit(main())
