"""Genera EDA_descriptivo_Grupo3.ipynb a partir de celdas definidas aquí."""
import nbformat as nbf
import json, sys
from pathlib import Path

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

FINDINGS = json.loads(Path("findings.json").read_text()) if Path("findings.json").exists() else {}
F = lambda k: FINDINGS.get(k, "_(hallazgo pendiente)_")

md(r"""
# Análisis exploratorio y descriptivo: retrasos de vuelos en EE. UU., 2011–2021
**Proyecto Integrador CRISP-DM · Grupo 3 · Rol: Data Analyst descriptivo**

**Fase CRISP-DM:** Data Understanding (Explorar los datos), insumo para Evaluation y Deployment.

**Fuente única:** BTS *Reporting Carrier On-Time Performance (1987–present)*, descargada de TranStats (archivos PREZIP), **enero 2011 a diciembre 2021**: 132 archivos mensuales, **66 794 677 vuelos** tras la limpieza ETL; los 4 pares de registros con la misma clave de vuelo se conservan, porque BTS los cuenta como vuelos distintos, y se marcan con `clave_duplicada = 1` (`clean/year=AAAA/month=M/*.parquet`). Un registro = un vuelo.

Para las secciones de tendencia, estacionalidad, rankings y causas, los vuelos se agregan por **mes × aerolínea × aeropuerto de llegada**, la misma granularidad que publica BTS en *Airline On-Time Statistics and Delay Causes*. En 2011–2017 ese agregado coincide exactamente con el resumen oficial de BTS; desde 2018 el resumen oficial incluye además entre 5 y 10 aerolíneas regionales pequeñas que no están en esta fuente.

**Preguntas de negocio que responde este análisis**
1. ¿Cómo evolucionó la puntualidad entre 2011 y 2021?
2. ¿Hay patrones estacionales en los retrasos?
3. ¿Qué aeropuertos concentran más retrasos?
4. ¿Qué aerolíneas tienen mejor desempeño puntual?
5. ¿Qué causas explican los retrasos? ¿Cuánto pesa el clima?
6. ¿Qué variables se relacionan con el retraso? (insumo para el Data Analyst predictivo)

**Definición clave:** un vuelo es **impuntual** si llega **15 minutos o más** después de su hora programada (definición oficial de BTS). La **puntualidad** se calcula como *(vuelos programados − retrasados − cancelados − desviados) / vuelos programados*, la misma fórmula que usa BTS.

""")


code(r"""
from pathlib import Path
import duckdb, numpy as np, pandas as pd
import matplotlib.pyplot as plt, matplotlib.ticker as mtick
from scipy import stats

# Carpeta donde están los .parquet (ajustar si es necesario)
# Carpeta con la salida del ETL (clean/year=AAAA/month=M/*.parquet); ajustar si es necesario
DATOS = Path("../clean")
VUELOS = f"read_parquet('{(DATOS / '**' / '*.parquet').as_posix()}', hive_partitioning=true)"
GRAF = Path("graficas"); GRAF.mkdir(exist_ok=True)
con = duckdb.connect(); con.execute("SET memory_limit='1500MB'")
sql = lambda q: con.execute(q).df()

# Nombres de aerolínea (lookup L_UNIQUE_CARRIERS de BTS)
NOMBRES = {"9E": "Endeavor Air", "AA": "American Airlines", "AS": "Alaska Airlines", "B6": "JetBlue Airways", "DL": "Delta Air Lines",
  "EV": "ExpressJet", "F9": "Frontier Airlines", "FL": "AirTran Airways", "G4": "Allegiant Air", "HA": "Hawaiian Airlines", "MQ": "Envoy Air",
  "NK": "Spirit Airlines", "OH": "PSA Airlines", "OO": "SkyWest Airlines", "UA": "United Airlines", "US": "US Airways", "VX": "Virgin America",
  "WN": "Southwest Airlines", "YV": "Mesa Airlines", "YX": "Republic Airline", "CO": "Continental Air Lines", "XE": "ExpressJet (XE)"}
con.execute("CREATE TABLE nombres AS SELECT * FROM (VALUES " + ",".join(f"('{k}','{v}')" for k, v in NOMBRES.items()) + ") t(carrier, carrier_name)")

# Agregado mes × aerolínea × aeropuerto de llegada, calculado desde los vuelos (misma definición que BTS)
con.execute(f'''CREATE TABLE agg AS
SELECT make_date(year, month, 1) AS fecha_mes, year, month, v.carrier_code AS carrier, coalesce(n.carrier_name, v.carrier_code) AS carrier_name,
  dest AS airport, any_value(regexp_extract(dest_city_name, '^(.*),', 1)) AS airport_city, any_value(dest_state) AS airport_state,
  count(*) AS arr_flights, coalesce(sum(arr_del15), 0) AS arr_del15, sum(cancelled) AS arr_cancelled, sum(diverted) AS arr_diverted,
  coalesce(sum(arr_delay) FILTER (WHERE arr_del15 = 1), 0) AS arr_delay,
  coalesce(sum(carrier_delay), 0) AS carrier_delay, coalesce(sum(weather_delay), 0) AS weather_delay, coalesce(sum(nas_delay), 0) AS nas_delay,
  coalesce(sum(security_delay), 0) AS security_delay, coalesce(sum(late_aircraft_delay), 0) AS late_aircraft_delay
FROM {VUELOS} v LEFT JOIN nombres n ON n.carrier = v.carrier_code GROUP BY ALL''')
print(con.execute("SELECT count(*) filas_agregado, sum(arr_flights) vuelos FROM agg").fetchall())

# Paleta validada (colorblind-safe, orden fijo) y estilo sobrio
AZUL, NARANJA, AQUA, AMARILLO, MAGENTA, VERDE, VIOLETA, ROJO = "#257de0","#f47230","#00b894","#f2a600","#ee7fac","#008a17","#6a4ce2","#ec4647"
CAT = [AZUL, NARANJA, AQUA, AMARILLO, MAGENTA, VERDE, VIOLETA, ROJO]
GRIS, TXT, TXT2 = "#bdbdbd", "#191919", "#666666"
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 160, "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#cccccc",
    "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2, "axes.grid": True, "grid.color": "#ececec",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False, "text.color": TXT})
def guardar(fig, nombre):
    fig.tight_layout(); fig.savefig(GRAF / f"{nombre}.png", bbox_inches="tight", facecolor="white"); plt.show()
pd.set_option("display.float_format", lambda v: f"{v:,.2f}")
""")

md("## 1. Descripción de los datos")
code(r"""
desc = sql(f'''SELECT count(*) vuelos, min(fl_date) desde, max(fl_date) hasta, count(DISTINCT carrier_code) aerolineas,
  count(DISTINCT origin) aeropuertos_origen, count(DISTINCT dest) aeropuertos_destino, sum(cancelled) cancelados, sum(diverted) desviados FROM {VUELOS}''')
desc2 = sql("SELECT count(*) filas, count(DISTINCT fecha_mes) meses, count(DISTINCT carrier) aerolineas, count(DISTINCT airport) aeropuertos FROM agg")
display(desc.T.rename(columns={0: "Vuelos 2011–2021"})); display(desc2.T.rename(columns={0: "Agregado mes × aerolínea × aeropuerto"}))
""")

md("## 2. Panorama general (KPIs del periodo)")
code(r"""
kpi = sql(f'''SELECT sum(arr_flights)::BIGINT llegadas,
  100*sum(arr_flights-arr_cancelled-arr_diverted-arr_del15)/sum(arr_flights) pct_puntual,
  100*sum(arr_del15)/sum(arr_flights) pct_retrasado, 100*sum(arr_cancelled)/sum(arr_flights) pct_cancelado,
  100*sum(arr_diverted)/sum(arr_flights) pct_desviado, sum(arr_delay)/sum(arr_del15) min_prom_por_retrasado,
  sum(arr_delay)/60/24/365 anios_de_retraso_acumulado FROM agg ''')
kpi.T.rename(columns={0: "2011–2021"})
""")

md("## 3. Tendencia anual")
code(r"""
anual = sql(f'''SELECT year, sum(arr_flights)/1e6 millones_llegadas, count(DISTINCT carrier) aerolineas,
  100*sum(arr_flights-arr_cancelled-arr_diverted-arr_del15)/sum(arr_flights) pct_puntual,
  100*sum(arr_cancelled)/sum(arr_flights) pct_cancelado, sum(arr_delay)/sum(arr_del15) min_prom_por_retrasado
  FROM agg GROUP BY 1 ORDER BY 1''')
display(anual)

fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4))
a1.bar(anual.year, anual.millones_llegadas, color=AZUL, width=0.7)
a1.set_title("Llegadas programadas por año (millones)"); a1.set_xticks(anual.year)
a1.set_ylim(0, 10.5); a1.axvline(2017.5, color=TXT2, ls="--", lw=1); a1.text(2017.4, 10.3, "desde 2018 BTS amplía\nlas aerolíneas reportantes →", fontsize=8, color=TXT2, va="top", ha="right")
a2.plot(anual.year, anual.pct_puntual, color=AZUL, lw=2, marker="o", ms=6)
for x, y in zip(anual.year, anual.pct_puntual): a2.annotate(f"{y:.1f}", (x, y), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8, color=TXT2)
a2.axvspan(2019.5, 2021.5, color="#f2f2f2", zorder=0); a2.text(2019.6, anual.pct_puntual.min(), "COVID-19", fontsize=8, color=TXT2)
a2.set_title("Puntualidad de llegada por año (%)"); a2.set_xticks(anual.year); a2.set_ylim(70, 90)
guardar(fig, "01_tendencia_anual")
""")
code(r"""
# Prueba de tendencia: ¿la puntualidad mejora o empeora con los años? (Spearman, 2011–2019, sin años COVID)
pre = anual[anual.year <= 2019]
rho, p = stats.spearmanr(pre.year, pre.pct_puntual)
print(f"Spearman año vs puntualidad (2011–2019): rho = {rho:.2f}, p = {p:.3f}")
""")

md("## 4. Estacionalidad")
code(r"""
mes = sql(f'''SELECT year, month, 100*sum(arr_del15)/sum(arr_flights) pct_retrasado,
  100*sum(arr_cancelled)/sum(arr_flights) pct_cancelado FROM agg GROUP BY ALL ORDER BY ALL''')
piv = mes.pivot(index="year", columns="month", values="pct_retrasado")
MESES = ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"]
fig, ax = plt.subplots(figsize=(11, 5))
im = ax.imshow(piv.values, cmap="Blues", aspect="auto", vmin=0, vmax=np.nanpercentile(piv.values, 99))
ax.set_xticks(range(12), MESES); ax.set_yticks(range(len(piv.index)), piv.index); ax.grid(False)
for i in range(piv.shape[0]):
    for j in range(12):
        v = piv.values[i, j]; ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=8, color="white" if v > 18 else TXT)
ax.set_title("% de llegadas con 15+ min de retraso, por año y mes")
cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01); cb.outline.set_visible(False)
guardar(fig, "02_estacionalidad_heatmap")

prom_mes = sql(f'''SELECT month, 100*sum(arr_del15)/sum(arr_flights) pct_retrasado, 100*sum(arr_cancelled)/sum(arr_flights) pct_cancelado
  FROM agg WHERE year <= 2019 GROUP BY 1 ORDER BY 1''')
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 3.6))
a1.bar(MESES, prom_mes.pct_retrasado, color=[NARANJA if v >= prom_mes.pct_retrasado.nlargest(3).min() else AZUL for v in prom_mes.pct_retrasado], width=0.7)
a1.set_title("% retrasado por mes (2011–2019)"); a1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
a2.bar(MESES, prom_mes.pct_cancelado, color=[NARANJA if v >= prom_mes.pct_cancelado.nlargest(3).min() else AZUL for v in prom_mes.pct_cancelado], width=0.7)
a2.set_title("% cancelado por mes (2011–2019)"); a2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=1))
guardar(fig, "03_estacionalidad_mensual")
display(prom_mes)
# ¿Las diferencias entre meses son significativas? Kruskal-Wallis sobre % retraso de cada año-mes
grupos = [g.pct_retrasado.values for _, g in mes[mes.year <= 2019].groupby("month")]
H, p = stats.kruskal(*grupos); print(f"Kruskal-Wallis entre meses: H = {H:.1f}, p = {p:.2g}")
""")

md("## 5. Aeropuertos con mayor incidencia de retrasos")
code(r"""
aer = sql(f'''SELECT airport, any_value(airport_city) ciudad, any_value(airport_state) estado, sum(arr_flights) llegadas,
  100*sum(arr_del15)/sum(arr_flights) pct_retrasado, 100*sum(arr_cancelled)/sum(arr_flights) pct_cancelado,
  sum(arr_delay)/sum(arr_del15) min_prom, 100*sum(weather_delay)/sum(arr_delay) pct_min_clima, 100*sum(nas_delay)/sum(arr_delay) pct_min_nas
  FROM agg GROUP BY 1''')
grandes = aer[aer.llegadas >= 500_000].sort_values("pct_retrasado", ascending=False)
top = grandes.head(15).iloc[::-1]
media = 100 * aer.pct_retrasado.mul(aer.llegadas).sum() / aer.llegadas.sum() / 100
fig, ax = plt.subplots(figsize=(9, 5.5))
ax.barh(top.airport + " · " + top.ciudad, top.pct_retrasado, color=AZUL, height=0.65)
ax.axvline(media, color=TXT2, ls="--", lw=1); ax.text(media, len(top) - 0.3, f" media nacional {media:.1f}%", fontsize=8, color=TXT2)
for y, v in enumerate(top.pct_retrasado): ax.text(v + 0.2, y, f"{v:.1f}%", va="center", fontsize=8, color=TXT2)
ax.set_title("Top 15 aeropuertos por % de llegadas retrasadas\n(aeropuertos con 500 mil+ llegadas, 2011–2021)"); ax.grid(axis="y", visible=False)
ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
guardar(fig, "04_ranking_aeropuertos")
display(grandes.head(15)); display(grandes.tail(5))
""")
code(r"""
# ¿Los aeropuertos más grandes se retrasan más? (todos los aeropuertos con 10 mil+ llegadas)
a = aer[aer.llegadas >= 10_000]
rho, p = stats.spearmanr(np.log10(a.llegadas), a.pct_retrasado)
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.scatter(a.llegadas, a.pct_retrasado, s=14, color=AZUL, alpha=0.6, edgecolor="white", linewidth=0.5)
ax.set_xscale("log"); ax.set_xlabel("Llegadas programadas 2011–2021 (escala log)"); ax.set_ylabel("% retrasado")
for code_, dy in [("ATL", 6), ("ORD", 6), ("LAX", 6), ("EWR", 6), ("SFO", 6), ("DEN", -12)]:
    r = a[a.airport == code_].iloc[0]; ax.annotate(code_, (r.llegadas, r.pct_retrasado), xytext=(-6, dy), textcoords="offset points", fontsize=8, color=TXT2, ha="right")
ax.set_title(f"Tamaño del aeropuerto vs % de retraso (Spearman ρ = {rho:.2f}, n = {len(a)})")
guardar(fig, "05_tamano_vs_retraso")
print(f"Spearman log(llegadas) vs % retrasado: rho = {rho:.2f}, p = {p:.2g}, n = {len(a)}")
""")
code(r"""
# Geografía: % de retraso por estado (estados con 100 mil+ llegadas)
est = sql(f'''SELECT airport_state estado, sum(arr_flights) llegadas, 100*sum(arr_del15)/sum(arr_flights) pct_retrasado,
  100*sum(weather_delay)/sum(arr_delay) pct_min_clima FROM agg GROUP BY 1 HAVING sum(arr_flights) >= 100000 ORDER BY 3 DESC''')
display(est.head(8)); display(est.tail(5))
""")

md("## 6. Desempeño de las aerolíneas")
code(r"""
air = sql(f'''SELECT carrier, arg_max(carrier_name, fecha_mes) nombre, min(year) desde, max(year) hasta, sum(arr_flights) llegadas,
  100*sum(arr_flights-arr_cancelled-arr_diverted-arr_del15)/sum(arr_flights) pct_puntual,
  100*sum(arr_cancelled)/sum(arr_flights) pct_cancelado, sum(arr_delay)/sum(arr_del15) min_prom,
  100*sum(carrier_delay)/sum(arr_delay) pct_min_aerolinea FROM agg GROUP BY 1''')
r = air[air.llegadas >= 500_000].sort_values("pct_puntual")
media = 100 * air.eval("pct_puntual*llegadas").sum() / air.llegadas.sum() / 100
fig, ax = plt.subplots(figsize=(9, 5.5))
ax.barh(r.nombre, r.pct_puntual, color=AZUL, height=0.65)
for y, v in enumerate(r.pct_puntual): ax.text(v + 0.2, y, f"{v:.1f}%", va="center", fontsize=8, color=TXT2)
ax.axvline(media, color=TXT2, ls="--", lw=1); ax.text(media, -0.9, f" promedio {media:.1f}%", fontsize=8, color=TXT2)
ax.set_xlim(60, 95); ax.set_title("Puntualidad por aerolínea, 2011–2021\n(aerolíneas con 500 mil+ llegadas)"); ax.grid(axis="y", visible=False)
ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
guardar(fig, "06_ranking_aerolineas")
display(r.sort_values("pct_puntual", ascending=False))
""")
code(r"""
# Evolución de las 5 aerolíneas con más vuelos que reportan todo el periodo
top5 = air[(air.desde == 2011) & (air.hasta == 2021)].nlargest(5, "llegadas").carrier.tolist()
ev = sql(f'''SELECT year, carrier, 100*sum(arr_flights-arr_cancelled-arr_diverted-arr_del15)/sum(arr_flights) pct_puntual
  FROM agg WHERE carrier IN ({",".join(repr(c) for c in top5)}) GROUP BY ALL ORDER BY ALL''')
nombres = dict(zip(air.carrier, air.nombre))
fig, ax = plt.subplots(figsize=(10, 4.5))
for c, col in zip(top5, CAT):
    d = ev[ev.carrier == c]; ax.plot(d.year, d.pct_puntual, color=col, lw=2, marker="o", ms=5, label=f"{c} · {nombres[c].split(' ')[0]}")
ax.set_xticks(range(2011, 2022)); ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax.legend(ncol=5, loc="upper left", bbox_to_anchor=(0, -0.08), fontsize=9)
ax.set_title("Puntualidad anual de las 5 aerolíneas con más vuelos (presentes 2011–2021)")
guardar(fig, "07_evolucion_aerolineas")
display(ev.pivot(index="year", columns="carrier", values="pct_puntual"))
""")

md("## 7. Causas de retraso")
code(r"""
CAUSAS = {"late_aircraft_delay": "Avión que llegó tarde", "carrier_delay": "Aerolínea", "nas_delay": "Sistema aéreo (NAS)",
          "weather_delay": "Clima extremo", "security_delay": "Seguridad"}
COLC = [AZUL, NARANJA, AQUA, AMARILLO, MAGENTA]
cau = sql(f"SELECT year, " + ", ".join(f"sum({k}) {k}" for k in CAUSAS) + f" FROM agg GROUP BY 1 ORDER BY 1").set_index("year")
share = cau.div(cau.sum(axis=1), axis=0) * 100
tot = cau.sum() / cau.sum().sum() * 100
display(tot.rename(index=CAUSAS).to_frame("% de minutos 2011–2021"))
fig, ax = plt.subplots(figsize=(11, 4.8))
left = np.zeros(len(share))
for (k, lab), col in zip(CAUSAS.items(), COLC):
    ax.barh(share.index.astype(str), share[k], left=left, color=col, label=lab, height=0.72, edgecolor="white", linewidth=1.2)
    for y, (l, v) in enumerate(zip(left, share[k])):
        if v > 6: ax.text(l + v / 2, y, f"{v:.0f}%", ha="center", va="center", fontsize=8, color="white" if col in (AZUL,) else TXT)
    left += share[k].values
ax.invert_yaxis(); ax.set_xlim(0, 100); ax.grid(False); ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax.legend(ncol=5, loc="upper left", bbox_to_anchor=(0, -0.06), fontsize=9)
ax.set_title("Composición de los minutos de retraso por causa, por año")
guardar(fig, "08_causas_por_anio")
""")
code(r"""
# Causas por mes: ¿el clima explica los picos de verano e invierno?
cm = sql(f"SELECT month, " + ", ".join(f"sum({k}) {k}" for k in CAUSAS) + f" FROM agg WHERE year<=2019 GROUP BY 1 ORDER BY 1").set_index("month")
cms = cm.div(cm.sum(axis=1), axis=0) * 100
display(cms.rename(columns=CAUSAS).round(1))
# Minutos de retraso por vuelo programado según causa y mes (intensidad, no solo composición)
vol = sql(f"SELECT month, sum(arr_flights) n FROM agg WHERE year<=2019 GROUP BY 1 ORDER BY 1").set_index("month").n
inten = cm.div(vol, axis=0)
fig, ax = plt.subplots(figsize=(10, 4.2))
for (k, lab), col in zip(CAUSAS.items(), COLC):
    if k != "security_delay": ax.plot(MESES, inten[k], color=col, lw=2, marker="o", ms=5, label=lab)
ax.set_ylabel("minutos por vuelo programado"); ax.legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.08), fontsize=9)
ax.set_title("Minutos de retraso por vuelo programado, por causa y mes (2011–2019)")
guardar(fig, "09_causas_por_mes")
""")

md("## 8. Análisis correlacional (nivel aeropuerto × mes)")
code(r"""
am = sql(f'''SELECT airport, fecha_mes, month, sum(arr_flights) llegadas, 100*sum(arr_del15)/sum(arr_flights) pct_retrasado,
  100*sum(arr_cancelled)/sum(arr_flights) pct_cancelado, sum(arr_delay)/nullif(sum(arr_del15),0) min_prom,
  100*sum(weather_delay)/nullif(sum(arr_delay),0) pct_clima, 100*sum(nas_delay)/nullif(sum(arr_delay),0) pct_nas,
  100*sum(carrier_delay)/nullif(sum(arr_delay),0) pct_aerolinea, 100*sum(late_aircraft_delay)/nullif(sum(arr_delay),0) pct_avion_tarde
  FROM agg WHERE year <= 2019 GROUP BY ALL HAVING sum(arr_flights) >= 300''')
vars_ = ["llegadas", "pct_retrasado", "pct_cancelado", "min_prom", "pct_clima", "pct_nas", "pct_aerolinea", "pct_avion_tarde"]
etq = ["Llegadas", "% retrasado", "% cancelado", "Min. prom. retraso", "% min clima", "% min NAS", "% min aerolínea", "% min avión tarde"]
corr = am[vars_].corr(method="spearman")
fig, ax = plt.subplots(figsize=(8, 6.5))
im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1); ax.grid(False)
ax.set_xticks(range(len(etq)), etq, rotation=40, ha="right"); ax.set_yticks(range(len(etq)), etq)
for i in range(len(etq)):
    for j in range(len(etq)):
        v = corr.values[i, j]; ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8, color="white" if abs(v) > 0.55 else TXT)
cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02); cb.outline.set_visible(False)
ax.set_title(f"Correlación de Spearman entre métricas por aeropuerto-mes\n(2011–2019, n = {len(am):,} aeropuerto-meses con 300+ llegadas)")
guardar(fig, "10_matriz_correlacion")
display(corr.round(2))
""")

md("## 9. Análisis a nivel de vuelo (2011–2021)\n\nEstas secciones usan los vuelos individuales (no el agregado) para lo que un resumen mensual no muestra: la distribución del retraso, la hora del día y la relación entre variables operativas. Se excluyen cancelados y desviados, que no tienen retraso de llegada.")
code(r"""
OPER = f"(SELECT * FROM {VUELOS} WHERE cancelled = 0 AND diverted = 0 AND arr_delay IS NOT NULL)"
resumen = sql(f'''SELECT count(*) n, avg(arr_delay) media, median(arr_delay) mediana, stddev(arr_delay) desv_est,
  quantile_cont(arr_delay, 0.25) p25, quantile_cont(arr_delay, 0.75) p75, quantile_cont(arr_delay, 0.90) p90,
  quantile_cont(arr_delay, 0.95) p95, quantile_cont(arr_delay, 0.99) p99, max(arr_delay) "máximo",
  skewness(arr_delay) "asimetría", kurtosis(arr_delay) curtosis, 100*avg((arr_delay < 0)::int) "% adelantados (<0)",
  100*avg((arr_delay >= 15)::int) "% 15+ min" FROM {OPER}''').T
resumen.columns = ["arr_delay (min), 2011–2021"]; display(resumen)
""")
code(r"""
h1 = sql(f"SELECT floor(arr_delay/2)*2 b, count(*) n FROM {OPER} WHERE arr_delay BETWEEN -60 AND 179 GROUP BY 1 ORDER BY 1")
cubre = sql(f"SELECT 100*avg((arr_delay BETWEEN -60 AND 180)::int) p FROM {OPER}").p[0]
h2 = sql(f"SELECT floor(log10(arr_delay)*25)/25 lb, count(*) n FROM {OPER} WHERE arr_delay >= 15 GROUP BY 1 ORDER BY 1")
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4))
a1.bar(h1.b + 1, h1.n, width=2, color=AZUL); a1.axvline(15, color=NARANJA, lw=1.5); a1.text(17, h1.n.max()*0.9, "umbral 15 min", color=TXT2, fontsize=8)
a1.set_title(f"Retraso de llegada, −60 a 180 min ({cubre:.1f}% de los vuelos)"); a1.set_xlabel("minutos")
a1.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v/1e6:.1f} M"))
edges = 10 ** h2.lb
a2.bar(edges, h2.n, width=edges * (10 ** (1/25) - 1), align="edge", color=AZUL); a2.set_xscale("log"); a2.set_yscale("log")
a2.set_title("Vuelos con 15+ min de retraso (escala log-log)"); a2.set_xlabel("minutos")
guardar(fig, "11_distribucion_retraso")
""")
code(r"""
cat_order = ["A tiempo", "Retraso leve (15-59)", "Retraso moderado (60-179)", "Retraso severo (180+)", "Cancelado", "Desviado"]
cat = sql(f"SELECT categoria_retraso, count(*) n FROM {VUELOS} GROUP BY 1").set_index("categoria_retraso").reindex(cat_order).n
display((cat / cat.sum() * 100).round(2).to_frame("% de vuelos 2011–2021"))
""")
code(r"""
# Retraso por aerolínea: percentiles (la media engaña con distribuciones sesgadas); aerolíneas con 1 M+ vuelos
q = sql(f'''SELECT carrier_code c, count(*) n, quantile_cont(arr_delay, 0.10) p10, quantile_cont(arr_delay, 0.25) p25, median(arr_delay) p50,
  quantile_cont(arr_delay, 0.75) p75, quantile_cont(arr_delay, 0.90) p90, avg(arr_delay) media FROM {OPER} GROUP BY 1 HAVING count(*) >= 1000000 ORDER BY p50, p90''')
fig, ax = plt.subplots(figsize=(10, 4.5))
stats_ = [dict(label=r.c, whislo=r.p10, q1=r.p25, med=r.p50, q3=r.p75, whishi=r.p90, fliers=[]) for r in q.itertuples()]
ax.bxp(stats_, showfliers=False, patch_artist=True, medianprops=dict(color=NARANJA, lw=2), boxprops=dict(facecolor="#cce3fd", edgecolor=AZUL),
       whiskerprops=dict(color=AZUL), capprops=dict(color=AZUL))
ax.axhline(15, color=TXT2, ls="--", lw=1); ax.text(0.6, 16, "umbral 15 min", fontsize=8, color=TXT2)
ax.set_ylabel("retraso de llegada (min)"); ax.set_title("Retraso de llegada por aerolínea, 2011–2021 (caja = p25–p75, bigotes = p10–p90)")
guardar(fig, "12_boxplot_aerolineas")
display(q.round(1))
mues = sql(f"SELECT carrier_code c, arr_delay FROM {OPER} USING SAMPLE 3000000 ROWS (reservoir, 7)")
H, p = stats.kruskal(*[g.arr_delay.sample(min(20000, len(g)), random_state=1).values for c, g in mues[mues.c.isin(q.c)].groupby("c")])
print(f"Kruskal-Wallis entre aerolíneas (muestra de hasta 20 mil por aerolínea): H = {H:,.0f}, p = {p:.2g}")
""")
code(r"""
# El retraso se acumula durante el día
blk = sql(f'''SELECT CASE WHEN left(dep_time_blk, 2) < '06' THEN 0 ELSE left(dep_time_blk, 2)::int END hora,
  100*avg((arr_delay >= 15)::int) pct_15, count(*) n FROM {OPER} WHERE dep_time_blk IS NOT NULL GROUP BY 1 ORDER BY 1''')
blk = blk.astype({'hora': int})
fig, ax = plt.subplots(figsize=(10, 3.8))
ax.plot(blk.hora, blk.pct_15, color=AZUL, lw=2, marker="o", ms=5)
ax.set_xticks(blk.hora, ["0–5"] + [str(h) for h in blk.hora[1:]]); ax.set_xlabel("hora programada de salida (local; 0–5 = madrugada)")
ax.yaxis.set_major_locator(mtick.MultipleLocator(5)); ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0)); ax.set_ylim(0, 30)
i = blk.pct_15.idxmax(); ax.annotate(f"máximo {blk.pct_15[i]:.0f}% a las {int(blk.hora[i])}:00", (blk.hora[i], blk.pct_15[i]), xytext=(-120, 0), textcoords="offset points", fontsize=8, color=TXT2, arrowprops=dict(arrowstyle="-", color=TXT2))
ax.set_title("% de vuelos que llegan con 15+ min de retraso, según hora de salida (2011–2021)")
guardar(fig, "13_retraso_por_hora")
display(blk.round(1))
dow = sql(f"SELECT day_of_week, 100*avg((arr_delay >= 15)::int) pct FROM {OPER} GROUP BY 1 ORDER BY 1").set_index("day_of_week").pct
display(dow.rename(index=dict(zip(range(1, 8), ["Lun","Mar","Mié","Jue","Vie","Sáb","Dom"]))).round(1).to_frame("% 15+ min"))
""")
code(r"""
# Relación entre variables operativas y el retraso de llegada (muestra aleatoria de 400 mil vuelos)
m = sql(f"SELECT arr_delay, dep_delay, taxi_out, distance FROM {OPER} USING SAMPLE 400000 ROWS (reservoir, 42)")
pares = {"dep_delay": "Retraso de salida", "taxi_out": "Taxi-out (min)", "distance": "Distancia (millas)"}
res = []
for k, lab in pares.items():
    x = m[[k, "arr_delay"]].dropna()
    res.append({"variable": lab, "pearson_r": stats.pearsonr(x[k], x.arr_delay)[0], "spearman_rho": stats.spearmanr(x[k], x.arr_delay)[0], "n": len(x)})
display(pd.DataFrame(res).round(3))
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.5))
x = m[(m.dep_delay.between(-30, 240)) & (m.arr_delay.between(-60, 240))]
a1.hexbin(x.dep_delay, x.arr_delay, gridsize=60, bins="log", cmap="Blues", mincnt=1)
a1.plot([-30, 240], [-30, 240], color=NARANJA, lw=1, ls="--"); a1.text(150, 200, "y = x", color=TXT2, fontsize=8)
a1.set_xlabel("retraso de salida (min)"); a1.set_ylabel("retraso de llegada (min)"); a1.grid(False); a1.set_title("Salida vs llegada (muestra 400 mil)")
t = m.dropna(subset=["taxi_out"]).assign(tb=lambda q: pd.cut(q.taxi_out, [0, 10, 15, 20, 25, 30, 40, 60, 200], right=False))
tt = t.groupby("tb", observed=True).arr_delay.apply(lambda v: 100*(v >= 15).mean())
a2.bar([str(i) for i in tt.index], tt.values, color=AZUL, width=0.7); a2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
a2.set_xlabel("minutos de taxi-out"); a2.set_title("% retrasado 15+ min según taxi-out"); a2.tick_params(axis="x", rotation=30)
guardar(fig, "14_relaciones_operativas")
display(tt.round(1).to_frame("% 15+ min"))
""")

md("## 10. Hallazgos")
md(F("hallazgos"))
md("## 11. Conclusiones y recomendaciones")
md(F("conclusiones"))
md("## 12. Limitaciones")
md(F("limitaciones"))

nb = nbf.v4.new_notebook(); nb.cells = cells
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
nbf.write(nb, "EDA_descriptivo_Grupo3.ipynb")
print("ok", len(cells))
