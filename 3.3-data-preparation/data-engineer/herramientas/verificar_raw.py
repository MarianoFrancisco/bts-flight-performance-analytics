"""Validación EXHAUSTIVA de integridad RAW: SHA-256 de los 132 CSV contra el manifiesto (solo lectura).
La ruta de los CSV sale de config (rutas.raw_csv / BTS_RAW_CSV). Las cargas habituales comparan solo el tamaño;
`ejecutar.py cargar-todo --verificar-raw` compara además el SHA-256 de los periodos que carga."""
import hashlib, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
BASE = Path(__file__).resolve().parents[1]
man = json.loads((BASE / 'manifiestos' / 'manifiesto_raw_132.json').read_text(encoding='utf-8'))
sys.path.insert(0, str(BASE / 'src'))
from bts_etl.config import cargar_todo
raw = Path(cargar_todo()[2]['raw_csv']).resolve()
def sha(a):
    h = hashlib.sha256()
    with open(raw / a['archivo'], 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return a['archivo'], h.hexdigest() == a['sha256']
with ThreadPoolExecutor(4) as ex:
    res = list(ex.map(sha, man['archivos']))
ok = sum(1 for _, v in res if v)
print(json.dumps({'archivos': len(res), 'sha256_iguales_al_manifiesto': ok, 'distintos': [a for a, v in res if not v]}))
sys.exit(0 if ok == len(res) else 1)
