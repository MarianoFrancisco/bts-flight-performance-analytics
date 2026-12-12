# Carga mediante COPY

La carga mensual se realiza en una transacción y conserva procedencia, conteos y huellas de integridad.

1. Python tipifica los CSV y genera el staging mensual.
2. El cargador verifica su SHA-256 y genera el SQL de carga.
3. PostgreSQL reemplaza la partición mensual con `\copy` y registra los resultados de calidad.
4. Las afirmaciones comparan conteos esperados y cargados antes de confirmar la transacción.

`ejemplo_carga_copy_201101.sql` muestra la carga de enero de 2011. Sus rutas se resuelven desde el cargador del pipeline, que proporciona el staging por entrada estándar.

```bash
python3 -I -B ejecutar.py cargar-todo --periodos 201101
```

El comando se ejecuta desde la raíz del componente ETL, después de configurar PostgreSQL y generar el staging.
