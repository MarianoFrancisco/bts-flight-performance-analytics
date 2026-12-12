# Arquitectura de Data Engineering

[Arquitectura](../../diagramas/arquitectura.mmd)

La solución tiene una sola base central, `bts_vuelos`, en PostgreSQL 17.4 dentro de Docker, organizada en esquemas por capa. Los 132 CSV de BTS entran por un único flujo: Python los lee, valida y deja un staging sin pérdida, y desde ahí SQL construye la capa curada común, el modelo dimensional y los agregados. El dataset descriptivo, el predictivo y el modelo dimensional exportado no son tres soluciones distintas, sino tres formas de consumir la misma información, con la misma versión de datos y de reglas y el mismo identificador `vuelo_id`.

## 1. Capas

| Capa | Objeto | Grano | Qué garantiza |
|---|---|---|---|
| RAW | 132 CSV (solo lectura) | Registro del archivo mensual | Inmutabilidad, verificada con SHA-256 |
| Procedencia | `manifiestos/manifiesto_raw_132.json`, `control.archivo_fuente` | Archivo | Tamaño, cabecera, líneas y SHA-256 |
| Staging en archivos | CSV.gz por periodo + `_EXITO.json` | Registro | 109 campos tipificados sin pérdida, línea original y huella de fila |
| Staging en la base | `staging.vuelos` (LIST por periodo) | Registro | Carga transaccional e idempotente con COPY |
| Identidad | `curado.copia_exacta`, `curado.clave_repetida`, `curado.identidad_fila` | Grupo / fila | Copia exacta distinta de clave repetida |
| Curado | `curado.vuelo` (LIST por periodo) | Registro | RD01–RD14, poblaciones, motivos, derivadas, calendario y UTC; ninguna fila se elimina |
| Dimensional | `dw.dim_*`, `dw.fact_vuelos` (RANGE por `vuelo_id`), `dw.fact_desvio_aterrizaje` | Operación / aterrizaje de desvío | Claves foráneas reales, SCD2 sin solapes, miembro desconocido en las dimensiones de catálogo |
| Agregados | `dw.agg_*` | Mes × aerolínea × ruta y variantes; nivel × periodo para las medianas | Cuatro agregados con medidas aditivas; `agg_mediana` guarda medianas calculadas desde el detalle, que no se suman |
| Consumo | `publica.v_*`, Parquet y CSV.gz | Variable | Vistas por consumidor, KPIs como cociente de sumas, manifiestos |
| Auditoría | `control.*`, `calidad.*` | Ejecución / periodo / control | Historial, huellas de dependencias, CG01–CG20 |

El staging en archivos y el staging en la base cumplen funciones distintas. El primero es el resultado de la extracción en Python: se puede regenerar desde los CSV, se verifica con SHA-256 y permite volver a cargar un mes sin releer el CSV. El segundo es la copia dentro de PostgreSQL sobre la que trabajan las transformaciones SQL.

## 2. Tecnologías

| Tecnología | Uso | Por qué |
|---|---|---|
| PostgreSQL 17.4 | Base central y transformaciones | Particionamiento declarativo, COPY, CTE eficientes (el catedrático lo recomendó frente a MySQL), tipos de fecha con zona horaria, restricciones EXCLUDE para SCD2 |
| Docker Desktop, WSL2 y Docker Compose | Infraestructura | La base se levanta igual en cualquier equipo, aislada del PostgreSQL instalado en Windows, con un volumen persistente |
| Python 3.13 (biblioteca estándar) | Extracción, validación, staging y orquestación | Lectura por lotes con memoria acotada, sin dependencias externas |
| psql y COPY | Carga | Carga masiva transaccional |
| pyarrow y DuckDB (entorno `.venv`) | Exportación y verificación | Parquet columnar y comprimido; DuckDB para verificar el contenido contra la base |

La comunicación entre componentes es simple: Python invoca `psql` con la conexión explícita de `config/pipeline.toml` (host 127.0.0.1, puerto 5433 publicado por el contenedor) y la contraseña desde un archivo pgpass fuera del repositorio. Las plantillas SQL se completan con el periodo y se ejecutan cada una en su transacción. Las exportaciones leen la base con `COPY ... TO STDOUT` y escriben Parquet y CSV.gz en `salidas/`.

## 3. Decisiones físicas principales

1. Identidad técnica `vuelo_id = periodo × 10⁷ + línea del CSV`: estable, reproducible y reversible al archivo de origen, porque la clave de negocio no es única.
2. ETL hasta el staging y ELT dentro de PostgreSQL, con las reglas en SQL versionado.
3. Construcción de cada mes en una tabla nueva y sustitución atómica con `ATTACH PARTITION`: repetir no duplica e interrumpir no deja medio mes.
4. Medidas en `smallint`, después de afirmar que todos los minutos y millas son enteros.
5. SCD2 sin solapes garantizado por una restricción EXCLUDE.
6. Miembro desconocido en cada dimensión de catálogo, para que ninguna fila se pierda por una clave sin resolver (el lote de carga no lo necesita, porque cada hecho conoce su archivo).
7. Agregados con numeradores y denominadores aditivos, medianas precalculadas aparte y un agregado de segmentos para los filtros del tablero.
8. Huellas de dependencias en cada capa y en cada exportación, para saber siempre qué está vigente (sección 5).
9. Protección del entorno: el ETL rechaza el puerto 5432 (el PostgreSQL instalado en Windows) y cualquier host no local, ignora `PGHOST` y `PGPORT`, y cada sesión que escribe comprueba primero el marcador de instancia `bts-grupo3-docker`.

## 4. Almacenamiento

| Elemento | Dónde vive | Tamaño |
|---|---|---|
| 132 CSV originales | Carpeta configurada en `raw_csv` (fuera del repositorio) | 28,0 GiB |
| Staging en archivos | `resultados/staging/` (no se versiona) | 7,6 GB |
| Base `bts_vuelos` | Volumen Docker `bts_pgdata` | 76–78 GB (curado 37,4 GB, staging 24,0 GB, hechos 13,3 GB, agregados 3,2 GB) |
| Exportaciones | `salidas/` (no se versiona) | 8,1 GB en Parquet y CSV.gz |
| Respaldo lógico | Fuera del repositorio (`pg_dump -Fd`, zstd) | 16,4 GB |

## 5. Control de dependencias e idempotencia

Saber que un paso «ya se ejecutó» no alcanza para saber si su resultado sigue siendo correcto. Si cambia una regla, la identidad, una referencia o una dimensión, la cantidad de filas puede quedar igual y aun así los valores cambian. Por eso cada materialización registra en `control.transformacion_periodo.huella_dependencias`, o en el manifiesto de la exportación, el SHA-256 de todo aquello de lo que depende, y es vigente solo si esa huella coincide con la recalculada en el momento (`src/bts_etl/dependencias.py`).

| Capa | Huella = SHA-256 de | Granularidad |
|---|---|---|
| Staging (archivos) | SHA del CSV + versión de reglas QC + SHA del código de staging + versión de configuración (clave de idempotencia) | Periodo |
| Staging (base) | Clave de idempotencia de la carga vigente (`control.carga_periodo`) | Periodo |
| Referencias | SHA de los 20 catálogos + contenido de `ref.calendario_dia`, `ref.aeropuerto_zona` y `ref.motivo_exclusion` | Global |
| Identidad | Contenido de `curado.identidad_fila` de ese periodo | Periodo |
| Curado | Staging + identidad + referencias + reglas RD + `VERSION_LOGICA` de `20_curado_periodo.sql` y de `07_curado.sql` | Periodo |
| Dimensiones | Contenido de las 9 dimensiones | Global |
| Hechos | Huella vigente del curado + dimensiones + `VERSION_LOGICA` de `40_hechos_periodo.sql` | Periodo |
| Agregados | Huellas de los hechos de todos los periodos + dimensiones + `VERSION_LOGICA` de `50_agregados.sql` | Global |
| Parquet descriptivo y predictivo | Huella del curado + definición de la vista (`pg_get_viewdef`) + versión del esquema de exportación | Periodo |
| Exportación BI | Huella de agregados + dimensiones + definiciones de las vistas exportadas + versión del esquema | Global |

`VERSION_LOGICA` es una línea de cabecera de cada plantilla SQL que se cambia solo cuando cambia la semántica del resultado, no por comentarios ni optimizaciones; una prueba unitaria exige que exista. La invalidación es en cascada y se comprobó con pruebas de regresión:

- Si un CSV cambia, cambia la clave del staging y `staging` lo reprocesa. Además, `cargar-todo` se niega a cargar un staging cuyo CSV cambió de tamaño; con `--verificar-raw` compara también el SHA-256 y exige que el CSV y sus metadatos existan.
- Un staging recargado invalida solo el curado de ese mes; después sus hechos y luego los agregados y las exportaciones que dependen de él.
- Cambiar la versión de reglas o una `VERSION_LOGICA` invalida todos los periodos de esa capa; un cambio de identidad, solo los periodos cuyas filas cambiaron; un cambio de referencias, todo el curado; un cambio de dimensiones, todos los hechos.
- Los agregados no se construyen hasta que todos los periodos con staging tengan hechos vigentes, y las exportaciones `bi` y `hechos` informan como problema cualquier periodo de curado o hechos que haya dejado de estar vigente.

Cada periodo es una transacción: se construye en una tabla nueva y la publicación se serializa con un candado consultivo, de modo que una interrupción deja la partición anterior intacta. Un periodo solicitado sin insumo vigente se informa como `insumo_faltante` y el comando termina con código distinto de 0; nunca se omite en silencio. Al relanzar sin `--forzar` se procesan solo los periodos no vigentes, y `ejecutar.py estado-capas` muestra la vigencia de cada capa.

Las materializaciones construidas antes de que existieran las huellas se registraron con `ejecutar.py sellar --capa curado` y `ejecutar_exportar.py <consumidor> --verificar-sellar`, que solo sellan si el contenido real coincide con lo registrado; si no, el periodo se reprocesa.

## 6. Relación con CRISP-DM y con los demás roles

| Fase | Aporte de Data Engineering | Responsable del contenido analítico |
|---|---|---|
| Business Understanding | Requisitos técnicos y restricciones: volumen (28 GiB, 66,8 millones de filas), capacidad del equipo, separación del PostgreSQL ya instalado, necesidades de consumo de cada rol | Data Administrator (objetivos, KPIs, preguntas de negocio) |
| Data Understanding | Inventario y SHA-256 de los 132 archivos, perfil técnico, controles Q01–Q15 y C01–C12 por archivo, identidad global | Data Administrator (diccionario e informe de calidad) y Data Analyst descriptivo (EDA) |
| Data Preparation | Staging, curado con RD01–RD14, poblaciones, derivadas, calendario, zonas horarias, catálogos, clima piloto, datasets publicados | Data Administrator (reglas y contrato) |
| Modeling | Implementación física del modelo dimensional: DDL, claves, restricciones, particiones, carga e índices; dataset predictivo con banderas | BI Analyst (diseño del modelo) y Data Analyst predictivo (modelos) |
| Evaluation | Pruebas, reconciliaciones, controles globales, validaciones TC13–TC17 del modelo físico | Data Analyst predictivo (matriz de confusión) y BI Analyst (aceptación del tablero) |
| Deployment | Docker Compose, PostgreSQL, vistas de consumo, exportaciones con manifiestos, repositorio y manual técnico | BI Analyst (tablero en Looker Studio) |

Data Engineering no define las reglas de negocio, los KPIs ni el diseño del modelo: los implementa. Las reglas y poblaciones son del Data Administrator, el diseño del modelo dimensional y los indicadores K12–K22 del BI Analyst, y las columnas de consumo de las especificaciones de los Data Analysts. Las decisiones físicas (tipos, claves, particiones, índices, carga, publicación e infraestructura) sí son de Data Engineering.
