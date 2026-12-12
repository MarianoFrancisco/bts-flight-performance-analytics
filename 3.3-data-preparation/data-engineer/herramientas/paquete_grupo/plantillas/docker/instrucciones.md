# PostgreSQL con Docker (opcional)

Docker solo hace falta si se quiere la base completa en SQL. Para analizar, basta con los archivos de `datos/`.

Requisitos: Docker Desktop con contenedores Linux (en Windows, con backend WSL2), unos 120 GB libres en el disco de Docker si se va a cargar el histórico completo, y el cliente `psql` 17 (viene con PostgreSQL o dentro del contenedor). Todos los comandos se ejecutan desde la carpeta raíz del paquete y están en una sola línea para poder pegarlos en PowerShell.

## 1. Usar solo los archivos

No se necesita Docker. Los ejemplos con Python y DuckDB están en el `README.md`.

## 2. Consultar el modelo dimensional sin PostgreSQL

DuckDB lee los Parquet de `datos/modelo_dimensional/` y permite unir hechos y dimensiones en SQL. Los CSV.gz de dimensiones, agregados e indicadores sirven para cargarlos en otra herramienta (BigQuery, Looker Studio, Excel). `fact_vuelos` solo viene en Parquet por su tamaño.

## 3. Levantar PostgreSQL vacío con Docker

Primero se crea el archivo de variables a partir de la plantilla, con una contraseña propia. El archivo `.env` no se comparte ni se sube al repositorio.

```powershell
Copy-Item docker\.env.example docker\.env
```

Después de editar `POSTGRES_PASSWORD` en `docker\.env`, se levanta el contenedor y se revisa su estado:

```powershell
docker compose --env-file docker\.env -f docker\docker-compose.yml up -d
```

```powershell
docker compose --env-file docker\.env -f docker\docker-compose.yml ps
```

Con `BTS_INIT_MODO=ddl`, la primera vez se crean la base `bts_vuelos`, los esquemas (`staging`, `curado`, `dw`, `publica`, `ref`, `control`, `calidad`, `clima`), las tablas y las vistas, pero **vacías**. Levantar el contenedor no carga los 66,8 millones de registros: para eso se usa el punto 4 o el 5. La conexión es `host=127.0.0.1 port=5433 dbname=bts_vuelos user=bts_etl`, con la contraseña del `.env`:

```powershell
psql -h 127.0.0.1 -p 5433 -U bts_etl -d bts_vuelos
```

Detener y volver a iniciar sin perder datos (el volumen `bts_pgdata` se conserva):

```powershell
docker compose --env-file docker\.env -f docker\docker-compose.yml stop
```

```powershell
docker compose --env-file docker\.env -f docker\docker-compose.yml start
```

No hay que usar `docker compose down -v` ni `docker volume rm bts_pgdata`: esos comandos borran la base.

## 4. Restaurar la base completa desde el respaldo lógico

El respaldo no viene en este paquete. Es un `pg_dump` en formato directorio (`-Fd`, compresión zstd) de unos 16,4 GB, hecho con PostgreSQL 17.4, que se comparte por separado a quien lo pida. La restauración necesita unos 90 GB libres en el disco de Docker y en el equipo de referencia tardó unos 45 minutos con 4 procesos. El contenedor debe crearse vacío, con `BTS_INIT_MODO=restauracion` en el `.env` **antes** del primer `up` (si ya se levantó en modo `ddl`, hay que usar otro volumen). Luego, con el respaldo copiado en una carpeta local:

```powershell
pg_restore -h 127.0.0.1 -p 5433 -U bts_etl -d bts_vuelos -j 4 --exit-on-error C:\ruta\al\respaldo\bts_vuelos_20261211_0719
```

Al terminar, la base conserva el marcador de instancia con el que se hizo el respaldo. Para que el ETL la acepte como contenedor, se fija el marcador y se actualizan las estadísticas:

```powershell
psql -h 127.0.0.1 -p 5433 -U bts_etl -d bts_vuelos -c "DELETE FROM control.instancia; INSERT INTO control.instancia (id, descripcion) VALUES ('bts-grupo3-docker', 'Contenedor restaurado');"
```

```powershell
vacuumdb -h 127.0.0.1 -p 5433 -U bts_etl -d bts_vuelos --analyze-only -j 4
```

Para comprobar, `SELECT count(*) FROM dw.fact_vuelos;` debe devolver 66.794.677.

## 5. Reconstruir la base con el ETL

Requiere los 132 CSV originales de BTS (2011–2021), Python 3.13 y la carpeta `data-engineer/` del repositorio del proyecto: el ETL lee los contratos de los demás roles desde las carpetas vecinas del repositorio, así que se ejecuta desde allí y no desde este paquete. El procedimiento completo, con la verificación de los CSV originales, está en `data-engineer/docs/manual_tecnico.md`. La ruta de los CSV y del archivo de contraseñas se configura en `config/local.toml`, copiando `config/local.toml.example`. Con el contenedor levantado en modo `ddl`, la prueba de un mes es:

```powershell
python -I -B ejecutar.py staging --periodos 201101
```

```powershell
python -I -B ejecutar.py bd-inicializar --marcar-instancia-docker
```

Luego `bash herramientas/ejecutar_cadena.sh --periodos 201101`, que ejecuta en orden referencias, carga, zonas, identidad, curado, dimensiones, hechos, agregados y controles globales. Para el histórico completo se usa `--todos`; en el equipo de referencia (8 núcleos, 32 GB de RAM) el proceso completo tomó unas 3 horas.

## Configuración del servidor

`config/postgres/proyecto.conf` tiene los parámetros usados (`shared_buffers` 2 GB, `work_mem` 128 MB, `max_wal_size` 8 GB, `wal_level` minimal para cargas con COPY). Están pensados para un equipo de 32 GB de RAM; en uno con menos memoria conviene bajar `shared_buffers` y `maintenance_work_mem`.
