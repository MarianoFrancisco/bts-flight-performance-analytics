# PostgreSQL en Docker

[Docker Compose](docker/docker-compose.yml) configura PostgreSQL con un volumen persistente, puerto local 5433, inicialización SQL y comprobación de disponibilidad.

```bash
cp docker/.env.example docker/.env
docker compose --env-file docker/.env -f docker/docker-compose.yml up -d
docker compose --env-file docker/.env -f docker/docker-compose.yml ps
```

Completar la contraseña en `docker/.env` antes del arranque. Los montajes utilizan `docker/initdb/`, `sql/` y `config/postgres/proyecto.conf`.

El proyecto utiliza el volumen `bts_pgdata`, el contenedor `bts_postgres` y la base `bts_vuelos`. La carga y la exportación se ejecutan con el [pipeline ETL](../../3.3-data-preparation/REGENERAR_DATOS.md). La imagen Docker se distribuye en la [carpeta de Google Drive](https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing).

La imagen PostgreSQL también se publica en [Docker Hub: marianocamposeco/postgres](https://hub.docker.com/r/marianocamposeco/postgres), donde se consultan sus etiquetas e instrucciones de uso.
