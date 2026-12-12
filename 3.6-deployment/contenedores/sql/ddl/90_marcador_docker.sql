-- Solo para docker-entrypoint-initdb.d: identifica la base del contenedor del proyecto.
INSERT INTO control.instancia (id, descripcion)
VALUES ('bts-grupo3-docker', 'PostgreSQL en Docker del pipeline BTS Grupo 3 (puerto publicado 127.0.0.1:5433)')
ON CONFLICT (id) DO NOTHING;
