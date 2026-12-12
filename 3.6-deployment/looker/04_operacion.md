# 4. Monitoreo y operación del tablero

## 4.1 Componentes

| Componente | Dónde | Quién lo cambia |
| --- | --- | --- |
| Datos | Paquete de Data Engineering, `data/datos/bi` (Parquet + `SHA256SUMS`) | Data Engineering |
| Tablas | BigQuery sandbox, proyecto `bts-grupo3`, dataset `bts_grupo3` | BI |
| Vistas `lk_*` | [sql/vistas_looker.sql](sql/vistas_looker.sql) | BI |
| Informe | Looker Studio, 7 páginas y 7 fuentes con credenciales del propietario | BI |

## 4.2 Calendario

| Cuándo | Qué |
| --- | --- |
| Antes del **2 de febrero de 2027** | Recargar las tablas (4.3). Vencen el 9 de febrero de 2027, a los 60 días de la carga del 11 de diciembre de 2026 |
| Cada recarga o versión nueva de datos | Controles de 4.4 |
| Antes de cada presentación | Abrir el enlace en una ventana de incógnito y recorrer las 7 páginas |

La fecha exacta de vencimiento aparece en BigQuery, en **Detalles** de cada tabla (**Vencimiento de la tabla**).

## 4.3 Recarga

1. **Verificar los archivos.** Desde `data-analysis-project/data`:

   ```bash
   grep "datos/bi/" manifiestos/SHA256SUMS | shasum -a 256 -c -
   ```

2. **Subir las tablas.** En Cloud Shell, después de subir los Parquet y `excluidos_b.csv`:

   ```bash
   for f in v_bi_ruta_mensual agg_distribucion_mensual agg_causas_mensual agg_segmentos_mensual agg_mediana \
            dim_fecha dim_aerolinea dim_aeropuerto dim_grupo_retraso \
            v_kpi_global v_kpi_anual v_kpi_anual_aerolinea v_kpi_causas_anual; do
     bq load --source_format=PARQUET --replace bts_grupo3.$f $f.parquet && echo "OK $f"
   done
   bq load --source_format=CSV --autodetect --skip_leading_rows=1 --replace bts_grupo3.excluidos_b excluidos_b.csv && echo "OK excluidos_b"
   ```

   Si el dataset venció, primero `bq mk --location=US bts_grupo3`. La subida tabla por tabla desde la consola está en [01](01_carga_bigquery.md).

3. **Crear las vistas.** Ejecutar [sql/vistas_looker.sql](sql/vistas_looker.sql). Los 8 pasos tienen que terminar en verde.
4. **Conciliar.** Ejecutar [sql/conciliacion.sql](sql/conciliacion.sql). Las 38 filas tienen que dar `dif = 0`.
5. **Refrescar Looker.** En el informe, **⋮ → Actualizar datos**.
6. **Revisar el tablero** con los controles de 4.4.

## 4.4 Controles por publicación

| Control | Dónde | Esperado |
| --- | --- | --- |
| Conciliación | `conciliacion.sql` | 38 filas con `dif = 0` |
| Meses | Resumen, serie mensual | 132 puntos, de enero de 2011 a diciembre de 2021 |
| N_B total | Resumen, K01 sin filtros | 66.794.655 |
| N_R total | Mapa, K02 sin filtros | 65.347.021 |
| K03 total | Resumen, sin filtros | 81,83 % |
| K11 total | Resumen | 38 |
| Excluidos | Resumen, tabla | 13 · 8 · 1 (22) |
| Rol del mapa | Mapa, K01 con Origen y con Destino | 66.794.655 en los dos |
| Acceso público | Ventana de incógnito | El informe abre sin iniciar sesión |

Si un control falla, no se presenta el tablero hasta resolverlo (4.6).

## 4.5 Alertas

**No hay alertas automáticas.** El sandbox y Looker Studio gratuito no tienen ninguna configurada, así que la vigilancia es manual (4.2 y 4.4). Señales de problema:

| Síntoma | Causa probable | Acción |
| --- | --- | --- |
| Todo el tablero dice "Error de configuración" o "No hay datos" | Tablas vencidas o borradas | Recarga (4.3) |
| Una sola tarjeta dice "No hay datos" | Filtro cruzado activo o periodo sin datos | **Restablecer** arriba; revisar el periodo |
| K01 o K03 no coinciden con 4.4 | Carga parcial o archivo equivocado | Repetir 4.3 desde el paso 1 |
| La conciliación da `dif ≠ 0` | Tabla mal cargada o vista desactualizada | Recargar esa tabla y repetir los pasos 3 y 4 |
| Un lector pide permiso para ver | Se perdió el acceso público o las credenciales del propietario | **Compartir → Gestionar el acceso**; fuentes con credenciales del propietario |
| Un filtro no afecta a un gráfico | La fuente no tiene el campo con el mismo nombre | Revisar la vista (caso de OBS-06 en [07](../../3.5-evaluation/validacion_bi/07_ejecucion_tc.md)) |

## 4.6 Vuelta atrás

- **Datos.** Volver a cargar la versión anterior del paquete de Data Engineering, verificada con su `SHA256SUMS`, con los pasos de 4.3. `--replace` reemplaza la tabla completa, así que no quedan mezclas.
- **Vistas.** Volver a ejecutar la versión anterior de `vistas_looker.sql` desde el historial de git.
- **Diseño del informe.** **Archivo → Historial de versiones** en Looker Studio y restaurar la versión anterior.
- **Cambios en curso.** Se prueban primero en una copia del informe (**Archivo → Crear una copia**) y no en el publicado.

## 4.7 Cambios y registro

| Cambio | Qué se repite | Dónde se registra |
| --- | --- | --- |
| Nueva versión de datos o de reglas | 4.3 completo, 4.4 y los TC afectados de [07](../../3.5-evaluation/validacion_bi/07_ejecucion_tc.md) | [06](../../3.5-evaluation/validacion_bi/06_registro_validacion.md) |
| Cambio en una vista | Pasos 3 y 4 de 4.3, y la prueba local de la vista si es posible | Historial de git |
| Cambio de diseño o de un KPI | Los TC de las páginas afectadas | [06](../../3.5-evaluation/validacion_bi/06_registro_validacion.md) y el historial del informe |

## 4.8 Acceso

- **Lectura:** pública con el enlace.
- **Edición del informe y del proyecto de BigQuery:** BI.
- **Credenciales:** las fuentes usan las del propietario, así que los lectores no necesitan acceso a BigQuery. No hay credenciales en el repositorio.
