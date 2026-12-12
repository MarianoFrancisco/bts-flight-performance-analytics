"""Proyección de consumo optimizada (estructura ADICIONAL; no modifica los datasets definitivos).
Reescribe un Parquet quitando solo columnas exactamente derivables de otras y usando codificaciones más compactas
(DELTA para vuelo_id y las marcas de tiempo, zstd nivel 9). Cada archivo se verifica: mismas filas, mismo orden y valores
idénticos en todas las columnas conservadas, y la columna quitada se reconstruye igual desde vuelo_id.
Uso (con .venv): python -I proyeccion_consumo.py <entrada.parquet> <salida.parquet>   (o importar proyectar)"""
import sys
from pathlib import Path
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

# registro_ordinal = vuelo_id - periodo * 10^7 (identidad del ETL); se reconstruye con vuelo_id % 10000000
QUITAR = {'registro_ordinal'}


def proyectar(entrada, salida):
    t = pq.read_table(entrada)
    rec = pc.cast(pc.subtract(t.column('vuelo_id'), pc.multiply(pc.cast(t.column('periodo'), pa.int64()), 10_000_000)), pa.int32())
    if not pc.all(pc.equal(rec, t.column('registro_ordinal'))).as_py() or t.column('registro_ordinal').null_count:
        raise SystemExit(f'{entrada}: registro_ordinal no es derivable de vuelo_id; no se proyecta')
    p = t.drop_columns([c for c in t.column_names if c in QUITAR])
    delta = ['vuelo_id'] + [f.name for f in p.schema if pa.types.is_timestamp(f.type)]
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(salida) + '.tmp')
    pq.write_table(p, tmp, compression='zstd', compression_level=9, row_group_size=256_000,
                   use_dictionary=[f.name for f in p.schema if f.name not in delta],
                   column_encoding={c: 'DELTA_BINARY_PACKED' for c in delta})
    r = pq.read_table(tmp)
    if r.num_rows != t.num_rows or r.schema != p.schema or not r.equals(p):
        tmp.unlink(); raise SystemExit(f'{entrada}: la proyección no es idéntica')
    tmp.replace(salida)
    return t.num_rows, Path(entrada).stat().st_size, Path(salida).stat().st_size


if __name__ == '__main__':
    print(proyectar(sys.argv[1], sys.argv[2]))
