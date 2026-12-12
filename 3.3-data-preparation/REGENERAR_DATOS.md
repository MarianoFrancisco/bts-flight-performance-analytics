# Regeneración de la base y los datasets

El SQL define los esquemas, tablas, reglas de transformación, hechos, dimensiones y agregados. El pipeline Python lee los CSV originales, ejecuta la carga COPY y exporta las tablas a Parquet.

## Datos y entorno

Los archivos de origen, los datasets y la imagen Docker se encuentran en la [carpeta del proyecto en Google Drive](https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing). `BTS_Originales_2011_2021.zip` contiene los ZIP mensuales de BTS; `Data_Engineering_Grupo_3.zip` contiene las exportaciones de datos.

Trabajar desde `data-engineer/` dentro de esta sección. Se utilizan Python 3.13, Docker Compose, cliente psql 17 y Bash. El procesamiento histórico completo requiere aproximadamente 130 GB libres según la configuración del pipeline.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
source .venv/bin/activate
cp docker/.env.example docker/.env
cp config/local.toml.example config/local.toml
```

En Windows, utilizar `.venv\Scripts\python.exe` y los comandos equivalentes de PowerShell. Completar `docker/.env` con la contraseña y `config/local.toml` con la carpeta de CSV, la ruta del repositorio y el archivo pgpass. Los 132 CSV mensuales y `readme.html` deben estar en la carpeta configurada como `raw_csv`.

## Construcción desde los originales

```bash
docker compose --env-file docker/.env -f docker/docker-compose.yml up -d
python3 -I -B ejecutar.py bd-inicializar --marcar-instancia-docker
python3 -I -B herramientas/verificar_raw.py
for anio in {2011..2021}; do
  for mes in {01..12}; do
    python3 -I -B ejecutar.py staging --periodos "${anio}${mes}"
  done
done
bash herramientas/ejecutar_cadena.sh --todos
```

La cadena carga referencias y staging, calcula identidad global, aplica el curado y construye dimensiones, hechos, agregados y controles. Para procesar un único mes, usar `staging --periodos 201101` y `ejecutar_cadena.sh --periodos 201101`.

## Exportación Parquet

Con PostgreSQL cargado y las capas vigentes:

```bash
.venv/bin/python -I -B ejecutar_exportar.py descriptivo
.venv/bin/python -I -B ejecutar_exportar.py predictivo
.venv/bin/python -I -B ejecutar_exportar.py bi
.venv/bin/python -I -B ejecutar_exportar.py hechos
```

Los destinos se definen en `config/pipeline.toml`: `salidas/parquet/` para datasets por consumidor y `salidas/bi/` para objetos BI. El exportador escribe los manifiestos de integridad junto con los archivos.

```bash
.venv/bin/python -I -B ejecutar_exportar.py descriptivo --verificar
.venv/bin/python -I -B ejecutar_exportar.py predictivo --verificar
.venv/bin/python -I -B ejecutar_exportar.py bi --verificar
python3 -I -B ejecutar.py estado-capas
```

## Uso de la imagen Docker

La imagen PostgreSQL del proyecto está disponible en [Docker Hub: marianocamposeco/postgres](https://hub.docker.com/r/marianocamposeco/postgres). Las etiquetas y las instrucciones de la imagen se consultan en ese repositorio.

Para una imagen distribuida como archivo `.tar`, cargar el archivo descargado de Drive:

```bash
docker load --input /ruta/al/archivo_imagen.tar
```

Usar la etiqueta mostrada por `docker load` en la configuración del contenedor. Los datos persistentes de PostgreSQL se almacenan en el volumen `bts_pgdata`; una imagen y un respaldo de la base se restauran mediante procedimientos diferentes. La [restauración con pg_restore](data-engineer/docs/manual_tecnico.md#10-restauración-desde-un-respaldo-lógico-escenario-f) describe la carga de un respaldo lógico.
