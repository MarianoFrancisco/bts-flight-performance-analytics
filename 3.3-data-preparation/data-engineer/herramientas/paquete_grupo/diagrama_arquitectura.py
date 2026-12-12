"""Diagrama de la arquitectura implementada de Data Engineering (SVG). Refleja los módulos y esquemas reales:
src/bts_etl (extracción, staging), sql/ddl y sql/transformacion (capas en PostgreSQL), exportar.py (salidas).
Uso: python -I herramientas/paquete_grupo/diagrama_arquitectura.py <salida.svg>"""
import sys
from pathlib import Path

W, H = 1800, 980
out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">',
       '<defs><marker id="f" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
       '<path d="M0,0 L10,4 L0,8 z" fill="#595959"/></marker></defs>',
       '<rect width="100%" height="100%" fill="#FFFFFF"/>',
       '<text x="40" y="44" font-size="26" font-weight="600" fill="#1F3864">Arquitectura de Data Engineering — Grupo 3 (BTS On-Time, 2011–2021)</text>']


def caja(x, y, w, h, titulo, lineas=(), color='#DEEBF7', borde='#2F5597', tam=16):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{color}" stroke="{borde}" stroke-width="1.5"/>')
    out.append(f'<text x="{x + w / 2}" y="{y + 26}" font-size="{tam}" font-weight="600" text-anchor="middle" fill="#1F1F1F">{titulo}</text>')
    for i, l in enumerate(lineas):
        out.append(f'<text x="{x + w / 2}" y="{y + 48 + i * 18}" font-size="12.5" text-anchor="middle" fill="#262626">{l}</text>')


def flecha(x1, y1, x2, y2, texto=''):
    out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#595959" stroke-width="1.8" marker-end="url(#f)"/>')
    if texto:
        out.append(f'<text x="{(x1 + x2) / 2}" y="{(y1 + y2) / 2 - 7}" font-size="11.5" text-anchor="middle" fill="#404040">{texto}</text>')


# Columna 1: fuente y RAW
caja(30, 100, 250, 120, 'Fuente BTS TranStats', ['Reporting Carrier On-Time', '132 CSV mensuales (28 GiB)', '66.794.677 registros, 109 campos'], '#FFF2CC', '#BF9000')
caja(30, 270, 250, 100, 'RAW (solo lectura)', ['SHA-256 antes y después', 'sin modificaciones'], '#FFF2CC', '#BF9000')
caja(30, 420, 250, 100, 'Inventario y procedencia', ['manifiesto_raw_132', 'bytes, cabecera, líneas, SHA-256'], '#FFF2CC', '#BF9000')
caja(30, 570, 250, 120, 'Referencias externas', ['20 catálogos BTS (Lookup Tables,', 'Master Coordinate), calendario', 'federal, zonas IANA, NOAA (piloto)'], '#FFF2CC', '#BF9000')
flecha(155, 220, 155, 270); flecha(155, 370, 155, 420)
# Columna 2: Python
caja(330, 100, 270, 150, 'Extracción y validación', ['Python 3.13, lotes por mes', 'tipificación sin pérdida', 'Q01–Q15 (DA) y C01–C12 (DE)', 'hallazgos y rechazos separados'], '#E2F0D9', '#548235')
caja(330, 300, 270, 130, 'Staging en archivos', ['CSV.gz por periodo + _EXITO.json', 'línea original y huella de fila', 'leídos = staging + 0 rechazos'], '#E2F0D9', '#548235')
flecha(280, 160, 330, 160); flecha(465, 250, 465, 300)
# Columna 3: PostgreSQL en Docker
out.append('<rect x="650" y="80" width="690" height="760" rx="14" fill="#F7F9FC" stroke="#1F3864" stroke-width="2.2" stroke-dasharray="8 5"/>')
out.append('<text x="995" y="108" font-size="15" font-weight="600" text-anchor="middle" fill="#1F3864">PostgreSQL 17.4 en Docker (Docker Compose, WSL2) · 127.0.0.1:5433 · volumen bts_pgdata</text>')
caja(680, 130, 300, 100, 'staging.vuelos', ['COPY, una transacción por mes', 'particionado por periodo'])
caja(1010, 130, 300, 100, 'Identidad global', ['copias exactas y claves repetidas', 'entre los 132 archivos'])
caja(680, 270, 630, 120, 'curado.vuelo (capa curada común)', ['Reglas RD01–RD14 · poblaciones B / R / S · motivos de exclusión',
     'variables derivadas · calendario y festivos · horas UTC con zona IANA · catálogos',
     'ninguna fila eliminada: 66.794.677 registros'], '#DEEBF7', '#2F5597', 17)
caja(680, 430, 300, 110, 'Dimensiones (dw.dim_*)', ['9 dimensiones, SCD2 en aerolínea', 'y aeropuerto, miembro desconocido'])
caja(1010, 430, 300, 110, 'Hechos (dw.fact_*)', ['fact_vuelos (RANGE por vuelo_id)', 'fact_desvio_aterrizaje'])
caja(680, 580, 300, 100, 'Agregados (dw.agg_*)', ['4 mensuales con sumas aditivas', 'y 1 de medianas (K11)'])
caja(1010, 580, 300, 100, 'Vistas de consumo (publica)', ['KPIs K01–K22, vistas descriptiva', 'y predictiva, roles de dimensión'])
caja(680, 720, 630, 90, 'Control y calidad (control.*, calidad.*)', ['ejecuciones, cargas, huellas de dependencias, controles globales CG01–CG20, marcador de instancia'], '#FBE5D6', '#C55A11')
flecha(600, 365, 680, 185, 'COPY'); flecha(980, 180, 1010, 180); flecha(1160, 230, 1100, 270); flecha(830, 230, 830, 270)
flecha(280, 630, 680, 340, 'referencias')
flecha(830, 390, 830, 430); flecha(1160, 390, 1160, 430); flecha(980, 485, 1010, 485)
flecha(1160, 540, 830, 580); flecha(830, 680, 1010, 640)
# Columna 4: exportaciones
caja(1390, 130, 380, 110, 'Dataset descriptivo', ['Parquet anio/mes, 132 archivos', '66.794.677 filas · 101 columnas'], '#EDE7F6', '#5B4B8A')
caja(1390, 270, 380, 110, 'Dataset predictivo', ['Parquet anio, 132 archivos', '66.794.677 filas · 68 columnas'], '#EDE7F6', '#5B4B8A')
caja(1390, 410, 380, 130, 'Modelo dimensional exportado', ['fact_vuelos (132 Parquet), desvíos,', '9 dimensiones, 5 agregados, KPIs', 'Parquet y CSV.gz (23 objetos BI)'], '#EDE7F6', '#5B4B8A')
caja(1390, 570, 380, 90, 'Manifiestos', ['SHA-256, filas, huellas de dependencias'], '#EDE7F6', '#5B4B8A')
flecha(1310, 320, 1390, 185); flecha(1310, 330, 1390, 325); flecha(1310, 485, 1390, 475); flecha(1310, 630, 1390, 500)
# Fila inferior: consumidores
y0 = 700
for i, (t, l) in enumerate([('Data Analyst descriptivo', 'EDA y tendencias'), ('Data Analyst predictivo', 'modelos sobre R'),
                            ('BI Analyst', 'tablero (Looker Studio)')]):
    caja(1390, y0 + i * 88, 380, 74, t, [l], '#F2F2F2', '#7F7F7F', 15)
flecha(1580, 660, 1580, 700)
out.append('<text x="40" y="950" font-size="13" fill="#404040">Una sola base central y una sola capa curada: el dataset descriptivo, el predictivo y el modelo dimensional son estructuras de consumo de la misma información, con la misma versión de datos y reglas.</text>')
out.append('</svg>')
Path(sys.argv[1]).write_text('\n'.join(out), encoding='utf-8')
print('ok')
