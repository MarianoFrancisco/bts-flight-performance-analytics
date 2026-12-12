# Manual técnico de instalación y operación

Este manual explica cómo usar, reproducir y operar la solución de Data Engineering. Hay varias formas de trabajar con ella y no todas necesitan instalar algo: para analizar alcanza con los archivos exportados, mientras que para tener la base completa en SQL hay que levantar PostgreSQL con Docker y después ejecutar el ETL o restaurar un respaldo. Los comandos están pensados para PowerShell, en una sola línea, y se ejecutan desde la carpeta `data-engineer` del repositorio, salvo que se indique otra cosa. Las rutas de ejemplo (`C:\ruta\...`) se reemplazan por las de cada equipo.

## 1. Escenarios de uso

| Escenario | Para qué sirve | Requiere |
|---|---|---|
| A. Usar los datasets exportados | Análisis descriptivo, predictivo o tablero | Python con pyarrow o DuckDB, o una herramienta que lea Parquet o CSV.gz |
| B. Instalación desde cero | Preparar un equipo para ejecutar el ETL | Python 3.13, Docker Desktop, cliente `psql` 17 |
| C. PostgreSQL vacío con Docker | Tener la estructura de la base (esquemas, tablas, vistas) | Docker Desktop |
| D. Prueba con enero de 2011 | Comprobar el ETL completo con un mes | B + C + el CSV de enero de 2011 |
| E. Procesamiento histórico completo | Reconstruir la base con los 132 meses | B + C + los 132 CSV, unos 130 GB libres |
| F. Restauración desde un respaldo lógico | Tener la base completa sin reprocesar | C en modo restauración + un respaldo |
| G. Base existente | Consultar, verificar o exportar desde una base ya cargada | Conexión a la base del proyecto |

Docker Compose levanta la infraestructura y crea la estructura de la base, pero el contenedor no trae datos: los 66,8 millones de registros se cargan con el ETL (escenario E) o restaurando un respaldo (escenario F).

## 2. Requisitos

| Elemento | Versión probada | Uso |
|---|---|---|
| Sistema operativo | Windows 11 con WSL2 (sirve también Linux o macOS con Docker) | — |
| Docker Desktop / Engine / Compose | 4.102.0 / 29.10.1 / 5.8.1 | PostgreSQL del proyecto |
| Imagen | `postgres:17.4` | Servidor |
| Python | 3.13 (biblioteca estándar) | ETL completo |
| Entorno `.venv` | `requirements.txt`: pyarrow 26.0.1, duckdb 2.0.1, tzdata | Exportar y verificar Parquet |
| Cliente `psql` | 17 | Carga y transformaciones |
| Bash (Git Bash o WSL) | — | `herramientas/ejecutar_cadena.sh` y la prueba integral |
| Hardware de referencia | 8 núcleos, 32 GB de RAM (6 CPU y 11,7 GiB asignados a WSL2) | — |

| Espacio necesario | Tamaño aproximado |
|---|---|
| 132 CSV originales | 28 GiB (3,1 GiB en los ZIP de BTS) |
| Staging en archivos | 7,6 GB |
| Base completa en el volumen de Docker | 80 GB de datos + 8 GB de WAL y temporales |
| Exportaciones Parquet y CSV.gz | 8,1 GB |
| Restauración desde el respaldo | 16,4 GB del respaldo + unos 90 GB en el disco de Docker |

El ETL tiene un freno de capacidad: ninguna carga o transformación empieza si la unidad donde crece la base queda por debajo del margen configurado (40 GB por defecto, sección `[capacidad]`). Ese freno no debe desactivarse para forzar una ejecución.

## 3. Instalación y configuración (escenario B)

1. Instalar WSL2 y Docker Desktop. En Docker Desktop conviene ubicar el disco de datos en una unidad con espacio suficiente (*Settings > Resources > Advanced > Disk image location*).
2. Instalar Python 3.13 y el cliente de PostgreSQL 17 (alcanza con `psql`).
3. Crear el entorno de exportación:

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Después se copian las plantillas de configuración y se completan. Ninguno de estos archivos se sube al repositorio (`.gitignore` los excluye):

```powershell
Copy-Item config\local.toml.example config\local.toml
```
```powershell
Copy-Item docker\.env.example docker\.env
```

| Archivo | Qué se completa |
|---|---|
| `docker/.env` | `POSTGRES_PASSWORD` con una contraseña propia; `PG_HOST_PORT` si 5433 está ocupado; `BTS_INIT_MODO` (`ddl` o `restauracion`) |
| `config/local.toml` | `raw_csv` (carpeta de los 132 CSV), `pgpassfile` (archivo de contraseñas fuera del repositorio), `psql` si no está en el PATH, `[capacidad]` |
| Archivo pgpass | Una línea `127.0.0.1:5433:*:bts_etl:<contraseña>`, la misma de `docker/.env` |

También se pueden usar variables de entorno: `BTS_RAW_CSV`, `BTS_REPO_EQUIPO`, `BTS_PSQL`, `BTS_DOCKER_ENV` (archivo de variables de Docker fuera del repositorio) y `PGPASSFILE`. La configuración técnica versionada está en `config/pipeline.toml`, `config/reglas_calidad.toml` y `config/postgres/proyecto.conf`. El ETL lee los contratos y catálogos incluidos en las secciones de la entrega; `repo_equipo = "../.."` resuelve su raíz desde el componente de ingeniería.

## 4. Datos originales

Los 132 CSV no están en el repositorio por su tamaño. Hay dos formas de obtenerlos:

| Fuente | Enlace | Contenido |
|---|---|---|
| BTS TranStats (fuente oficial) | https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FGJ | Descarga de un mes por vez, con todos los campos; los ZIP que usamos son los archivos mensuales preempaquetados que publica BTS |
| Copia de los archivos usados por el grupo | Carpeta de Google Drive: https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing | `BTS_Originales_2011_2021.zip` (3.346.250.526 bytes): los 132 ZIP mensuales tal como se descargaron de BTS, en una carpeta por año (2011 a 2021), sin recomprimir, con `manifiesto_zip_bts_132.csv` y un `LEEME.md` |

Cada ZIP de BTS se llama `On_Time_Reporting_Carrier_On_Time_Performance_1987_present_AAAA_M.zip` y contiene el CSV `On_Time_Reporting_Carrier_On_Time_Performance_(1987_present)_AAAA_M.csv` y el `readme.html` de BTS. El ETL espera los 132 CSV juntos en una carpeta, que se indica en `raw_csv` de `config/local.toml`. Con `BTS_Originales_2011_2021.zip`, primero se extrae ese archivo (queda una carpeta por año) y luego se extraen los 132 ZIP mensuales en la carpeta de los CSV (el `readme.html` es el mismo en todos):

```powershell
Get-ChildItem C:\ruta\originales -Recurse -Filter *.zip | ForEach-Object { Expand-Archive $_.FullName -DestinationPath C:\ruta\raw_csv -Force }
```

Para comprobar que los archivos son exactamente los que procesamos, se comparan con el inventario de `manifiestos/manifiesto_raw_132.json` (tamaño y SHA-256 de cada CSV). El comando calcula el SHA-256 de los 132 y termina con código 1 si alguno falta o no coincide:

```powershell
python -I -B herramientas/verificar_raw.py
```

Los ZIP también se pueden comprobar antes de extraerlos con `manifiestos/manifiesto_zip_bts_132.csv`, que registra el SHA-256 de cada ZIP y del CSV que contiene (`Get-FileHash <zip> -Algorithm SHA256`). Una descarga nueva desde BTS podría empaquetarse distinto aunque el CSV sea el mismo; lo que debe coincidir siempre es el SHA-256 del CSV. Con los CSV verificados, el ETL se ejecuta como se explica en las secciones 8 (un mes) y 9 (los 132 meses).

## 5. Usar los datasets exportados (escenario A)

Los datos procesados se distribuyen de dos formas, con los mismos datos (detalle en `docs/datasets.md`):

| Paquete | Enlace | Uso |
|---|---|---|
| Datos de consumo (4,58 GiB, solo Parquet) | Carpeta `data/` del repositorio del grupo: https://github.com/mromer08/data-analysis-project/tree/main/data | Analizar y construir el tablero |
| `Data_Engineering_Grupo_3.zip` (7,55 GiB) | Carpeta de Google Drive: https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing | Todo el modelo dimensional, incluidos los hechos, y CSV.gz |

La carpeta `data/` y el paquete completo traen un `README.md` con ejemplos de lectura y `manifiestos/SHA256SUMS` para comprobar los archivos antes de usarlos.

## 6. PostgreSQL con Docker (escenario C)

```powershell
docker compose --env-file docker\.env -f docker\docker-compose.yml up -d
```
```powershell
docker compose --env-file docker\.env -f docker\docker-compose.yml ps
```

El contenedor `bts_postgres` publica el puerto solo en `127.0.0.1` y guarda los datos en el volumen con nombre `bts_pgdata`. Con `BTS_INIT_MODO=ddl`, la primera vez que el volumen está vacío `docker/initdb/00_inicializar.sh` crea la estructura completa desde `sql/ddl` y el marcador de instancia `bts-grupo3-docker`, que el ETL exige antes de escribir. El servicio tiene un *healthcheck* con `pg_isready`, se reinicia solo (`restart: unless-stopped`) y toma la configuración del servidor de `config/postgres/proyecto.conf`. El envoltorio `herramientas/compose.ps1` hace lo mismo leyendo el archivo de variables desde `BTS_DOCKER_ENV`, `config/local.toml` o `docker/.env`, y se niega a ejecutar `down -v`.

| Acción | Comando | Efecto sobre los datos |
|---|---|---|
| Detener | `docker compose --env-file docker\.env -f docker\docker-compose.yml stop` | Se conservan |
| Iniciar | `docker compose --env-file docker\.env -f docker\docker-compose.yml start` | Se conservan |
| Recrear el contenedor | `docker compose --env-file docker\.env -f docker\docker-compose.yml down` y luego `up -d` | Se conservan (el volumen no se borra) |
| Borrar el volumen | `docker compose ... down -v` o `docker volume rm bts_pgdata` | Se pierde la base. No usar |

## 7. Scripts SQL y orden de ejecución

Todos los scripts son los que usa el ETL; no hay una versión aparte para la entrega. El esquema se crea con `sql/ddl`, la carga se hace con `COPY` desde Python y las transformaciones son plantillas de `sql/transformacion` que Python completa con el periodo y ejecuta con `psql`, cada una en su transacción.

### Creación de la base (`sql/ddl`)

La base `bts_vuelos` y el usuario los crea la imagen oficial de PostgreSQL a partir de `docker/.env` (`POSTGRES_DB`, `POSTGRES_USER`). Con `BTS_INIT_MODO=ddl`, `docker/initdb/00_inicializar.sh` ejecuta los scripts en este orden; fuera de Docker, el mismo orden lo aplica `python -I -B ejecutar.py bd-inicializar`.

| Orden | Script | Contenido |
|---|---|---|
| 1 | `01_esquemas.sql` | Esquemas por capa: `control`, `calidad`, `staging`, `ref`, `curado`, `dw`, `publica`, `clima` |
| 2 | `02_control.sql` | Procedencia, ejecuciones, cargas, transformaciones, marcador de instancia y función `control.afirmar` |
| 3 | `03_calidad.sql` | Reglas, resultados por periodo, hallazgos (particionados) y controles globales |
| 4 | `04_staging.sql` | `staging.vuelos` (109 campos + linaje), particionada por LIST de periodo; generado desde `src/bts_etl/esquema.py` |
| 5 | `05_semillas_calidad.sql` | Catálogo de reglas Q01–Q15 y C01–C12 |
| 6 | `06_ref.sql` | Catálogos BTS, calendario, festivos, zonas IANA, motivos de exclusión |
| 7 | `07_curado.sql` | `curado.vuelo` (LIST por periodo), tablas de identidad y funciones de las reglas |
| 8 | `08_dw.sql` | Dimensiones, hechos (RANGE por `vuelo_id`), agregados, claves primarias y foráneas, `EXCLUDE` y tablas plantilla |
| 9 | `09_publica.sql` | Vistas de consumo y de KPI (generado desde los contratos con `ejecutar.py publica-generar`; incluye `09_publica_fijo.sql`) |
| 10 | `10_clima.sql` | Esquema del piloto climatológico |
| 11 | `90_marcador_docker.sql` | Marcador `bts-grupo3-docker` |

Las restricciones (PK, FK, UNIQUE, CHECK, EXCLUDE) se declaran en el mismo DDL. Las particiones de cada mes no se crean aquí: las crea la carga o la transformación de ese mes.

### Carga mediante COPY

La carga de cada mes la ejecuta `python -I -B ejecutar.py cargar-todo --periodos AAAAMM` (`cargar_todo` en `src/bts_etl/orquestador.py`, que llama a `cargar_periodo` de `src/bts_etl/cargador_pg.py`). Para cada mes se genera un script `carga_AAAAMM.sql`, se verifica el SHA-256 del staging justo antes y se ejecuta con `psql -1`, es decir, todo o nada. `sql/carga/ejemplo_carga_copy_201101.sql` es un script real de enero de 2011 con las rutas reemplazadas por un marcador. Sus pasos son: comprobar el marcador de instancia, registrar el archivo fuente y la ejecución, crear la partición del mes si no existe, vaciarla y cargar las filas con `\copy staging.vuelos (...) FROM ...`, cargar los hallazgos fila a fila y los resultados por regla, y afirmar que filas cargadas = filas esperadas; si no, la transacción se revierte completa. Usamos `COPY` y no `INSERT` porque es el mecanismo de carga masiva de PostgreSQL: en enero de 2011 cargó las 494.400 filas en unos 8 segundos. `sql/verificacion/` tiene las comprobaciones de una carga (`01_verificar_carga_periodo.sql`), las globales y las de las claves repetidas.

### Transformaciones (`sql/transformacion`)

| Orden | Plantilla | Comando | Alcance |
|---|---|---|---|
| 1 | `10_identidad_global.sql` | `ejecutar.py identidad` | Todo el staging (identidad entre archivos) |
| 2 | `20_curado_periodo.sql` | `ejecutar.py curar --periodos ...` | Un mes por transacción |
| 3 | `30_dimensiones.sql` | `ejecutar.py dimensiones` | Global |
| 4 | `40_hechos_periodo.sql` | `ejecutar.py hechos --periodos ...` | Un mes por transacción |
| 5 | `50_agregados.sql` | `ejecutar.py agregados` | Global (requiere hechos vigentes en todos los meses cargados) |
| 6 | `60_calidad_global.sql` | `ejecutar.py calidad-global` | Controles CG01–CG20 |

Antes de la identidad se cargan las referencias (`ejecutar.py referencias`) y se calculan las zonas horarias (`ejecutar.py zonas`). `herramientas/ejecutar_cadena.sh` ejecuta, en orden, referencias, carga, zonas, identidad, curado, dimensiones, hechos, agregados y controles globales, y exige indicar el alcance (`--periodos` o `--todos`), para que una prueba de un mes nunca dispare los 132.

### Exportaciones y consultas

Las exportaciones leen las vistas de `publica` y las tablas de `dw` con `COPY ... TO STDOUT` y las escriben en Parquet y CSV.gz con `ejecutar_exportar.py` (entorno `.venv`): `descriptivo`, `predictivo`, `bi` y `hechos`. `sql/consultas/` trae consultas de ejemplo (`ejemplos.sql`), las validaciones TC13–TC17 del modelo físico (`validacion_modelo.sql`) y el SQL de referencia de poblaciones y KPIs para PostgreSQL y para DuckDB (`poblaciones_y_kpis.sql`, `poblaciones_y_kpis_duckdb.sql`), descritos en `docs/poblaciones_e_indicadores.md`.

## 8. Prueba con enero de 2011 (escenario D)

Con el contenedor en modo `ddl` y el CSV de enero de 2011 en la carpeta de `raw_csv`:

```powershell
python -I -B ejecutar.py staging --periodos 201101
```
```powershell
python -I -B ejecutar.py bd-inicializar --marcar-instancia-docker
```
```powershell
bash herramientas/ejecutar_cadena.sh --periodos 201101
```
```powershell
.venv\Scripts\python.exe -I -B ejecutar_exportar.py descriptivo --periodos 201101
```

El resultado esperado es staging, curado y hechos con 494.400 filas, B = 494.400, R = 474.302 y los 20 controles globales cumplidos. Para una prueba completamente aislada, con su propia base y carpetas y verificaciones que terminan con error si algo no se cumple, está `bash herramientas/prueba_integral_docker.sh`.

## 9. Procesamiento histórico completo (escenario E)

```powershell
python -I -B ejecutar.py limpiar
```
```powershell
python -I -B ejecutar.py staging --omitir-limpieza --periodos 201101 201102 201103
```

El staging se lanza por grupos de meses (en nuestra máquina usamos 6 procesos en paralelo, cada uno con su lista de periodos, y tardó 42 minutos). Después:

```powershell
bash herramientas/ejecutar_cadena.sh --todos
```
```powershell
.venv\Scripts\python.exe -I -B ejecutar_exportar.py descriptivo
```

Luego se exportan `predictivo`, `bi` y `hechos` con el mismo comando. Del curado en adelante el proceso completo tomó unas 2 horas. Si la cadena se interrumpe, se relanza con `--desde <paso>` y solo procesa lo que no está vigente.

## 10. Restauración desde un respaldo lógico (escenario F)

La base del proyecto tiene un respaldo lógico con `pg_dump` en formato directorio (`-Fd`, compresión zstd), de 16,4 GB, hecho con PostgreSQL 17.4. No está en el repositorio ni en los paquetes de datos, no contiene roles ni contraseñas y se comparte solo a pedido; es una alternativa opcional para no reprocesar el histórico. Con ese respaldo, o con uno nuevo hecho según la sección 12:

1. En `docker/.env`, poner `BTS_INIT_MODO=restauracion` antes del primer `up` (si el volumen ya se inicializó en modo `ddl`, hay que usar otro volumen).
2. Levantar el contenedor (sección 6).
3. Restaurar con 4 procesos (en nuestra máquina tardó unos 45 minutos):

```powershell
pg_restore -h 127.0.0.1 -p 5433 -U bts_etl -d bts_vuelos -j 4 --exit-on-error C:\ruta\al\respaldo
```

4. Marcar la base como la del contenedor y actualizar estadísticas:

```powershell
psql -h 127.0.0.1 -p 5433 -U bts_etl -d bts_vuelos -c "DELETE FROM control.instancia; INSERT INTO control.instancia (id, descripcion) VALUES ('bts-grupo3-docker', 'Contenedor restaurado');"
```
```powershell
vacuumdb -h 127.0.0.1 -p 5433 -U bts_etl -d bts_vuelos --analyze-only -j 4
```

5. Comprobar: `python -I -B ejecutar.py estado-capas` debe mostrar 132 periodos vigentes en curado y hechos, y `SELECT count(*) FROM dw.fact_vuelos;` debe devolver 66.794.677.

## 11. Base existente, verificación y diagnóstico (escenario G)

Si la base ya está cargada, alcanza con configurar `config/local.toml` y el archivo pgpass, y comprobar el estado:

```powershell
python -I -B ejecutar.py estado-capas
```
```powershell
python -I -B herramientas/consulta.py "SELECT count(*) FROM dw.fact_vuelos"
```

Las exportaciones vigentes no se regeneran: `ejecutar_exportar.py <consumidor>` compara la huella de dependencias y el SHA-256 y solo vuelve a escribir lo que cambió. Para verificar sin escribir:

```powershell
.venv\Scripts\python.exe -I -B ejecutar_exportar.py bi --verificar
```

| Qué revisar | Cómo |
|---|---|
| Vigencia de las capas | `python -I -B ejecutar.py estado-capas` |
| Controles globales | `python -I -B ejecutar.py calidad-global` (termina con error si incumple un control de clase error); resultados en `calidad.control_global` |
| Calidad por mes | `calidad.resultado_regla` y `calidad.hallazgo` (fila a fila) |
| Integridad de los CSV | `herramientas/verificar_raw.py` (los 132) o `cargar-todo --verificar-raw` al cargar |
| Integridad de las exportaciones | `ejecutar_exportar.py descriptivo|predictivo|bi|hechos --verificar` |
| Pruebas unitarias | `python -I -B -m unittest discover -s tests` (no requieren base ni datos) |
| Pruebas de integración | `.venv\Scripts\python.exe -I -B -m unittest discover -s tests\integracion` (crean la base aislada `bts_pruebas` en el contenedor) |
| Estado del contenedor | `docker compose ... ps` (debe decir *healthy*) y `docker logs --tail 50 bts_postgres` |
| Recursos durante una carga | `docker stats bts_postgres --no-stream` y el espacio libre de la unidad del disco de Docker |
| Registros de cada ejecución | `resultados/logs/` y `resultados/control/` (no se versionan) |

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `CapacidadInsuficiente` | La unidad de la base está por debajo del margen | Liberar espacio; no bajar el margen para forzar |
| `instancia del proyecto verificada` falla | La base no tiene el marcador (no es la del proyecto) | Revisar puerto y base; en una base nueva, `bd-inicializar --marcar-instancia-docker` |
| Conexión rechazada al puerto 5433 | Contenedor detenido u otro servicio en el puerto | `docker compose ... ps`; cambiar `PG_HOST_PORT` |
| Error de autenticación | El pgpass no coincide con `docker/.env` | Revisar la línea del pgpass y `PGPASSFILE` |
| `raw_modificado` al cargar | El CSV cambió desde que se generó su staging | Volver a ejecutar `staging` de ese mes |
| `insumo_faltante` o capa no vigente | Falta un paso previo o cambió un insumo | `estado-capas` y relanzar el paso indicado |
| Un mes falla a mitad de carga | Se revierte completo (una transacción por mes) | Corregir la causa y relanzar; los meses vigentes se omiten |

El ETL protege el entorno: rechaza el puerto 5432 y cualquier host que no sea local antes de conectar, ignora `PGHOST` y `PGPORT`, y cada sesión que escribe comprueba primero el marcador de instancia.

## 12. Respaldo, recuperación y persistencia

El volumen `bts_pgdata` sobrevive a detener, reiniciar y recrear el contenedor; lo comprobamos con `herramientas/prueba_persistencia_docker.ps1` (stop/start, restart y down sin `-v` seguido de up, con el mismo conteo de filas, la misma huella de control y el mismo acceso desde el ETL). Para un respaldo lógico nuevo:

```powershell
pg_dump -h 127.0.0.1 -p 5433 -U bts_etl -d bts_vuelos -Fd -j 4 --compress=zstd:3 -f C:\ruta\respaldos\bts_vuelos_AAAAMMDD
```

Si se pierde la base, hay dos caminos: restaurar el respaldo (sección 10) o reconstruirla con el ETL desde los CSV (sección 9). La reconstrucción es determinista: las claves, las poblaciones y los indicadores salen iguales. Conviene no lanzar procesos pesados en el equipo mientras se reinicia el contenedor (ver la observación operativa en `evaluacion_tecnica.md`).

## 13. Mantenimiento

Para agregar un mes nuevo se ejecuta el staging de ese periodo y la cadena con `--periodos`; los agregados y las exportaciones afectadas se recalculan porque cambian sus huellas. Si cambia una regla de negocio, se actualiza la versión de reglas o la `VERSION_LOGICA` de la plantilla y se relanza la cadena: solo se reprocesa lo que depende del cambio. No hace falta mantenimiento manual de la base más allá de un `ANALYZE` después de restauraciones grandes, y los discos virtuales de Docker no deben compactarse ni modificarse a mano.
