# Procesamiento de vuelos BTS

El ETL transforma 132 archivos mensuales de 2011–2021 en PostgreSQL y genera los datasets descriptivo, predictivo y de BI.

| Directorio | Contenido |
| --- | --- |
| [src/bts_etl](src/bts_etl/) | Extracción, calidad, carga, transformaciones y exportación |
| [sql](sql/) | Esquemas, carga COPY, transformaciones y consultas |
| [config](config/) | Rutas, parámetros y reglas de calidad |
| [docker](docker/) | PostgreSQL en Docker Compose |
| [tests](tests/) | Pruebas unitarias, integración y aceptación |
| [manifiestos](manifiestos/) | Inventario y SHA-256 de los archivos originales |
| [docs](docs/) | Documentación técnica |

[Instalación y regeneración de datos](../REGENERAR_DATOS.md) · [Manual técnico](docs/manual_tecnico.md)

## Ejecución

```bash
python3 -I -B ejecutar.py staging --periodos 201101
bash herramientas/ejecutar_cadena.sh --periodos 201101
.venv/bin/python -I -B ejecutar_exportar.py descriptivo --periodos 201101
```

Para el histórico completo, preparar staging para cada uno de los 132 periodos y ejecutar la cadena con `--todos`. La guía de regeneración contiene el bucle mensual. Las exportaciones se regeneran desde las tablas y vistas de PostgreSQL.

## Pruebas

```bash
python3 -I -B -m unittest discover -s tests
```

Las suites de integración y aceptación utilizan PostgreSQL. `herramientas/prueba_integral_docker.sh` ejecuta el flujo mensual en un entorno aislado.
