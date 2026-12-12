# Especificación de datos para el modelado predictivo

**Para:** Data Engineering (ETL) y Data Administrator
**De:** Data Analyst 2 – Predictivo
**Fuente de verdad:** `scripts/01_extract_to_parquet.py` y `scripts/03_build_features.py`. Si este documento y el código difieren, manda el código.

## 1. Las 48 columnas seleccionadas

La lista completa, con categoría BTS, tipo y uso en el modelo, está en **`docs/columnas_seleccionadas.csv`**. Resumen por uso:

| Uso en el modelo | Cant. | Columnas |
|---|---|---|
| Objetivo | 1 | `ArrDel15` |
| Predictor directo | 8 | `Month`, `DayofMonth`, `DayOfWeek`, `Reporting_Airline`, `Origin`, `Dest`, `CRSElapsedTime`, `Distance` |
| Base de variables derivadas | 4 | `FlightDate`, `Tail_Number`, `CRSDepTime`, `CRSArrTime` |
| Filtro | 3 | `Year` (partición), `Cancelled`, `Diverted` |
| Excluida por fuga de información | 20 | `DepTime`, `DepDelay`, `DepDelayMinutes`, `DepDel15`, `TaxiOut`, `TaxiIn`, `ArrTime`, `ArrDelay`, `ArrDelayMinutes`, `ActualElapsedTime`, `AirTime`, `CancellationCode`, las 5 causas de retraso (`*Delay`) y las 3 de *gate return* |
| No usada en el modelo (sí sirve al dashboard o al EDA) | 12 | identificadores, nombres de ciudad o estado, `Quarter`, `DepTimeBlk`, `ArrTimeBlk`, `DistanceGroup` |

Las 20 columnas "excluidas por fuga" **sí deben quedar en el dataset limpio**: el EDA y el dashboard las necesitan. Solo el modelo no las usa, porque se conocen después de que el vuelo sale o llega.

Formato de las horas: `CRSDepTime`, `CRSArrTime`, `DepTime`, `ArrTime` y `FirstDepTime` vienen como `hhmm` en hora local del aeropuerto. Las guardé como entero (`0910` → `910`). BTS usa `2400` para medianoche.

## 2. Variables del modelo

**Total: 18 predictores**, 14 numéricos y 4 categóricos, más el objetivo.

### Predictores directos (8)
`Month`, `DayofMonth`, `DayOfWeek`, `CRSElapsedTime`, `Distance` (numéricos) y `Reporting_Airline`, `Origin`, `Dest` (categóricos).

### Variables derivadas (10)

| Variable | Definición exacta | Se calcula sobre |
|---|---|---|
| `dep_hour` | `(CRSDepTime // 100) % 24` (2400 → 0) | cada vuelo |
| `arr_hour` | `(CRSArrTime // 100) % 24` | cada vuelo |
| `week` | semana ISO de `FlightDate` (1–53) | cada vuelo |
| `dias_a_feriado` | días hasta el feriado federal de EE. UU. más cercano, antes o después (valor absoluto), con tope de 15. Calendario: `pandas.tseries.holiday.USFederalHolidayCalendar` | cada vuelo |
| `route` | `Origin + "-" + Dest` (categórica) | cada vuelo |
| `origin_dep_hour_n` | n.º de vuelos programados con el mismo (`FlightDate`, `Origin`, `dep_hour`) | **todos los vuelos programados** |
| `dest_arr_hour_n` | n.º de vuelos programados con el mismo (`FlightDate`, `Dest`, `arr_hour`) | **todos los vuelos programados** |
| `origin_day_n` | n.º de vuelos programados con el mismo (`FlightDate`, `Origin`) | **todos los vuelos programados** |
| `tail_leg` | orden del vuelo dentro de (`FlightDate`, `Tail_Number`), ordenado por `CRSDepTime` (orden estable), empezando en 1 y con tope de 20. Vale 0 si no hay matrícula (nula o vacía) | **todos los vuelos programados** |
| `tail_legs_day` | n.º de vuelos con el mismo (`FlightDate`, `Tail_Number`), con tope de 20. Vale 0 si no hay matrícula | **todos los vuelos programados** |

**Importante para el ETL:** las cinco variables de congestión y de rotación se calculan **antes** de quitar los cancelados y desviados. La programación se conoce de antemano, así que un vuelo cancelado también ocupaba un lugar en el horario del aeropuerto. Por eso el dataset limpio **debe conservar los vuelos cancelados y desviados**, marcados con su columna, no eliminados.

Supuesto documentado: `tail_leg` asume que la matrícula asignada se conoce el día del vuelo. Sin las dos variables de rotación, el mejor modelo baja de ROC-AUC 0,656 a 0,651 (ver `resultados/ablation_tail_features.csv`).

## 3. Filtros, en este orden

Desde la versión 2 (11/12/2026) el modelo lee el paquete de consumo de Data Engineering (`datos/predictivo/`) y filtra con las banderas del contrato v1.1, sin recalcular reglas.

| # | Filtro | Registros (2011–2021) |
|---|---|---|
| 1 | Base de la congestión y la rotación: `elegible_B` **y** `horario_programado_completo` (incluye cancelados y desviados) | B = 66.794.655 |
| 2 | *(Calcular aquí las variables derivadas de la sección 2)* | — |
| 3 | Población del modelo: `elegible_R` (con el horario completo del filtro 1) | **65.347.019** |
| 4 | Partición temporal y muestreo (ver abajo) | — |

R ya excluye los cancelados, los desviados, las llegadas sin `ArrDel15`, las 4 claves repetidas (`identidad_no_conciliada`), la clave incompleta y los 13 vuelos de 2017 con `Cancelled = 1` y `Diverted = 1` (`estado_compuesto`). Estos últimos son de VX o F9, por ejemplo VX 801 SFO→PSP del 2017-03-30.

**Relación con la población R del contrato v1.1** (`1-data-administrator/docs/08_poblaciones_kpis_variables.md`), verificada sobre los 132 meses con las banderas del paquete:

| Conjunto | Registros |
|---|---|
| R según el contrato v1.1 | 65.347.021 |
| R con horario programado completo (**población del modelo**) | **65.347.019** |
| Población de la versión 1 del modelo (10/12/2026, filtros propios sobre los datos crudos) | 65.347.023 |

La versión 1 tenía 6 registros de diferencia: incluía 4 filas de claves repetidas (2 de 2017 y 2 de 2018) y no incluía 2 registros de R sin horario completo (2011 y 2012). La versión 2 los resuelve. Validación (2019), prueba (2021) y robustez (2020) tienen exactamente los mismos vuelos en las dos versiones.

### Conteos de control por año (verificación desde los datos crudos de BTS)

| Año | Total BTS | Sin horario | Cancelados | Desviados | ArrDel15 nulo* | Claves repetidas | **Población modelo** | % retraso |
|---|---|---|---|---|---|---|---|---|
| 2011 | 6.085.281 | 3 | 115.976 | 14.399 | 0 | 0 | 5.954.903 | 18,64 |
| 2012 | 6.096.762 | 2 | 78.862 | 12.519 | 0 | 0 | 6.005.379 | 16,90 |
| 2013 | 6.369.482 | 5 | 96.009 | 14.158 | 0 | 0 | 6.259.310 | 20,28 |
| 2014 | 5.819.811 | 6 | 126.980 | 14.447 | 0 | 0 | 5.678.378 | 21,85 |
| 2015 | 5.819.079 | 6 | 89.879 | 15.186 | 0 | 0 | 5.714.008 | 18,61 |
| 2016 | 5.617.658 | 6 | 65.855 | 13.652 | 0 | 0 | 5.538.145 | 17,41 |
| 2017 | 5.674.621 | 7 | 82.686 | 12.530 | 1 | 2 | 5.579.408 | 18,45 |
| 2018 | 7.206.195 | 10 | 116.536 | 17.835 | 350 | 2 | 7.071.462 | 19,12 |
| 2019 | 7.422.037 | 135 | 134.790 | 18.880 | 0 | 0 | 7.268.232 | 19,11 |
| 2020 | 4.688.354 | 5 | 281.029 | 7.744 | 1 | 0 | 4.399.575 | 9,82 |
| 2021 | 5.995.397 | 1 | 103.059 | 14.117 | 1 | 0 | 5.878.219 | 17,19 |
| **Total** | **66.794.677** | **186** | **1.291.661** | **155.467** | **353** | **4** | **65.347.019** | |

\* Entre los vuelos operados, es decir, ni cancelados ni desviados. Las columnas de cancelados y desviados se cuentan después de quitar los vuelos sin horario, y se superponen en 13 vuelos de 2017. "Claves repetidas" son las filas operadas y etiquetadas de claves repetidas, que R excluye. Por eso Total − Sin horario − Cancelados − Desviados − Nulos + 13 − Claves repetidas = Población. La población por año coincide con `features_meta.json` y con el conteo de control del paquete de Data Engineering.

### Particiones

| Partición | Años | Filas | Muestreo |
|---|---|---|---|
| Entrenamiento | 2011–2018 | 3.200.000 | 400.000 por año, aleatorio sin reemplazo, semilla 42 |
| Validación | 2019 | 600.000 | aleatorio, misma secuencia de semilla |
| Prueba | 2021 | 5.878.219 | año completo |
| Robustez | 2020 | 4.399.575 | año completo |

## 4. Lo que necesitaba del dataset limpio

**Estado (11/12/2026): recibido y cubierto** por el paquete de consumo de Data Engineering (`datos/predictivo/`, 67 columnas). Los SHA-256 de los 132 archivos coinciden con su manifiesto, y los conteos de B y R coinciden con el contrato.

1. **Granularidad vuelo a vuelo**, con al menos las 16 columnas que usa el modelo: `Year`, `Month`, `DayofMonth`, `DayOfWeek`, `FlightDate`, `Reporting_Airline`, `Tail_Number`, `Origin`, `Dest`, `CRSDepTime`, `CRSArrTime`, `CRSElapsedTime`, `Distance`, `Cancelled`, `Diverted`, `ArrDel15`.
2. **Conservar los cancelados y desviados**, por lo explicado en la sección 2.
3. `ArrDel15` tal como lo publica BTS, sin recalcularlo.
4. Las banderas `elegible_B`, `elegible_R` y `motivos_exclusion` del contrato del Data Administrator, para filtrar la población sin recalcular reglas.
5. Formato: Parquet particionado por año, o tabla en la base de datos. Me adapto a cualquiera de los dos.

Propuesta de división del trabajo: el ETL calcula las derivadas genéricas que pide el enunciado (semana, trimestre, feriado, `dep_hour`). Las específicas del modelo (congestión y rotación) quedan en `03_build_features.py`, que leería desde el dataset limpio. Así cada definición vive en un solo lugar. Si prefieren calcularlas también en el ETL, las definiciones de la sección 2 son exactas.
