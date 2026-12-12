# Datasets incluidos

Todos los datasets salen de la misma capa curada del ETL, con la misma versión de datos y de reglas (contrato DA 1.1), así que sus cifras concilian entre sí. Lo que cambia es la forma: cada uno responde a un uso distinto, por eso no los unimos en una sola tabla. La columna `vuelo_id` (periodo × 10⁷ + ordinal del CSV) identifica la misma operación en el dataset descriptivo, en el predictivo y en `fact_vuelos`, de modo que se pueden cruzar cuando haga falta.

| Dataset | Grano | Filas | Archivos | Columnas | Diccionario |
|---|---|---|---|---|---|
| `datos/descriptivo` | Operación reportada | 66.794.677 | 132 Parquet (anio/mes) | 101 | `diccionarios/descriptivo.csv` |
| `datos/predictivo` | Operación reportada | 66.794.677 | 132 Parquet (anio) | 68 | `diccionarios/predictivo.csv` |
| `hechos/fact_vuelos` | Operación reportada | 66.794.677 | 132 Parquet (anio) | 66 | `diccionarios/modelo_dimensional_fact_vuelos.csv` |
| `hechos/fact_desvio_aterrizaje` | Vuelo × aterrizaje de desvío (1–3) | 165.854 | Parquet + CSV.gz | 9 | `diccionarios/modelo_dimensional_fact_desvio_aterrizaje.csv` |
| Dimensiones, agregados e indicadores | Ver `modelo_dimensional.md` | Ver `manifiestos/inventario.csv` | Parquet + CSV.gz | — | `diccionarios/modelo_dimensional_*.csv` |

Los tres datasets de detalle tienen las 66.794.677 filas porque conservan todas las operaciones, incluidas las que quedan fuera de las poblaciones analíticas. Cada fila trae sus banderas y la lista `motivos_exclusion`, así que el filtro lo aplica quien analiza según su objetivo (ver `poblaciones_e_indicadores.md`). Los nombres de las banderas cambian según la estructura:

| Bandera | Capa curada y `fact_vuelos` | Descriptivo | Predictivo |
|---|---|---|---|
| Población B | `elegible_b` | `elegible_b` | `elegible_B` |
| Población R | `elegible_r` | `elegible_r` | `elegible_R` |
| Población S (aceptada para validación técnica, rev. 1.2) | `elegible_s` | `elegible_s_propuesta_bi` | No incluida |
| Motivos de exclusión | `motivos_exclusion` (lista de textos) | `motivos_exclusion` | `motivos_exclusion` |
| Horario programado completo | — | — | `horario_programado_completo` |

## Descriptivo

Contiene los 51 campos de `mapeo_descriptivo.csv` con sus nombres de consumo (`fl_date`, `carrier_code`, `arr_delay_minutes`…), el nombre de la aerolínea (`carrier_name`, de L_UNIQUE_CARRIERS) y las variables derivadas comunes: estado del vuelo, categoría y severidad del retraso, retraso total, puntualidad, causas evaluables y causa principal, calendario ISO, festivos, ruta dirigida, velocidad implícita, duraciones analíticas (`*_an`) y horas normalizadas a UTC. Sirve para estudiar el comportamiento histórico por aerolínea, aeropuerto, ruta y periodo. Volumen, cancelaciones y desvíos se analizan sobre `elegible_b`; la puntualidad de llegada, sobre `elegible_r`.

## Predictivo

Trae las 48 columnas de `columnas_seleccionadas.csv` con su nombre BTS (`ArrDel15` tal como lo publica BTS, horas HHMM como entero), las banderas `elegible_B`, `elegible_R`, `motivos_exclusion`, `horario_programado_completo` y variables genéricas (`semana_iso`, `trimestre`, `es_dia_festivo`, `hora_salida_programada` = dep_hour, `hora_llegada_programada` = arr_hour). Conserva cancelados, desviados, matrícula y todo 2011–2021, incluido 2020, porque las variables de congestión y de rotación de aeronaves se calculan sobre todos los vuelos programados antes de filtrar.

La columna `uso_en_modelo` del diccionario indica el papel de cada campo según la especificación del análisis predictivo: predictor directo (Month, DayofMonth, DayOfWeek, Reporting_Airline, Origin, Dest, CRSElapsedTime, Distance), base para derivar características (FlightDate, Tail_Number, CRSDepTime, CRSArrTime), filtro (Year, Cancelled, Diverted), objetivo (ArrDel15) y **excluida por fuga de información** (horas y demoras reales, rodaje, tiempos de vuelo, causas, código de cancelación y retornos a puerta). Esas columnas están porque el resto del equipo las usa, pero se conocen después de la salida y no deben entrar como predictores. La población del modelo es `elegible_R` y `horario_programado_completo` (65.347.019 filas). La partición temporal acordada por el analista (entrenamiento 2011–2018, validación 2019, prueba 2021 y robustez 2020), el muestreo y la construcción de características le corresponden a él; el dataset no trae nada de eso precalculado.

Que una columna esté en el dataset no significa que pueda usarse como predictor. Además de las 20 marcadas como fuga, `elegible_R`, `motivos_exclusion`, `estado_vuelo` y `clave_duplicada` se calculan con el resultado del vuelo (si se canceló, se desvió o llegó con datos completos), y `Cancelled` y `Diverted` son el propio resultado: sirven para seleccionar retrospectivamente la población histórica, pero no se conocen antes del vuelo y no deben entrar al modelo. `vuelo_id`, `periodo` y `registro_ordinal` son de trazabilidad. En cambio, el calendario, `hora_salida_programada`, `hora_llegada_programada`, `crs_elapsed_time_an` y las horas programadas en UTC se conocen al publicar el horario.

### Tipos de datos

Los minutos, las millas, los indicadores 0/1 y los componentes de la fecha vienen como enteros `int16`. BTS los publica como decimales que en realidad son enteros (control Q13), y se convirtieron sin pérdida y conservando los nulos. `columnas_seleccionadas.csv` pedía `int8` en 9 columnas (Quarter, Month, DayofMonth, DayOfWeek, DepDel15, ArrDel15, Cancelled, Diverted y DistanceGroup) y `float` en 17 (DepDelay, DepDelayMinutes, TaxiOut, TaxiIn, ArrDelay, ArrDelayMinutes, CRSElapsedTime, ActualElapsedTime, AirTime, Distance, las cinco causas, TotalAddGTime y LongestAddGTime). Los valores son los mismos; si el código del consumidor necesita esos tipos, se convierten al leer. Con pyarrow, la conversión mantiene los nulos y falla si algún valor no cabe en el tipo menor, así que no puede truncar datos en silencio:

```python
import pyarrow as pa, pyarrow.dataset as ds
INT8 = {"Quarter", "Month", "DayofMonth", "DayOfWeek", "DepDel15", "ArrDel15", "Cancelled", "Diverted", "DistanceGroup"}
FLOAT = {"DepDelay", "DepDelayMinutes", "TaxiOut", "TaxiIn", "ArrDelay", "ArrDelayMinutes", "CRSElapsedTime", "ActualElapsedTime", "AirTime", "Distance",
         "CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay", "TotalAddGTime", "LongestAddGTime"}
t = ds.dataset("datos/predictivo", format="parquet", partitioning="hive").to_table(filter=ds.field("anio") == 2019)
t = t.cast(pa.schema([f.with_type(pa.int8()) if f.name in INT8 else f.with_type(pa.float64()) if f.name in FLOAT else f for f in t.schema]))
```

En pandas, `to_pandas()` convierte las columnas enteras con nulos a `float64`; si se quieren enteros con nulos se usan los tipos `Int8` o `Int16` de pandas.

## Modelo dimensional

`fact_vuelos` tiene las mismas operaciones que los datasets anteriores, pero con claves sustitutas hacia las dimensiones y las medidas con nombres del diseño BI (retraso_llegada, distancia, causas…). Las dimensiones vienen de los catálogos originales de BTS, los agregados se construyen desde `fact_vuelos` y las vistas de indicadores calculan K01–K22 desde `agg_ruta_mensual`. El detalle de tablas, claves y granularidad está en `modelo_dimensional.md`.
