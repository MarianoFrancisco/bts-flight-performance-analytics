"""
00 - Descarga de BTS On-Time Reporting Carrier On-Time Performance (2011-2021).

Baja los 132 zips mensuales del enlace oficial de TranStats (PREZIP) a
<datos>/bts_on_time_2011_2021/. Salta los meses ya descargados cuyo zip abre bien,
descarga a un .part y lo renombra al terminar, así una interrupción no deja zips
corruptos. Son ~3,1 GB; el servidor de BTS suele dar 0,3-1 MB/s.

Uso:
    python scripts/00_download_bts.py [--desde 2011] [--hasta 2021]
"""
from __future__ import annotations

import argparse
import sys
import time
import urllib.request
import zipfile

from config import RAW_DIR

URL = "https://transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{y}_{m}.zip"


def zip_ok(path) -> bool:
    try:
        with zipfile.ZipFile(path) as z:
            return len(z.namelist()) > 0
    except (zipfile.BadZipFile, OSError):
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", type=int, default=2011)
    ap.add_argument("--hasta", type=int, default=2021)
    args = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    fallos = []
    for y in range(args.desde, args.hasta + 1):
        for m in range(1, 13):
            url = URL.format(y=y, m=m)
            dst = RAW_DIR / url.rsplit("/", 1)[1]
            if dst.exists() and zip_ok(dst):
                continue
            part = dst.with_suffix(".zip.part")
            t = time.time()
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=120) as r, part.open("wb") as fh:
                    while chunk := r.read(1 << 20):
                        fh.write(chunk)
            except OSError as e:
                print(f"{y}-{m:02d}: ERROR {e}", file=sys.stderr, flush=True)
                fallos.append((y, m))
                continue
            if not zip_ok(part):
                print(f"{y}-{m:02d}: zip inválido", file=sys.stderr, flush=True)
                fallos.append((y, m))
                continue
            part.replace(dst)
            mb = dst.stat().st_size / 1e6
            print(f"{y}-{m:02d}: {mb:5.1f} MB en {time.time() - t:4.0f}s", flush=True)

    if fallos:
        print(f"Fallaron {len(fallos)} meses; volver a correr el script para reintentarlos.", file=sys.stderr)
        return 1
    print(f"Listo: zips en {RAW_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
