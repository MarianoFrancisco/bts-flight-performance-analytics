# Linaje y conciliación

Cada fila conserva archivo, periodo, ordinal y huella SHA-256. El identificador técnico `vuelo_id` se reconstruye como periodo × 10⁷ + ordinal; la clave de negocio se evalúa separadamente.

## Capas

| Capa | Transformación | Control |
| --- | --- | --- |
| RAW | Conservación de los CSV | SHA-256 e inventario mensual |
| Staging | Tipificación y lectura por lotes | Leídos = cargados + rechazados |
| Curado | Identidad, medidas analíticas y poblaciones | Motivos, banderas y conteos mensuales |
| Modelo dimensional | Resolución de dimensiones y carga de hechos | Claves y cardinalidad |
| Agregados | Sumas, conteos y medianas | Conciliación con detalle |
| Exportación | Proyecciones descriptiva, predictiva y BI | Manifiestos de integridad y conteos |

## Reproducibilidad

Las transformaciones registran las huellas de sus dependencias. Un cambio de archivos, reglas o dimensiones invalida las salidas dependientes. La carga mensual reemplaza la partición dentro de una transacción, de modo que repetirla conserva los conteos sin duplicación.

Las poblaciones B/R/S se concilian por periodo entre curado, hechos, agregados y datasets. Las tasas se verifican mediante numeradores y denominadores, con los mismos filtros y unidades.
