# Respuesta al checklist del Data Analyst Predictivo

**Para:** Mariano (ETL), con copia a Manuel (Data Administrator)
**De:** Data Analyst 2 – Predictivo
**Complementa a:** `especificacion_datos_modelado.md` y `columnas_seleccionadas.csv`. Este documento no repite lo que ya está allí: lo referencia y agrega lo que faltaba.

| # | Punto del checklist | Respuesta |
|---|---|---|
| 1 | Listado exacto de las 48 columnas | `columnas_seleccionadas.csv` |
| 2 | Clasificación de cada campo | Columna nueva `clasificacion_checklist` del CSV (ver §1) |
| 3 | Variables predictoras definitivas | Especificación, §2: 18 predictores |
| 4 | Variables derivadas, nombres y fórmulas | Especificación, §2 |
| 5 | Variable objetivo | §2 de este documento |
| 6 | Momento de la predicción | §3 de este documento |
| 7 | Disponibilidad temporal de cada predictor | §3 de este documento |
| 8 | Población y filtros | Especificación, §3 |
| 9 | Criterios de inclusión y exclusión | Especificación, §3, y §4 de este documento |
| 10 | Cancelados, desviados y sin etiqueta | §4 de este documento |
| 11 | Particiones | Especificación, §3 (Particiones) |
| 12 | Tratamiento de 2020 | §5 de este documento |
| 13 | Meteorología u otras fuentes | §6 de este documento |
| 14 | Granularidad | Vuelo a vuelo: una fila por vuelo programado |
| 15 | Formato, nombres, unidades y estructura | §7 de este documento |
| 16 | Herramientas y limitaciones de recursos | §8 de este documento |

## 1. Clasificación de los 48 campos

El CSV ahora tiene la columna `clasificacion_checklist` con las cuatro categorías del checklist. La columna `uso_en_modelo` se mantiene con el detalle.

| Clasificación | Cant. | Qué incluye |
|---|---|---|
| Predictor | 12 | Los 8 predictores directos más las 4 columnas base de las derivadas (`FlightDate`, `Tail_Number`, `CRSDepTime`, `CRSArrTime`) |
| Etiqueta | 1 | `ArrDel15` |
| Validación de población | 3 | `Year`, `Cancelled`, `Diverted` |
| Procedencia | 32 | 20 columnas que el modelo no puede usar porque se conocen después del vuelo (fuga) y 12 identificadores, nombres o columnas redundantes. Se conservan para trazabilidad, EDA y dashboard |

## 2. Variable objetivo

- **Nombre:** `ArrDel15`, tal como lo publica BTS.
- **Definición:** 1 si el vuelo llegó a la puerta con **15 minutos o más** de atraso respecto de la llegada programada (`ArrDelayMinutes >= 15`); 0 en caso contrario. Llegar antes de hora cuenta como 0.
- **Clase positiva:** 1 = retrasado.
- **Dónde está definida:** solo en vuelos operados. En los cancelados y desviados BTS la deja nula y esos vuelos salen de la población.
- **Prevalencia:** 18,9 % en entrenamiento, 19,1 % en validación (2019) y 17,2 % en prueba (2021).

## 3. Momento de la predicción y disponibilidad de los predictores

**Momento de la predicción:** el **día del vuelo, antes de la hora de salida programada**, con la programación del día y la asignación de aviones (matrículas) ya cerradas. Es lo que asume el modelo actual.

| Predictores | Cuándo se conocen | Disponibles al predecir |
|---|---|---|
| `Month`, `DayofMonth`, `DayOfWeek`, `week`, `dias_a_feriado` | Desde que existe el calendario | Sí |
| `Reporting_Airline`, `Origin`, `Dest`, `route`, `dep_hour`, `arr_hour`, `CRSElapsedTime`, `Distance` | Al publicarse el itinerario, semanas o meses antes | Sí |
| `origin_dep_hour_n`, `dest_arr_hour_n`, `origin_day_n` | Con la programación del día cerrada | Sí |
| `tail_leg`, `tail_legs_day` | Con la asignación de aviones del día, normalmente la víspera o la mañana del vuelo | Sí, con el supuesto de abajo |
| `ArrDel15` (etiqueta) | Después de la llegada | No: solo se usa para entrenar y evaluar |

**Supuesto y riesgo de `tail_leg`:** BTS publica la matrícula del avión que **efectivamente voló**. Si la aerolínea cambió el avión a último momento, el dato incluye información que no se conocía al predecir. Por eso medí el modelo sin las dos variables de rotación: ROC-AUC baja de 0,656 a 0,651 y la conclusión no cambia (`resultados/ablation_tail_features.csv`). Si el equipo prefiere predecir **la víspera** sin ese supuesto, se quitan las dos variables y se usa el modelo de la ablación.

Las tres variables de congestión se calculan con la programación final que publica BTS. Esa es una aproximación razonable de la programación conocida la mañana del vuelo.

## 4. Inclusión, exclusión y tratamiento de vuelos no evaluables

| Caso | Tratamiento en el modelo | Por qué |
|---|---|---|
| Sin horario programado completo (186; bandera `horario_programado_completo`) | Se excluye antes de todo | No se pueden calcular las derivadas |
| Cancelado (1.291.661) | Cuenta en las variables de congestión y rotación; luego se excluye | Ocupaba un lugar en la programación, pero no tiene llegada ni etiqueta |
| Desviado (155.467) | Igual que el cancelado | Su llegada no es comparable con la programada y no tiene etiqueta |
| Cancelado y desviado a la vez (13, de 2017) | Se excluye | Fuera de B según el contrato (`estado_compuesto`) |
| Operado con `ArrDel15` nulo (353) | Se excluye | Sin etiqueta no se puede entrenar ni evaluar |
| Claves repetidas (4 claves, 8 filas) | Se excluyen (desde la versión 2 del modelo) | El contrato v1.1 las deja fuera de B y R (`identidad_no_conciliada`) |

**Relación con las poblaciones del contrato v1.1** (`1-data-administrator/docs/08_poblaciones_kpis_variables.md`): desde la versión 2 (11/12/2026) la población del modelo es **`elegible_R` y `horario_programado_completo`** del paquete de Data Engineering: **65.347.019 registros**, igual a su conteo de control. La versión 1 tenía 65.347.023; la diferencia está explicada en la especificación, §3.

Las variables de congestión y rotación se calculan sobre la población B con horario completo, que incluye los cancelados y desviados: un vuelo programado ocupaba su lugar en el horario aunque después no operara.

## 5. Tratamiento de 2020

2020 **no está excluido por completo**: queda fuera del entrenamiento, la validación y la prueba principal, y se usa **solo como prueba de robustez**.

| Indicador | 2019 | 2020 | 2021 |
|---|---|---|---|
| Vuelos programados | 7.422.037 | 4.688.354 (−37 %) | 5.995.397 |
| % cancelados | 1,8 % | 6,0 % | 1,7 % |
| % con retraso (población del modelo) | 19,1 % | 9,8 % | 17,2 % |

**Por qué no se usa para entrenar ni para la prueba principal:** por el COVID, la demanda cayó, las cancelaciones se triplicaron y la tasa de retraso bajó a la mitad. Entrenar con 2020 le enseñaría al modelo un régimen de operación anómalo, y evaluar con 2020 no mostraría cómo rinde en una operación normal. Por eso la prueba principal es 2021, el año completo posterior.

**Por qué se conserva como prueba de robustez:** muestra qué pasa cuando cambia el régimen. El mejor modelo baja de ROC-AUC 0,656 (2021) a 0,607 (2020). Ese resultado justifica monitorear la deriva y reentrenar.

## 6. Información meteorológica y otras fuentes

**En esta versión no se usa ninguna fuente externa.** El modelo usa solo datos de BTS. Las columnas de BTS sobre clima (`WeatherDelay`) no sirven porque se conocen después del vuelo.

Queda como mejora futura: pronóstico meteorológico por aeropuerto y hora, por ejemplo de NOAA. Tendría que ser el pronóstico disponible al momento de predecir, no el clima observado después. Si se incorpora, el ETL tendría que unirlo por (`Origin`, `FlightDate`, `dep_hour`) y por (`Dest`, `FlightDate`, `arr_hour`). **Para esta entrega no hace falta preparar nada.**

## 7. Formato, nombres, unidades y estructura

| Aspecto | Requerimiento |
|---|---|
| Estructura | Una fila por vuelo programado, incluidos los cancelados y desviados |
| Formato | Parquet particionado por año (`year=YYYY/`), o una tabla en la base de datos |
| Nombres | Los nombres originales de BTS, sin cambios de mayúsculas, para las 16 columnas que uso (lista en la especificación, §4) |
| Fechas | `FlightDate` como fecha, en hora local |
| Horas programadas | `CRSDepTime` y `CRSArrTime` como entero `hhmm` en **hora local del aeropuerto** (no UTC). `2400` = medianoche |
| Duración | `CRSElapsedTime` en **minutos** |
| Distancia | `Distance` en **millas** (millas terrestres, como BTS) |
| Marcas | `Cancelled`, `Diverted` y `ArrDel15` como 0/1, con `ArrDel15` nulo donde BTS lo deja nulo |
| Códigos | `Reporting_Airline` (código IATA de 2 caracteres), `Origin` y `Dest` (código IATA de 3 letras), `Tail_Number` como texto, vacío si no hay |
| Columna extra | La marca de clave duplicada que defina Manuel |

Las variables derivadas usan los nombres de la especificación (§2). Sus unidades: horas de 0 a 23, días para `dias_a_feriado` y número de vuelos para los conteos.

## 8. Herramientas y limitaciones de recursos

| Aspecto | Detalle |
|---|---|
| Lenguaje y librerías | Python 3.14 con pandas 3.1.2, pyarrow 26.0.1, numpy 2.5.5 y scikit-learn 1.10.0. Versiones fijas en `requirements.txt` |
| Equipo | Laptop con 32 GB de RAM (unos 13 GB libres en la práctica), CPU de 6 núcleos (i7-8750H) y sin GPU |
| Tiempos | Extracción de los 132 meses: ~4 min. Entrenamiento y evaluación de los 3 modelos: ~17 min |
| Limitación principal | Memoria. Los 65 millones de vuelos con todas las variables no entran en RAM para entrenar |
| Cómo se maneja | Leer solo las 16 columnas necesarias, procesar año por año, muestrear 400.000 vuelos por año para entrenar y predecir en bloques de 1 millón |
| Qué conviene del ETL | Parquet, o una base de datos que permita leer por columnas y por año. Un CSV único de 66 millones de filas sería muy lento de leer |
