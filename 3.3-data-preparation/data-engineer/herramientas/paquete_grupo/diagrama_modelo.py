"""Diagrama del modelo dimensional implementado (SVG). Las tablas y relaciones salen del catálogo real de PostgreSQL
(FK de dw.*). Uso: python -I herramientas/paquete_grupo/diagrama_modelo.py <salida.svg>"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from bts_etl.config import cargar_todo
from bts_etl.bd import consultar

cfg, _, _ = cargar_todo()
pg = cfg['postgres']
fks = consultar(pg, """SELECT c.conrelid::regclass::text, a.attname, c.confrelid::regclass::text
  FROM pg_constraint c JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
  WHERE c.contype = 'f' AND c.connamespace = 'dw'::regnamespace AND NOT EXISTS (SELECT 1 FROM pg_inherits i WHERE i.inhrelid = c.conrelid)
  ORDER BY 1, 2""")
filas = {t: int(n) for t, n in consultar(pg, """SELECT 'dw.' || c.relname, c.reltuples::bigint FROM pg_class c
  WHERE c.relnamespace = 'dw'::regnamespace AND c.relkind IN ('r','p') AND NOT c.relispartition""")}
# Conteos EXACTOS de los agregados desde el manifiesto de la exportación BI (no estimaciones del catálogo)
import json
man = json.loads((Path(__file__).resolve().parents[2] / 'salidas' / 'bi' / '_manifiesto.json').read_text(encoding='utf-8'))
filas = {a['objeto']: a['filas'] for a in man['archivos']}

W, H = 1700, 1080
cajas = {  # tabla: (x, y, ancho, color, subtítulo)
    'dw.fact_vuelos': (690, 400, 320, '#F4B183', 'Grano: operación reportada · 66.794.677 filas · PK vuelo_id'),
    'dw.fact_desvio_aterrizaje': (690, 800, 320, '#F8CBAD', 'Grano: vuelo × secuencia 1–3 · 165.854 filas'),
    'dw.dim_fecha': (80, 80, 260, '#9DC3E6', 'AAAAMMDD · festivos · ISO'),
    'dw.dim_aerolinea': (420, 80, 260, '#9DC3E6', 'SCD2 por tramo (DOT_ID + código)'),
    'dw.dim_aeropuerto': (760, 80, 260, '#9DC3E6', 'SCD2 por AirportSeqID · 3 roles'),
    'dw.dim_ruta': (1100, 80, 260, '#9DC3E6', 'Par dirigido de AirportID'),
    'dw.dim_bloque_horario': (80, 400, 260, '#BDD7EE', 'L_DEPARRBLK · roles salida/llegada'),
    'dw.dim_estado_vuelo': (80, 560, 260, '#BDD7EE', 'Estado + motivo de cancelación'),
    'dw.dim_grupo_retraso': (1360, 400, 260, '#BDD7EE', 'Grupos BTS de 15 min · -99 no evaluable'),
    'dw.dim_grupo_distancia': (1360, 560, 260, '#BDD7EE', 'Grupos de 250 millas'),
    'dw.dim_lote_carga': (1360, 720, 260, '#BDD7EE', 'Archivo mensual · SHA-256 · versión'),
}
aggs = ['dw.agg_ruta_mensual', 'dw.agg_distribucion_mensual', 'dw.agg_causas_mensual', 'dw.agg_mediana', 'dw.agg_segmentos_mensual']
alto = 74


def centro(t):
    x, y, w, *_ = cajas[t]
    return x + w / 2, y + alto / 2


out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">',
       '<rect width="100%" height="100%" fill="#FFFFFF"/>',
       '<text x="40" y="40" font-size="24" font-weight="600" fill="#1F3864">Modelo dimensional implementado (esquema dw, PostgreSQL 17.4)</text>']
# relaciones (FK reales); una línea por par de tablas con la lista de columnas
pares = {}
for origen, col, destino in fks:
    if origen in cajas and destino in cajas:
        pares.setdefault((origen, destino), []).append(col)
for (o, d), cols in pares.items():
    x1, y1 = centro(o); x2, y2 = centro(d)
    out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#7F7F7F" stroke-width="1.6"/>')
    mx, my = (x1 * 0.3 + x2 * 0.7), (y1 * 0.3 + y2 * 0.7) + 14
    etiqueta = ', '.join(c.replace('_key', '') for c in cols)
    out.append(f'<text x="{mx}" y="{my - 4}" font-size="11" fill="#404040" text-anchor="middle">{etiqueta} (N:1)</text>')
for t, (x, y, w, color, sub) in cajas.items():
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{alto}" rx="8" fill="{color}" stroke="#2F5597" stroke-width="1.5"/>')
    out.append(f'<text x="{x + w / 2}" y="{y + 30}" font-size="17" font-weight="600" text-anchor="middle" fill="#1F1F1F">{t[3:]}</text>')
    out.append(f'<text x="{x + w / 2}" y="{y + 54}" font-size="11.5" text-anchor="middle" fill="#262626">{sub}</text>')
# bloque de agregados
ax, ay = 80, 900
out.append(f'<rect x="{ax}" y="{ay}" width="540" height="150" rx="8" fill="#E2F0D9" stroke="#548235" stroke-width="1.5"/>')
out.append(f'<text x="{ax + 16}" y="{ay + 28}" font-size="16" font-weight="600" fill="#1F1F1F">Agregados (construidos desde fact_vuelos)</text>')
for i, a in enumerate(aggs):
    out.append(f'<text x="{ax + 20}" y="{ay + 54 + i * 19}" font-size="13" fill="#262626">{a[3:]}: {filas.get(a, 0):,} filas</text>'.replace(',', '.'))
out.append(f'<text x="{1050}" y="{1040}" font-size="12" fill="#404040">Líneas: claves foráneas reales (N:1 hacia la dimensión). Miembro desconocido: -1 (-98 en dim_grupo_retraso).</text>')
out.append('</svg>')
Path(sys.argv[1]).write_text('\n'.join(out), encoding='utf-8')
print('relaciones', len(pares), 'fk', len(fks))
