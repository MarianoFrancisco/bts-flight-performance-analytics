# Datasets limpios y paquetes de datos

Todos los datasets salen de la misma capa curada del ETL, con la misma versión de datos y de reglas, así que sus cifras concilian entre sí. Lo que cambia es la forma: cada uno responde a un uso distinto, por eso no se unieron en una sola tabla. La columna `vuelo_id` (periodo × 10⁷ + línea del CSV) identifica la misma operación en el dataset descriptivo, en el predictivo y en `fact_vuelos`, de modo que se pueden cruzar cuando haga falta.

Los datos no están en la carpeta del componente por su tamaño. Se publicaron en dos paquetes, que contienen los mismos datos y difieren solo en la forma (sección 5).

## 1. Estructuras publicadas

| Dataset | Grano | Filas | Archivos | Columnas | Para quién |
|---|---|---|---|---|---|
| Descriptivo | Operación reportada | 66.794.677 | 132 Parquet, particionados por año y mes | 101 (100 en el paquete de consumo) | Data Analyst descriptivo y Data Administrator |
| Predictivo | Operación reportada | 66.794.677 | 132 Parquet, particionados por año (un archivo por mes) | 68 (67 en el paquete de consumo) | Data Analyst predictivo |
| `fact_vuelos` | Operación reportada | 66.794.677 | 132 Parquet, particionados por año | 66 | Auditoría y consultas al detalle (solo paquete completo) |
| `fact_desvio_aterrizaje` | Vuelo × aterrizaje de desvío (1–3) | 165.854 | Parquet y CSV.gz | 9 | Análisis de desvíos (solo paquete completo) |
| Objetos BI: 9 dimensiones, 5 agregados y 9 vistas de indicadores | Ver `modelo_dimensional.md` | 1 a 6.857.712 por objeto | 23 objetos en Parquet (y CSV.gz en el paquete completo) | Ver diccionarios | BI Analyst |
| Referencias | Calendario, festivos, zonas IANA, tramos de aerolíneas, motivos de exclusión, catálogos | — | Parquet (y CSV.gz en el paquete completo) | — | Todos |

Los tres datasets de detalle tienen las 66.794.677 filas porque conservan todas las operaciones, incluidas las que quedan fuera de las poblaciones analíticas. Cada fila trae sus banderas y la lista `motivos_exclusion`, así que el filtro lo aplica quien analiza según su objetivo (ver `poblaciones_e_indicadores.md`).

## 2. Poblaciones disponibles en cada estructura

| Bandera | Capa curada y `fact_vuelos` | Descriptivo | Predictivo | Agregados de BI |
|---|---|---|---|---|
| Población B | `elegible_b` | `elegible_b` | `elegible_B` | `n_b` |
| Población R | `elegible_r` | `elegible_r` | `elegible_R` | `n_r` |
| Población S | `elegible_s` | `elegible_s_propuesta_bi` | No incluida | `n_s`, `n_s_puntual` |
| Motivos de exclusión | `motivos_exclusion` (lista de textos) | `motivos_exclusion` | `motivos_exclusion` | `n_excluidos`, `n_cancelados`, `n_desviados` |
| Horario programado completo | — | — | `horario_programado_completo` | — |

El dataset predictivo no trae la población S porque el modelo predice la llegada y su población es R con horario programado completo (65.347.019 filas). S está en la capa curada, en `fact_vuelos`, en el descriptivo y en los agregados de BI.

## 3. Dataset descriptivo

| Grupo | Columnas |
|---|---|
| Trazabilidad | `vuelo_id`, `periodo`, `registro_ordinal` |
| Los 51 campos de `mapeo_descriptivo.csv`, con sus nombres de consumo | `fl_date`, `year`, `quarter`, `month`, `day_of_month`, `day_of_week`, `carrier_code`, `airline_id`, `tail_num`, `flight_number`, origen y destino (`*_airport_id`, código, ciudad, estado y nombre del estado), horas y demoras de salida y llegada (`crs_dep_time`, `dep_time`, `dep_delay`, `dep_del15`, `dep_time_blk`, `taxi_out`, `wheels_off`, `wheels_on`, `taxi_in`, `crs_arr_time`, `arr_time`, `arr_delay`, `arr_del15`, `arr_time_blk`, `arr_delay_minutes`), `cancelled`, `cancellation_code`, `diverted`, duraciones, `distance`, `distance_group`, las cinco causas, `first_dep_time`, `total_add_gtime`, `longest_add_gtime` |
| Nombre de la aerolínea | `carrier_name` (de L_UNIQUE_CARRIERS) |
| Estado, poblaciones y calidad | `estado_vuelo`, `elegible_b`, `elegible_r`, `elegible_s_propuesta_bi`, `motivos_exclusion`, `clave_duplicada`, `clave_incompleta`, `copia_exacta`, `sin_dato_llegada`, `llegada_incoherente`, `demora_extrema`, `medidas_inhabilitadas`, `velocidad_elevada` |
| Derivadas comunes | `categoria_retraso`, `severidad_retraso`, `retraso_total`, `indicador_puntualidad`, `causas_evaluables`, `retraso_total_causas`, `diferencia_causas_llegada`, `causa_principal`, `ruta_dirigida`, `velocidad_implicita`, `indicador_retorno_aereo_cancelado`, `conteo_aterrizajes_desvio`, `periodo_comparacion` |
| Calendario | `semana_iso`, `anio_iso`, `trimestre`, `es_fin_de_semana`, `es_festivo_nominal`, `es_festivo_observado`, `es_dia_festivo` |
| Horarios | `hora_salida_programada`, `hora_llegada_programada`, duraciones analíticas (`*_an`), horas programadas locales y UTC con su estado, horas reales UTC |

Sirve para estudiar el comportamiento histórico por aerolínea, aeropuerto, ruta y periodo. Volumen, cancelaciones y desvíos se analizan sobre `elegible_b`; la puntualidad de llegada, sobre `elegible_r`. Ruta en el paquete: `datos/descriptivo/anio=AAAA/mes=MM/parte_AAAAMM.parquet`.

## 4. Dataset predictivo

Trae las 48 columnas de `columnas_seleccionadas.csv` con su nombre BTS (`ArrDel15` tal como lo publica BTS y las horas HHMM como entero: 0910 → 910), las banderas `elegible_B`, `elegible_R`, `motivos_exclusion`, `horario_programado_completo`, `clave_duplicada` y `estado_vuelo`, la trazabilidad (`vuelo_id`, `periodo`, `registro_ordinal`) y variables que se conocen al publicar el horario: `semana_iso`, `anio_iso`, `trimestre`, `es_fin_de_semana`, `es_festivo_nominal`, `es_dia_festivo`, `hora_salida_programada` (= dep_hour), `hora_llegada_programada` (= arr_hour), `crs_elapsed_time_an` y las horas programadas en UTC. Conserva cancelados, desviados, matrícula y todo 2011–2021, incluido 2020, porque las variables de congestión y de rotación de aeronaves se calculan sobre todos los vuelos programados antes de filtrar. Ruta en el paquete: `datos/predictivo/anio=AAAA/parte_AAAAMM.parquet`.

La columna `uso_en_modelo` del diccionario indica el papel de cada campo según la especificación del análisis predictivo: predictor directo (Month, DayofMonth, DayOfWeek, Reporting_Airline, Origin, Dest, CRSElapsedTime, Distance), base para derivar características (FlightDate, Tail_Number, CRSDepTime, CRSArrTime), filtro (Year, Cancelled, Diverted), objetivo (ArrDel15) y excluida por fuga de información (horas y demoras reales, rodaje, tiempos de vuelo, causas, código de cancelación y retornos a puerta). Esas columnas están porque el resto del equipo las usa, pero se conocen después de la salida y no deben entrar como predictores.

Que una columna esté en el dataset no significa que pueda usarse como predictor. Además de las 20 marcadas como fuga, `elegible_R`, `motivos_exclusion`, `estado_vuelo` y `clave_duplicada` se calculan con el resultado del vuelo, y `Cancelled` y `Diverted` son el propio resultado: sirven para seleccionar retrospectivamente la población histórica, pero no se conocen antes del vuelo. `vuelo_id`, `periodo` y `registro_ordinal` son de trazabilidad. La partición temporal, el muestreo y la construcción de características le corresponden al Data Analyst predictivo; el dataset no trae nada de eso precalculado.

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

## 5. Paquetes publicados

| | `Data_Engineering_Grupo_3.zip` (paquete completo) | Paquete de consumo (carpeta `data/` del repositorio) |
|---|---|---|
| Tamaño | 8.109.601.866 bytes (7,55 GiB), 591 archivos | 4.912.447.280 bytes (4,58 GiB), 348 archivos |
| SHA-256 del ZIP | `483fcff4792929bf6b4ca9759792f4fae8fe0fe6c12120a1ea028b90a07890ba` | `f308e6d68c06b54114d48ed0ed399dbdbce287bd8e747a3141c331cb76afdbac` |
| Datos | Descriptivo, predictivo, modelo dimensional completo (`fact_vuelos`, `fact_desvio_aterrizaje`, dimensiones, agregados e indicadores), referencias y los 20 catálogos BTS | Descriptivo, predictivo, dimensiones, agregados e indicadores de BI y referencias |
| Formatos | Parquet; dimensiones, agregados, indicadores y referencias también en CSV.gz | Solo Parquet |
| Otros contenidos | Documentación, 36 diccionarios, código del ETL, DDL y Docker Compose del momento de la publicación | Documentación, diccionarios, SQL de referencia, conteos de control y evidencias de conciliación |
| Cuándo usarlo | Para tener todo, incluido el detalle del modelo dimensional, o si la herramienta no lee Parquet | Para analizar o construir el tablero con menos espacio |
| Dónde está | [Carpeta de Google Drive](https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing) | Carpeta `data/` del repositorio del grupo. El ZIP `Data_Engineering_Datos_Consumo.zip` no se distribuye por separado |

| Carpeta | Paquete completo | Paquete de consumo |
|---|---|---|
| Descriptivo | `datos/descriptivo/` | `datos/descriptivo/` |
| Predictivo | `datos/predictivo/` | `datos/predictivo/` |
| Dimensiones, agregados e indicadores | `datos/modelo_dimensional/{dimensiones,agregados,indicadores}/` | `datos/bi/{dimensiones,agregados,indicadores}/` |
| Hechos | `datos/modelo_dimensional/hechos/` | No incluidos |
| Referencias | `datos/referencias/` y `datos/catalogos_bts/` | `datos/referencias/` |
| Diccionarios | `documentacion/diccionarios/` | `diccionarios/` |
| Manifiestos | `manifiestos/SHA256SUMS`, `inventario.csv`, `verificacion.json` | `manifiestos/SHA256SUMS`, `inventario.csv` |

El paquete de consumo es una proyección del completo, no un dataset nuevo. En el descriptivo y el predictivo se quitó la columna `registro_ordinal`, que se reconstruye exactamente como `vuelo_id % 10000000` (la línea del CSV original), y se usó una codificación Parquet más compacta para `vuelo_id` y las fechas y horas; los valores de todas las demás columnas se compararon archivo por archivo con el paquete completo y son idénticos. Tampoco trae `fact_vuelos`, `fact_desvio_aterrizaje`, los CSV.gz ni el código. Las poblaciones de los dos datasets, el agregado de BI y PostgreSQL concilian en los 132 meses (`resultados/evidencias/conciliacion_paquete_consumo.json`). Alguna versión antigua de Excel o Power Query podría no leer esa codificación; en ese caso conviene usar los CSV.gz del paquete completo. pyarrow, pandas, DuckDB y BigQuery los leen.

Los dos paquetes se reempaquetaron el 11/12/2026 para actualizar su documentación, diccionarios, código y SQL de referencia; los archivos de datos no cambiaron (`herramientas/paquete_grupo/reempaquetar.py` los copia byte a byte y comprueba su SHA-256 contra el manifiesto anterior), así que el SHA-256 de cada dataset es el mismo y solo cambió el del ZIP. `manifiestos/verificacion.json` del paquete completo registra el reempaquetado.

## 6. Qué archivos necesita cada análisis

| Análisis | Archivos | Población |
|---|---|---|
| Exploratorio y descriptivo | `datos/descriptivo/` y, si hace falta, `datos/referencias/` | B para volumen, cancelaciones y desvíos; R para puntualidad y retrasos |
| Modelo predictivo de retraso de llegada | `datos/predictivo/` | `elegible_R` y `horario_programado_completo`; las variables de congestión y rotación se calculan antes de filtrar |
| Tablero de BI | `datos/bi/` (paquete de consumo) o `datos/modelo_dimensional/` sin `hechos/` (paquete completo); ver `guia_consumo_bi.md` | Las sumas `n_b`, `n_r`, `n_s` de los agregados |
| Verificación de reglas y poblaciones | `datos/descriptivo/`, `datos/referencias/`, conteos de control y SQL de referencia | Las tres banderas y `motivos_exclusion` |
| Consultas al detalle del modelo dimensional | `datos/modelo_dimensional/hechos/` (paquete completo) o la base PostgreSQL | — |

## 7. Comprobar la integridad

Cada paquete trae `manifiestos/SHA256SUMS` con el SHA-256 de cada archivo que contiene. En Linux, WSL o Git Bash, desde la carpeta donde se extrajo:

```bash
sha256sum -c manifiestos/SHA256SUMS
```

Además, el ZIP completo se puede comprobar contra el SHA-256 de la tabla anterior antes de extraerlo (`Get-FileHash Data_Engineering_Grupo_3.zip -Algorithm SHA256` en PowerShell). Con la base PostgreSQL disponible, `ejecutar_exportar.py <consumidor> --verificar` comprueba que cada archivo exportado coincide con su manifiesto y con la base (manual técnico, sección 11).

Para leer los datos sin cargarlos completos en memoria:

```python
import duckdb
duckdb.sql("""SELECT year, count(*) FILTER (WHERE elegible_r) AS n_r,
              100.0 * count(*) FILTER (WHERE elegible_r AND arr_delay < 15) / nullif(count(*) FILTER (WHERE elegible_r), 0) AS k03
              FROM read_parquet('datos/descriptivo/**/*.parquet', hive_partitioning = true) GROUP BY 1 ORDER BY 1""").show()
```
