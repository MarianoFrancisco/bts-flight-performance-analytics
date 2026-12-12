# Análisis exploratorio de datos — sección del documento CRISP-DM (Grupo 3)

**Autor:** Arturo Monterroso, Data Analyst descriptivo · 10 de diciembre de 2026

## 2.3 Exploración de los datos

Esta sección corresponde a la tarea *Explorar los datos* de la fase **Data Understanding** de CRISP-DM y fue elaborada por el rol de **Data Analyst descriptivo**. Su objetivo es describir el comportamiento de la puntualidad de los vuelos comerciales en Estados Unidos entre 2011 y 2021, e identificar patrones, tendencias y relaciones que respondan a las preguntas de negocio y orienten las fases de modelado y despliegue.

### 2.3.1 Preguntas de negocio

1. ¿Cómo evolucionó la puntualidad entre 2011 y 2021?
2. ¿Existen patrones estacionales en los retrasos y cancelaciones?
3. ¿Qué aeropuertos presentan mayor incidencia de retrasos?
4. ¿Qué aerolíneas presentan mejor desempeño puntual?
5. ¿Qué causas explican los retrasos y cuál es el impacto del clima?
6. ¿Qué variables se asocian con el retraso de llegada?

### 2.3.2 Fuente y unidad de análisis

El análisis usa una **fuente única**: el conjunto *Reporting Carrier On-Time Performance (1987–present)* del Bureau of Transportation Statistics (BTS), el dataset base indicado en la consigna.

| Atributo | Valor |
| --- | --- |
| Origen | TranStats, archivos mensuales prezipeados (PREZIP) |
| Fecha de descarga | 10 de diciembre de 2026 |
| Periodo | Enero 2011 a diciembre 2021 (132 archivos mensuales) |
| Granularidad | Un registro por vuelo |
| Registros de la extracción del EDA | 66.794.677 vuelos: 65.347.026 con llegada, 353 regulares sin dato de llegada, 1.291.832 cancelados y 155.479 desviados (13 figuran como cancelados y desviados a la vez) |
| Cobertura | 23 aerolíneas y 396 aeropuertos de destino |

La limpieza ETL no encontró filas corruptas. Cuatro pares de registros comparten la misma clave de vuelo (fecha, aerolínea, número de vuelo, ruta y hora programada), por un desvío con vuelo de reposición o un cambio de avión; se conservan porque BTS los cuenta como vuelos distintos, y se marcan con la columna clave\_duplicada = 1. Otros 353 vuelos no tienen dato de llegada sin estar cancelados ni desviados; se marcan con sin\_dato\_llegada = 1 y quedan fuera de las distribuciones de retraso. Para analizar tendencias, estacionalidad, rankings y causas, los vuelos se agregaron por **mes × aerolínea × aeropuerto de llegada** (178.016 combinaciones), la misma granularidad que publica BTS en *Airline On-Time Statistics and Delay Causes*. Como validación, ese agregado se comparó con la descarga oficial de ese resumen: en 2011–2017 coincide exactamente en vuelos y retrasos. Desde 2018 el resumen oficial incluye además entre 5 y 10 aerolíneas regionales pequeñas que no reportan en esta fuente (ver 2.3.11).

### 2.3.3 Definiciones y métodos

- **Vuelo impuntual:** llega 15 minutos o más después de su hora programada (definición oficial de BTS, variable `arr_del15`).
- **Puntualidad:** (vuelos programados − retrasados − cancelados − desviados) / vuelos programados, la misma fórmula que publica BTS.
- **Estadística descriptiva:** media, mediana, desviación estándar, percentiles, asimetría y curtosis.
- **Análisis correlacional:** coeficiente de Spearman (ρ), preferido sobre Pearson por la fuerte asimetría de los datos; Pearson (r) se reporta como complemento.
- **Pruebas de hipótesis:** Kruskal-Wallis para comparar meses y aerolíneas sin suponer normalidad; nivel de significancia α = 0.05.
- Las pruebas de tendencia y estacionalidad usan 2011–2019, para que los años de la pandemia de COVID-19 no las distorsionen.
- **Herramientas:** Python 3 con DuckDB, pandas, SciPy y Matplotlib, en un notebook de Jupyter reproducible (`EDA_descriptivo_Grupo3.ipynb`). DuckDB consulta los 66,8 millones de vuelos directamente desde los archivos Parquet, sin cargarlos en memoria.

### 2.3.4 Estadística descriptiva

Entre 2011 y 2021 se programaron **66,8 millones de vuelos**, con una puntualidad del **80,1 %**. Uno de cada cinco vuelos llegó con 15 minutos o más de retraso, fue cancelado o fue desviado.

| Indicador (2011–2021) | Valor |
| --- | --- |
| Vuelos programados | 66.794.677 |
| Puntualidad (K07; K03 sobre R: 81,83 %) | 80,05 % |
| Vuelos con 15+ min de retraso | 17,78 % |
| Vuelos cancelados | 1,93 % |
| Vuelos desviados | 0,23 % |
| Retraso promedio por vuelo retrasado | 61,1 min |
| Aerolíneas / aeropuertos de destino | 23 / 396 |

La distribución del retraso de llegada se calculó sobre los 65.347.026 vuelos que no fueron cancelados ni desviados (extracción del EDA; R del contrato: 65.347.021).

| Estadístico del retraso de llegada (2011–2021) | Valor |
| --- | --- |
| Media | 4,1 min |
| Mediana | −5 min |
| Desviación estándar | 42,7 min |
| Percentiles 25 / 75 / 90 / 95 / 99 | −14 / 7 / 34 / 66 / 171 min |
| Máximo | 3.864 min |
| Asimetría / curtosis | 8,49 / 160,7 |
| Vuelos que llegaron antes de lo programado | 62,5 % |

La distribución es fuertemente asimétrica a la derecha (Figura 1). La mediana negativa indica que el vuelo típico llega antes de lo programado; una minoría de retrasos muy largos eleva la media. Por eso este análisis describe el retraso con mediana y percentiles y no solo con la media. Por categoría, el 80,1 % de los vuelos llegó a tiempo, el 12,2 % con retraso leve (15–59 min), el 4,7 % con retraso moderado (60–179 min) y el 0,9 % con retraso severo (180 min o más); el 1,9 % fue cancelado y el 0,2 % desviado.

**Figura 1**

*Distribución del retraso de llegada, 2011–2021*

![Distribución del retraso de llegada, 2011–2021](../graficas/11_distribucion_retraso.png)

*Nota.* Izquierda: vuelos con retraso entre −60 y 180 min (99,1 % del total), en millones de vuelos; la línea marca el umbral de 15 min. Derecha: solo vuelos retrasados, en escala logarítmica en ambos ejes. Elaboración propia con datos de BTS (2011–2021).

La Figura 2 compara la distribución por aerolínea, para las 15 con un millón de vuelos o más. Las medianas van de −10 min (Endeavor Air) a −3 min (Frontier), y la dispersión es mayor en JetBlue, ExpressJet y Frontier, con percentiles 90 de 53, 50 y 47 min. Las diferencias entre aerolíneas son estadísticamente significativas (Kruskal-Wallis, p < 0,001).

**Figura 2**

*Retraso de llegada por aerolínea, 2011–2021*

![Retraso de llegada por aerolínea, 2011–2021](../graficas/12_boxplot_aerolineas.png)

*Nota.* La caja abarca del percentil 25 al 75, la línea interior es la mediana y los bigotes van del percentil 10 al 90. Solo aerolíneas con un millón de vuelos o más. Elaboración propia con datos de BTS (2011–2021).

### 2.3.5 Tendencia anual y estacionalidad

La puntualidad no mostró una tendencia de mejora en la década. Entre 2011 y 2019 osciló entre 76,3 % (2014) y 81,9 % (2012), sin una relación estadísticamente significativa con el año (Spearman ρ = −0,10, p = 0,80). El máximo de 84,6 % en 2020 coincide con la caída del tráfico por la pandemia: 4,7 millones de vuelos frente a 7,4 millones en 2019, con 6,0 % de cancelaciones.

El volumen salta de 5,7 millones de vuelos en 2017 a 7,2 millones en 2018. Ese salto se debe a un cambio de cobertura y no a un aumento de tráfico: desde 2018 reportan más aerolíneas, que en esta fuente pasan de 12 a 18. Por eso las comparaciones entre años usan porcentajes y no volúmenes.

Aunque la frecuencia de retrasos se mantuvo estable, su **severidad aumentó**: un vuelo retrasado acumuló en promedio 55,6 min en 2011 y 69,0 min en 2019, un 24 % más.

**Figura 3**

*Vuelos programados y puntualidad por año, 2011–2021*

![Vuelos programados y puntualidad por año](../graficas/01_tendencia_anual.png)

*Nota.* La línea punteada marca la ampliación de las aerolíneas reportantes en 2018; la banda gris, el periodo de COVID-19. Elaboración propia con datos de BTS (2011–2021).

Los retrasos siguen un patrón estacional que se repite cada año (Figura 4) y las diferencias entre meses son significativas (Kruskal-Wallis, H = 58,0, p < 0,001). Los meses con más retrasos son **junio (22,5 %), julio (21,9 %) y diciembre (20,8 %)**, que coinciden con las vacaciones de verano y de fin de año. Los más puntuales son septiembre (14,8 %), noviembre (14,9 %) y octubre (15,4 %).

**Figura 4**

*Porcentaje de vuelos con 15+ min de retraso, por año y mes*

![Mapa de calor de retrasos por año y mes](../graficas/02_estacionalidad_heatmap.png)

*Nota.* Un tono más oscuro indica un mayor porcentaje de retrasos. Elaboración propia con datos de BTS (2011–2021).

Las cancelaciones siguen otro calendario (Figura 5): se concentran en **enero (2,92 %) y febrero (2,89 %)**, 3,6 veces más que en noviembre (0,80 %), lo que apunta a las tormentas invernales.

**Figura 5**

*Porcentaje de vuelos retrasados y cancelados por mes, 2011–2019*

![Retrasos y cancelaciones por mes](../graficas/03_estacionalidad_mensual.png)

*Nota.* En naranja, los tres meses con el valor más alto de cada indicador. Elaboración propia con datos de BTS (2011–2019).

### 2.3.6 Aeropuertos y geografía

Para que el azar no favorezca a aeropuertos con pocos vuelos, el ranking considera solo los que tuvieron 500.000 llegadas o más en el periodo. Los retrasos se concentran en el noreste del país y en San Francisco (Figura 6).

| Aeropuerto | Llegadas 2011–2021 | % con 15+ min de retraso | % cancelado | % de minutos por NAS |
| --- | --- | --- | --- | --- |
| EWR Newark, NJ | 1.246.098 | 25,5 % | 3,4 % | 48,5 % |
| SFO San Francisco, CA | 1.696.268 | 24,2 % | 2,1 % | 44,7 % |
| LGA Nueva York, NY | 1.205.878 | 22,4 % | 3,7 % | 44,4 % |
| JFK Nueva York, NY | 1.094.119 | 20,5 % | 2,2 % | 36,3 % |
| BOS Boston, MA | 1.262.753 | 20,4 % | 2,3 % | 29,7 % |

En estos aeropuertos, el sistema aéreo nacional (NAS: control de tráfico, congestión y clima no extremo) explica entre el 30 % y el 48 % de los minutos de retraso, frente al 23 % del promedio nacional. Su problema es la **congestión del espacio aéreo** más que la operación de una aerolínea. Los aeropuertos grandes más puntuales son Honolulu (12,6 %), Salt Lake City (12,7 %), Minneapolis (14,1 %), Detroit (14,3 %) y Atlanta (14,5 %).

**Figura 6**

*Los 15 aeropuertos con mayor porcentaje de llegadas retrasadas, 2011–2021*

![Ranking de aeropuertos por retraso](../graficas/04_ranking_aeropuertos.png)

*Nota.* Solo aeropuertos con 500.000 llegadas o más. La línea punteada marca la media nacional (17,8 %). Elaboración propia con datos de BTS (2011–2021).

El tamaño del aeropuerto casi no se relaciona con su tasa de retraso (Figura 7): Spearman ρ = 0,15 (p = 0,017, n = 249 aeropuertos con 10.000+ llegadas). Atlanta, el aeropuerto con más llegadas del país (4,0 millones), está entre los más puntuales. Por estado, los peores son Nueva Jersey (25,4 %) y Nueva York (21,1 %), y los mejores Hawái (11,5 %) y Utah (12,8 %).

**Figura 7**

*Tamaño del aeropuerto frente a porcentaje de retraso, 2011–2021*

![Tamaño del aeropuerto frente a retraso](../graficas/05_tamano_vs_retraso.png)

*Nota.* Cada punto es un aeropuerto con 10.000 llegadas o más; el eje horizontal está en escala logarítmica. Elaboración propia con datos de BTS (2011–2021).

### 2.3.7 Desempeño de las aerolíneas

Entre las aerolíneas con 500.000 vuelos o más hay **16 puntos porcentuales** de diferencia de puntualidad (Figura 8). Las más puntuales son Hawaiian Airlines (90,4 %), Delta Air Lines (85,4 %) y Alaska Airlines (84,5 %). Las menos puntuales son JetBlue Airways (74,5 %), ExpressJet (75,4 %) y Frontier Airlines (75,7 %). Hawaiian también tiene la menor tasa de cancelación (0,47 %) y el menor retraso promedio por vuelo retrasado (42,9 min).

**Figura 8**

*Puntualidad por aerolínea, 2011–2021*

![Puntualidad por aerolínea](../graficas/06_ranking_aerolineas.png)

*Nota.* Solo aerolíneas con 500.000 vuelos o más. Algunas no operaron todo el periodo: AirTran (2011–2014), US Airways (2011–2015), Spirit (2015–2021), Republic y PSA (2018–2021). La línea punteada marca el promedio (80,1 %). Elaboración propia con datos de BTS (2011–2021).

El ranking es estable en el tiempo. Entre las cinco aerolíneas con más vuelos que reportaron los 11 años (Southwest, Delta, American, SkyWest y United), **Delta fue la más puntual todos los años**, con valores entre 82,3 % y 87,9 % (Figura 9). Southwest fue la más volátil: bajó a 73,0 % en 2014 y a 75,8 % en 2021.

**Figura 9**

*Puntualidad anual de las cinco aerolíneas con más vuelos, 2011–2021*

![Puntualidad anual de las cinco aerolíneas más grandes](../graficas/07_evolucion_aerolineas.png)

*Nota.* Se incluyen solo aerolíneas presentes en los 11 años. Elaboración propia con datos de BTS (2011–2021).

### 2.3.8 Causas de retraso

BTS clasifica los minutos de retraso en cinco causas. Entre 2011 y 2021, la principal fue el **avión que llegó tarde de su vuelo anterior (39,5 %)**, seguida de la aerolínea (32,2 %), el sistema aéreo nacional, NAS (23,2 %), el clima extremo (5,0 %) y la seguridad (0,16 %). Cerca del 72 % de los minutos depende de la operación de las aerolíneas (las dos primeras causas). La composición fue estable hasta 2019; en 2020 y 2021 la causa "aerolínea" pasó al primer lugar, con 42 % y 41 % (Figura 10).

**Figura 10**

*Composición de los minutos de retraso por causa, por año*

![Composición de los minutos de retraso por causa](../graficas/08_causas_por_anio.png)

*Nota.* Los minutos por causa los reporta cada aerolínea y BTS los prorratea cuando un vuelo tiene varias causas. Elaboración propia con datos de BTS (2011–2021).

Los picos de junio, julio y diciembre se explican sobre todo por el aumento de los retrasos por avión tardío y por la aerolínea, no por el clima (Figura 11). En junio, el avión tardío genera 6,2 minutos de retraso por cada vuelo programado, frente a 3,3 en septiembre. El clima extremo se mantiene por debajo de 0,8 min en todos los meses.

**Figura 11**

*Minutos de retraso por vuelo programado, por causa y mes, 2011–2019*

![Minutos de retraso por causa y mes](../graficas/09_causas_por_mes.png)

*Nota.* Se omite la causa "seguridad" por ser menor a 0,02 min por vuelo. Elaboración propia con datos de BTS (2011–2019).

El análisis a nivel de vuelo confirma este **efecto dominó** (Figura 12). La proporción de vuelos retrasados crece a lo largo del día: es del 9 % en los vuelos de madrugada y de las 6:00, y llega al 25,4 % en los que salen entre las 18:00 y las 19:00, casi el triple. Cada demora se hereda en los vuelos siguientes del mismo avión. Por día de la semana, jueves (19,9 %) y viernes (19,7 %) son los peores, y el sábado (15,8 %) el mejor.

**Figura 12**

*Porcentaje de vuelos con 15+ min de retraso según la hora programada de salida, 2011–2021*

![Retraso según hora de salida](../graficas/13_retraso_por_hora.png)

*Nota.* El punto "0–5" agrupa las salidas entre las 00:01 y las 05:59. Horas locales del aeropuerto de origen. Elaboración propia con datos de BTS (2011–2021).

### 2.3.9 Análisis correlacional

Se calculó la correlación de Spearman entre ocho métricas, a nivel aeropuerto × mes, para 2011–2019 (n = 16.073 aeropuerto-meses con 300 llegadas o más; Figura 13). Ninguna relación es fuerte; las más relevantes son estas:

| Par de variables | ρ | Interpretación |
| --- | --- | --- |
| % retrasado – % cancelado | 0,49 | Los meses malos son malos en todo: retrasos y cancelaciones aumentan juntos |
| % min por clima – retraso promedio | 0,32 | El clima se asocia más con retrasos *largos*… |
| % min por clima – % cancelado | 0,30 | …y con cancelaciones… |
| % min por clima – % retrasado | 0,23 | …que con la *frecuencia* de retrasos |
| % min por aerolínea – % retrasado | −0,31 | Donde los retrasos son frecuentes, la causa es sistémica (NAS, propagación) más que de la aerolínea |
| Llegadas – % retrasado | −0,03 | El volumen mensual del aeropuerto no se asocia con la tasa de retraso |

**Figura 13**

*Matriz de correlación de Spearman entre métricas por aeropuerto-mes, 2011–2019*

![Matriz de correlación de Spearman](../graficas/10_matriz_correlacion.png)

*Nota.* Rojo indica correlación positiva y azul, negativa. Elaboración propia con datos de BTS (2011–2019).

A nivel de vuelo (muestra aleatoria de 400.000 vuelos de 2011–2021), el **retraso de salida predice casi por completo el de llegada**: Pearson r = 0,95, Spearman ρ = 0,65 (Figura 14). La diferencia entre ambos coeficientes indica que la relación es muy estrecha en los retrasos grandes, mientras que en los pequeños el tiempo de vuelo compensa o agrega minutos. El tiempo de rodaje en origen (*taxi-out*) tiene una asociación débil (ρ = 0,25), pero decisiva en los extremos: con 60 min o más de rodaje, el 98 % de los vuelos llega tarde. La distancia no se relaciona con el retraso (r = −0,02).

**Figura 14**

*Retraso de salida frente a retraso de llegada, y porcentaje de vuelos retrasados según el tiempo de taxi-out, 2011–2021*

![Retraso de salida frente a llegada y taxi-out](../graficas/14_relaciones_operativas.png)

*Nota.* Izquierda: densidad de vuelos (escala logarítmica) con la línea y = x como referencia. Derecha: porcentaje de vuelos con 15+ min de retraso por intervalo de taxi-out. Muestra aleatoria de 400.000 vuelos. Elaboración propia con datos de BTS (2011–2021).

### 2.3.10 Hallazgos y conclusiones

| Pregunta de negocio | Respuesta del análisis |
| --- | --- |
| 1. Evolución de la puntualidad | Estable alrededor del 80 %, sin tendencia significativa entre 2011 y 2019; la severidad de los retrasos aumentó 24 % |
| 2. Estacionalidad | Retrasos máximos en junio, julio y diciembre; cancelaciones máximas en enero y febrero |
| 3. Aeropuertos con más retrasos | Newark, San Francisco, LaGuardia, JFK y Boston, por congestión del espacio aéreo; el tamaño no lo explica |
| 4. Aerolíneas más puntuales | Hawaiian, Delta y Alaska; 16 puntos entre la mejor y la peor, y Delta líder de las grandes los 11 años |
| 5. Causas e impacto del clima | El 40 % de los minutos se debe a la propagación desde vuelos anteriores; el clima extremo explica el 5 %, aunque se asocia con los retrasos más largos y las cancelaciones |
| 6. Variables asociadas al retraso | Hora de salida, mes, día de la semana, aerolínea y aeropuerto; el retraso de salida y el taxi-out se asocian con la llegada, pero solo se conocen después del despegue |

**Conclusiones y recomendaciones**

1. **El retraso es principalmente un problema de propagación.** La causa principal es el avión que llega tarde de su vuelo anterior, y la tasa de retraso casi se triplica entre la mañana y la noche. Se recomienda a las aerolíneas ampliar los márgenes de tiempo entre rotaciones de la tarde y programar en la mañana los vuelos críticos o con conexiones.
2. **Los peores aeropuertos lo son por congestión estructural.** En el corredor de Nueva York y en San Francisco, casi la mitad del retraso proviene del sistema aéreo. Conviene tratarlos como un riesgo fijo en la planificación de rutas y conexiones; su mejora depende de la capacidad del espacio aéreo y no solo de las aerolíneas.
3. **La estacionalidad es predecible.** Se recomienda reforzar tripulaciones y aviones de reserva en verano y diciembre por los retrasos, y en enero y febrero por las cancelaciones.
4. **La aerolínea marca una diferencia estable.** El ranking de puntualidad se mantiene año tras año, por lo que es un KPI confiable para el dashboard.
5. **Para el dashboard (fase de Despliegue)**, se recomienda mostrar juntas la frecuencia (puntualidad) y la severidad (minutos por vuelo retrasado), porque la segunda empeoró mientras la primera se mantuvo, y usar la mediana y los percentiles en lugar de solo el promedio.
6. **Para el modelado predictivo (fase de Modelado)**, las variables con señal son hora programada, mes, día de la semana, aerolínea y aeropuerto. Para predecir antes del despegue deben excluirse `dep_delay` y `taxi_out`, porque solo se conocen después; incluirlas sería una fuga de información.

### 2.3.11 Limitaciones

- **Cobertura de aerolíneas.** La fuente incluye solo las aerolíneas que reportan directamente su desempeño. En 2011–2017 coincide exactamente con el resumen oficial de BTS; desde 2018 el resumen oficial incluye además entre 5 y 10 aerolíneas regionales pequeñas (Horizon, Air Wisconsin, Compass, GoJet, entre otras), que suman entre 5 % y 8 % de los vuelos de esos años.
- **Cambio de cobertura en 2018.** Las aerolíneas reportantes pasaron de 12 en 2017 a 18 en 2018. Los volúmenes antes y después de 2018 no son comparables, por lo que se usaron porcentajes.
- **Pandemia de COVID-19.** 2020 y 2021 son años atípicos y se excluyeron de las pruebas de tendencia y estacionalidad.
- **Causas autoreportadas.** Cada aerolínea asigna la causa del retraso y BTS prorratea los minutos. Parte del clima no extremo se registra como NAS, por lo que el 5 % atribuido al clima subestima su impacto total.
- **Correlación no implica causalidad.** Las relaciones descritas son asociaciones, sin control de variables confusoras.
- **Zona horaria.** Las horas están en hora local de cada aeropuerto.

### Referencias

Bureau of Transportation Statistics. (2026a). *Airline on-time statistics and delay causes* \[Conjunto de datos\]. U.S. Department of Transportation. https://www.transtats.bts.gov/OT\_Delay/OT\_DelayCause1.asp

Bureau of Transportation Statistics. (2026b). *Reporting carrier on-time performance (1987–present)* \[Conjunto de datos\]. U.S. Department of Transportation. https://www.transtats.bts.gov/DL\_SelectFields.aspx?gnoyr\_VQ=FGJ&QO\_fu146\_anzr=b0-gvzr

Bureau of Transportation Statistics. (s. f.). *Understanding the reporting of causes of flight delays and cancellations*. U.S. Department of Transportation. https://www.bts.gov/topics/airlines-and-airports/understanding-reporting-causes-flight-delays-and-cancellations

Chapman, P., Clinton, J., Kerber, R., Khabaza, T., Reinartz, T., Shearer, C., & Wirth, R. (2000). *CRISP-DM 1.0: Step-by-step data mining guide*. SPSS.

Han, J., Kamber, M., & Pei, J. (2022). *Data mining: Concepts and techniques* (4.ª ed.). Morgan Kaufmann.

Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. *Computing in Science & Engineering, 9*(3), 90–95. https://doi.org/10.1109/MCSE.2007.55

Larose, D. T., & Larose, C. D. (2019). *Discovering knowledge in data: An introduction to data mining* (3.ª ed.). Wiley.

Virtanen, P., Gommers, R., Oliphant, T. E., Haberland, M., Reddy, T., Cournapeau, D., Burovski, E., Peterson, P., Weckesser, W., Bright, J., van der Walt, S. J., Brett, M., Wilson, J., Millman, K. J., Mayorov, N., Nelson, A. R. J., Jones, E., Kern, R., Larson, E., … SciPy 1.0 Contributors. (2020). SciPy 1.0: Fundamental algorithms for scientific computing in Python. *Nature Methods, 17*(3), 261–272. https://doi.org/10.1038/s41592-019-0686-2
