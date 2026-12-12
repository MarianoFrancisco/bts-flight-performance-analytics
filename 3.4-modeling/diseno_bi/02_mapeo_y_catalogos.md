# Mapeo BTS, catálogos Get Lookup Table y conservación histórica

## 1. Mapeo de los campos originales de BTS hacia el modelo

El mapeo completo de los **109 campos** del [diccionario definitivo](../../3.2-data-understanding/diccionario/diccionario_datos_definitivo.csv) está en [mapeo_bts_dimensional.csv](mapeo_bts_dimensional.csv). Para cada campo indica la tabla y el campo destino, la transformación, el catálogo que lo resuelve y la decisión.

| Decisión | Campos | Detalle |
| --- | --- | --- |
| incluido | 87 | Pasa a un hecho o a una dimensión, como medida, atributo, clave o degenerada |
| derivado | 6 | Div1–Div3 Airport / AirportID. Se obtienen de `dim_aeropuerto` por la versión del aeropuerto de desvío y solo se usan para contrastar la carga |
| excluido | 16 | Div4* y Div5*. Están vacíos en los 132 meses y quedan excluidos según la versión 1.1 del Data Administrator. Se conservan en staging |

La columna física sin nombre del CSV de BTS también se excluye, por la misma regla del Data Administrator.

Correspondencia por categoría de BTS:

| Categoría BTS | Destino |
| --- | --- |
| Time Period | `dim_fecha` (+ `fact_vuelos.fecha_key`) |
| Airline | `dim_aerolinea` (+ `numero_vuelo`, `matricula` como degeneradas) |
| Origin and Destination | `dim_aeropuerto` en dos roles; `dim_ruta` |
| Departure / Arrival Performance | Medidas de `fact_vuelos`; `dim_bloque_horario`; `dim_grupo_retraso` |
| Cancellations and Diversions | `dim_estado_vuelo`; banderas y medidas de `fact_vuelos` |
| Flight Summaries | `duracion_*`, `tiempo_aire`, `distancia`; `dim_grupo_distancia` |
| Cause of Delay | Cinco medidas de causa, `causas_evaluables`, `retraso_total_causas`, `causa_principal` |
| Gate Return Information | `hora_primera_salida`, `es_retorno_puerta`, `tiempo_retorno_puerta_*` |
| Diverted Airport Information | Medidas `desvio_*` en `fact_vuelos`; `fact_desvio_aterrizaje` (Div1–Div3 como filas) |

Hay tres decisiones de mapeo que vale la pena señalar:

1. **Versión de aeropuerto.** BTS publica `OriginAirportSeqID` y `DestAirportSeqID` en cada vuelo, así que la versión vigente del aeropuerto se resuelve con **unión exacta**, sin buscar por rango de fechas. El ETL verifica que FlightDate esté dentro de la vigencia de esa versión.
2. **Div1–Div3 pasan de columnas a filas** en `fact_desvio_aterrizaje`. Así se puede contar aterrizajes por aeropuerto de desvío sin columnas repetidas.
3. **Las medidas de causa no usan `COALESCE`.** Un nulo sigue siendo nulo, como exige el contrato.

## 2. Catálogos Get Lookup Table que se utilizarán

Los catálogos oficiales se descargaron con [descargar_catalogos.py](../../../2-bi-analyst/scripts/descargar_catalogos.py) el 11/12/2026 y están en [catalogos/raw](catalogos/raw). Cada archivo tiene URL, número de filas y SHA-256 en el [manifiesto](catalogos/raw/manifiesto_catalogos.json).

[filtrar_catalogos_grupo3.py](../../../2-bi-analyst/scripts/filtrar_catalogos_grupo3.py) los reduce a las aerolíneas y aeropuertos presentes en 2011–2021 y deja el resultado en [catalogos/grupo3](catalogos/grupo3). El inventario completo está en [catalogos_lookup.csv](catalogos_lookup.csv).

| Catálogo | Dimensión destino | Filas raw | Filas Grupo 3 |
| --- | --- | --- | --- |
| L_AIRPORT_ID | dim_aeropuerto.airport_id, dim_ruta | 6.923 | 397 |
| L_AIRPORT_SEQ_ID | dim_aeropuerto.airport_seq_id | 20.303 | 1.243 |
| L_AIRPORT | dim_aeropuerto.codigo_aeropuerto | 6.947 | 396 |
| L_CITY_MARKET_ID | dim_aeropuerto.city_market_id | 6.189 | 370 |
| Master Coordinate (T_MASTER_CORD) | dim_aeropuerto: latitud, longitud, vigencias, estado | 20.303 | 1.243 |
| L_AIRLINE_ID | dim_aerolinea.dot_id_aerolinea | 1.781 | 28 |
| L_UNIQUE_CARRIERS | dim_aerolinea.codigo_aerolinea, nombre_actual | 1.781 | 23 |
| L_CARRIER_HISTORY | dim_aerolinea (tramos SCD2) | 2.078 | 30 |
| L_STATE_ABR_AVIATION, L_STATE_FIPS, L_WORLD_AREA_CODES | dim_aeropuerto (geografía) | 67 / 74 / 333 | completos |
| L_CANCELLATION | dim_estado_vuelo | 4 | completo |
| L_DEPARRBLK | dim_bloque_horario | 19 | completo |
| L_ONTIME_DELAY_GROUPS | dim_grupo_retraso | 15 | completo |
| L_DISTANCE_GROUP_250 | dim_grupo_distancia | 11 | completo |
| L_DIVERSIONS | interpretación de DivAirportLandings | 7 | completo |
| L_MONTHS, L_WEEKDAYS, L_QUARTERS, L_YESNO_RESP | dim_fecha y etiquetas | 12 / 8 / 4 / 2 | completos |

Notas sobre el filtrado:

- **De dónde salen los códigos.** Vienen del agregado del Data Analyst descriptivo: 23 aerolíneas y 396 aeropuertos de llegada. Todos se encontraron en los catálogos, según el [informe de filtrado](catalogos/grupo3/informe_filtrado.json).
  - Un aeropuerto que solo haya aparecido como origen no estaría en ese agregado. Por eso **los catálogos raw son la referencia para la carga**, y el ETL debe resolver contra ellos.
- **Código reutilizado XWA.** Antes de 2019-10 era Granite Point NDB, y desde entonces es Williston Basin International. El filtro trae ambos `airport_id`; el vuelo resuelve el correcto por su `AirportSeqID`.
- **Codificación.** Algunos catálogos raw vienen en Windows-1252. Los de `grupo3` se normalizan a UTF-8.
- **Fuera de alcance.** Las tablas de calendario y de festivos no son catálogos de BTS. Salen de las [reglas de festivos](../../3.3-data-preparation/contratos/reglas_calendario_festivos.csv) del Data Administrator.

## 3. Conservación histórica de aerolíneas y aeropuertos

### Aerolíneas: SCD tipo 2 por tramo de operador

**El código de aerolínea no identifica a una sola empresa a lo largo del tiempo.** Dentro de 2011–2021, L_CARRIER_HISTORY muestra estos casos:

| Código | Tramos en 2011–2021 |
| --- | --- |
| EV | Atlantic Southeast (–2011) → ExpressJet Inc. (2012–2019) → ExpressJet LLC (2019–2021) → ExpressJet d/b/a aha! (2021–) |
| 9E | Pinnacle Airlines (–2013) → Endeavor Air (2013–) |
| MQ | American Eagle (–2014) → Envoy Air (2014–) |
| OH | Comair (–2012) → PSA Airlines (2015–) |
| YX | Republic Airlines (2009–2016) → Republic Airline (2017–) |
| XE | ExpressJet Inc. (2006–2011); en 2024 el código pasa a JSX, fuera del período |

Requerimientos:

1. **La clave natural es `dot_id_aerolinea` + `codigo_aerolinea`.** Cada tramo de L_CARRIER_HISTORY genera una versión con `fecha_inicio_vigencia` y `fecha_fin_vigencia`.
   - L_CARRIER_HISTORY solo publica años, por lo que la vigencia es anual. Cuando dos tramos coinciden en un año de transición, el ETL resuelve la versión por `DOT_ID_Reporting_Airline`, que BTS informa en cada vuelo. Así no hay solapes.
2. **`nombre_aerolinea` muestra el nombre del tramo y `nombre_actual` el más reciente.** El dashboard usa por defecto el código con `nombre_actual` para que las series no se corten. En el detalle se muestra el nombre histórico.
3. **Las fusiones no reescriben la historia.** CO→UA (2012), US→AA (2015), FL→WN (2014) y VX→AS (2018) se mantienen como aerolíneas separadas. El atributo tipo 1 `grupo_corporativo_actual` permite ver la serie consolidada cuando se pida de forma explícita.

### Aeropuertos: SCD tipo 2 por `AirportSeqID`

**BTS crea un `AirportSeqID` nuevo cuando cambia un atributo del aeropuerto**, por ejemplo coordenadas, nombre o mercado. La tabla Master Coordinate trae sus fechas de inicio y fin.

- En el período, **381 de los 397 aeropuertos tienen más de una versión**.
- ATL tiene cinco versiones entre 2003 y 2025, con ajustes de coordenadas en 2011, 2012 y 2017.

Requerimientos:

1. **`dim_aeropuerto` tiene una fila por `airport_seq_id`.** Lleva `fecha_inicio_vigencia` y `fecha_fin_vigencia` (de AIRPORT_START_DATE y AIRPORT_THRU_DATE), además de `es_vigente`.
2. **El hecho guarda la versión del día del vuelo** mediante unión exacta por SeqID. Un nombre o un estado históricos no se sobrescriben.
3. **El análisis y los mapas agrupan por `airport_id` estable** y usan atributos tipo 1 de la versión vigente: `nombre_actual`, `lat_long` y `etiqueta_aeropuerto`. Así un aeropuerto aparece una sola vez en el mapa aunque el período abarque varias versiones.
4. **Nunca se une por `codigo_aeropuerto`**, porque es reutilizable (caso XWA).
5. **Los aeropuertos cerrados o reemplazados conservan su versión.** No se borran de la dimensión.

Las vigencias de Master Coordinate cambian el primer día de un mes. Por eso el grano mensual de los agregados no parte una versión dentro de un mes.
