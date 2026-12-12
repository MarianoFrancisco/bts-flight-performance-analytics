# Fuentes de datos

Este documento describe de dónde vienen los datos que procesa el componente, cómo se identificaron los archivos originales y qué fuentes complementarias se usaron. El diccionario de los campos está en `diccionario_de_datos.md` y el diagnóstico de calidad en `calidad_de_datos.md`.

## 1. Fuente principal

| Aspecto | Detalle |
|---|---|
| Publicador | Bureau of Transportation Statistics (BTS), U.S. Department of Transportation |
| Conjunto | *Reporting Carrier On-Time Performance (1987-present)*, TranStats |
| Página de descarga | https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FGJ |
| Periodo del Grupo 3 | Enero de 2011 a diciembre de 2021 (11 años, 132 meses) |
| Forma de descarga | Un ZIP por mes (`On_Time_Reporting_Carrier_On_Time_Performance_1987_present_AAAA_M.zip`), con un CSV y el `readme.html` de BTS |
| Granularidad | Una fila por operación reportada: vuelo programado de una aerolínea, en una fecha, entre un origen y un destino |
| Frecuencia de actualización en BTS | Mensual; para 2011–2021 el contenido es histórico y no cambia |

Se utilizan los registros individuales de vuelos, con una operación por fila y los campos de programación, llegada, salida, distancia y estado. Cada archivo se identifica mediante su SHA-256.

## 2. Inventario de los archivos originales

Antes de transformar nada se inventariaron los 132 CSV y se dejaron como solo lectura. El inventario está en `manifiestos/manifiesto_raw_132.json` (y en CSV, `manifiesto_raw_132.csv`), con una fila por archivo:

| Campo del manifiesto | Contenido |
|---|---|
| `periodo`, `anio`, `mes` | Mes del archivo (AAAAMM) |
| `archivo` | Nombre del CSV: `On_Time_Reporting_Carrier_On_Time_Performance_(1987_present)_AAAA_M.csv` |
| `bytes`, `sha256` | Tamaño y huella SHA-256 del archivo |
| `lineas_fisicas`, `registros_estimados` | Líneas del archivo y registros (líneas menos la cabecera) |
| `cabecera_campos`, `cabecera_sha256` | 110 columnas y huella de la cabecera (la misma en los 132 archivos) |
| `termina_en_lf`, `bom_utf8`, `modificacion_utc` | Formato físico y fecha del archivo |

| Resumen | Valor |
|---|---|
| Archivos | 132 de 132, sin faltantes, repetidos ni fuera del periodo |
| Tamaño total de los CSV | 30.096.328.380 bytes (28,0 GiB); el menor tiene 80,4 MB y el mayor 297,7 MB |
| Registros | 66.794.677 |
| Campos | 109 con nombre más una columna final vacía (la cabecera termina en coma) |
| Codificación | UTF-8 sin BOM, separador coma, comillas dobles en los textos, fin de línea LF |

Los CSV no están en el repositorio por su tamaño. Los 132 ZIP mensuales tal como se descargaron de BTS ocupan 3.346.179.439 bytes (3,1 GiB) y se comparten juntos, sin recomprimir y en una carpeta por año, en `BTS_Originales_2011_2021.zip`, disponible en la [carpeta de Google Drive](https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing) del proyecto; `manifiestos/manifiesto_zip_bts_132.csv` registra el tamaño y el SHA-256 de cada ZIP y del CSV que contiene, y se comprobó que los 132 CSV coinciden con el manifiesto RAW (`resultados/evidencias/verificacion_zips_originales_bts.json`). Cómo obtenerlos y comprobar que son los mismos que procesamos se explica en el manual técnico (sección 4): el SHA-256 de cada archivo debe coincidir con el manifiesto, y `herramientas/verificar_raw.py` lo comprueba para los 132.

## 3. Estructura del archivo

Los 109 campos se agrupan en las categorías siguientes: periodo (año, trimestre, mes, día, fecha), aerolínea (código de reporte, DOT_ID, código IATA, matrícula, número de vuelo), origen y destino (AirportID, AirportSeqID, CityMarketID, código, ciudad, estado, WAC), desempeño de salida y de llegada (horas programadas y reales en HHMM local, demoras con signo y sin signo, indicador de 15 minutos, grupos de demora, bloques horarios, rodajes y horas de rueda), cancelaciones y desvíos (indicadores, código de cancelación, cantidad de aterrizajes de desvío y hasta cinco aeropuertos de desvío), resumen del vuelo (duraciones programada y real, tiempo en el aire, distancia y grupo de distancia), causas de retraso (aerolínea, clima, NAS, seguridad y avión tardío) y retornos a puerta en el origen.

Las horas vienen en hora local del aeropuerto correspondiente y solo la fecha de salida está informada; los minutos y las millas vienen con decimales aunque todos son enteros. Los campos de los desvíos 4 y 5 están vacíos en los 132 meses. El significado de cada campo, su tipo en cada capa y su tratamiento están en `diccionario_de_datos.md`, que también remite al diccionario de los 109 campos del Data Administrator.

## 4. Procedencia y fuentes complementarias

| Fuente | Qué aporta | Origen y control |
|---|---|---|
| Catálogos BTS (*Get Lookup Table* y Master Coordinate) | Nombres y vigencias de aerolíneas (L_CARRIER_HISTORY, L_UNIQUE_CARRIERS), versiones de aeropuertos con coordenadas y desfase horario (T_MASTER_CORD), bloques horarios, grupos de retraso y de distancia, códigos de cancelación | 20 archivos descargados de TranStats por el BI Analyst (`2-bi-analyst/catalogos/raw`, con `manifiesto_catalogos.json`). El ETL recalcula el SHA-256 de los 20 antes de cargarlos y aborta si alguno difiere |
| Calendario federal de EE. UU. | Festivos nominales y observados 2011–2021, incluido Juneteenth desde 2021 | Reglas del Data Administrator (`1-data-administrator/metadatos/reglas_calendario_festivos.csv`), basadas en OPM (https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/) y 5 U.S.C. 6103 |
| Base de zonas horarias IANA | Reglas de horario de verano de cada fecha | La que incorpora PostgreSQL (`AT TIME ZONE`) y, en Python, `zoneinfo` con `tzdata` |
| NOAA NCEI Global Hourly (ISD) | Observaciones meteorológicas horarias de las estaciones de aeropuerto | Datos abiertos de NOAA en AWS (`noaa-global-hourly-pds`) y el catálogo `isd-history.csv`. Solo se integró un piloto (ver `preparacion_de_datos.md`, sección 8) |

Además, el componente toma como contratos de entrada los documentos de los demás roles del repositorio: las reglas RD01–RD14, las poblaciones y el diccionario de 109 campos del Data Administrator (`1-data-administrator`), el diseño del modelo dimensional del BI Analyst (`2-bi-analyst`), el mapeo de 51 campos del Data Analyst descriptivo (`3-data-analyst-descriptivo`) y las 48 columnas seleccionadas del Data Analyst predictivo (`4-data-analyst-predictivo`). El ETL los lee desde esas carpetas (`repo_equipo` en `config/pipeline.toml`) sin copiarlos. Los datos procesados por los demás integrantes no se usan como insumo; sus resultados solo sirvieron para contrastar cifras.

## 5. Diagnóstico inicial

Con el inventario se perfiló cada archivo y se repitieron, archivo por archivo, los controles Q01–Q15 del diagnóstico del Data Administrator, junto con 12 controles propios (C01–C12). Los resultados coinciden con los del Data Administrator: no hay copias exactas de filas, hay 4 claves repetidas con contenido distinto (8 filas) y una clave incompleta, 13 vuelos figuran como cancelados y desviados a la vez, 353 vuelos regulares no tienen dato de llegada y 17 duraciones son negativas. El detalle y su tratamiento están en `calidad_de_datos.md`.

Dos características del archivo condicionan cualquier comparación entre años. En 2018 las aerolíneas que reportan pasan de 12 a 18 y el volumen anual sube de 5,67 a 7,21 millones de operaciones, sobre todo por la incorporación de aerolíneas al archivo y no por un crecimiento equivalente del tráfico. Y 2020 y 2021 son atípicos por la pandemia; en 2020 se concentran los códigos de cancelación D (seguridad), que incluyen las cancelaciones vinculadas a medidas gubernamentales por el COVID-19.
