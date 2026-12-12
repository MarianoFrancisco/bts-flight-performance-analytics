# Gobierno de datos, metadatos y versionado

## Responsabilidades y autoridad documental

El gobierno establece la conservación, interpretación y seguimiento de los datos utilizados por el producto. El Data Administrator mantiene el diccionario, la procedencia, los criterios de calidad, la versión documental y las incidencias. La aceptación de los productos se acredita mediante sus artefactos y resultados, sin atribuir aprobaciones que no estén registradas.

| Función | Responsabilidad |
| --- | --- |
| Data Administrator — Manuel | Diccionario, reglas, metadatos, linaje, revisión de calidad y consolidación documental CRISP-DM. |
| Data Engineering — Mariano | Ingesta, tipificación, ETL general, contenedores, persistencia, reconciliación y publicación versionada. |
| BI Analyst | Modelo dimensional, KPIs, visualización, catálogos, filtros y aceptación del dashboard. |
| Data Analyst descriptivo — Arturo | Análisis exploratorio y estadístico, justificación de su selección y homologación de resultados descriptivos. |
| Data Analyst predictivo — Luis | Etiqueta y población del experimento, variables, particiones, preprocesamiento, modelos y evaluación reproducible. |

## Conservación y capas

RAW conserva los archivos recibidos. Staging mantiene los campos de origen tipificados y la procedencia. Curado aplica exclusivamente las reglas identificadas por una versión; el modelo dimensional y las salidas específicas consumen esa versión. Los resultados de diagnóstico se mantienen separados de una liberación de datos depurados.

El diagnóstico de esta entrega abre las fuentes para lectura y conserva sus valores. No aplica imputación, exclusión, deduplicación ni normalización horaria a los originales. Una corrección posterior deberá mantener dato original, dato transformado, regla, motivo y referencia afectada.

## Identidad y linaje

La identidad técnica estable incluye SHA-256 de archivo, período y ordinal CSV; la huella de fila permite contrastar contenido. El ordinal comienza después de la cabecera y puede diferir de una línea física cuando existan campos multilínea. El alias `Fxxx` se utiliza dentro de una ejecución, sin presumir estabilidad entre ejecuciones.

Período y ordinal identifican una fila dentro de una versión de fuente. Si el archivo cambia, la misma posición no demuestra que se trate del mismo registro. La clave candidata de negocio se conserva para coincidencias y revisión; las cuatro coincidencias comprobadas en el histórico completo impiden imponerla como restricción universal de unicidad.

## Metadatos obligatorios

| Nivel | Metadatos mínimos |
| --- | --- |
| Fuente | Organismo, tabla, ubicación, cobertura, método conocido, fecha de adquisición acreditada, filtros conocidos, formato y condiciones de uso. |
| Archivo | Nombre, versión/hash, tamaño, período nominal, filas, esquema, fechas observadas y estado de lectura. |
| Campo | Nombre original y de consumo, semántica, tipo observado/lógico, unidad, dominio, nulos contextuales, uso y transformación. |
| Ejecución | Identificador, fuentes, versión de código/configuración, inicio/fin, conteos, controles, incidencias y artefactos. |
| Publicación | Versión de datos y reglas, consumidores, cobertura, conciliaciones, limitaciones y evidencia de aceptación. |

Un dato desconocido se registra como no documentado. La modificación del archivo no se utiliza como sustituto de la fecha de extracción. Los hashes identifican contenido, sin demostrar por sí solos la legitimidad del método de extracción o la corrección semántica de la fuente.

## Versiones y cambios

La revisión documental 1.2 incorpora las definiciones de S y P14 sobre las reglas B/R del contrato 1.1. El diagnóstico histórico se identifica con la versión 1.0.0. Git conserva programas, pruebas y documentos seleccionados. Los manifiestos vinculan las versiones de código con los resultados de datos gestionados fuera del repositorio. [Historial documental](../../../1-data-administrator/metadatos/historial_documental.csv).

Un cambio de fórmula, población, dominio, unidad, catálogo o tratamiento de anomalía genera una nueva versión del contrato. Un cambio que modifica el significado de una columna no se publica silenciosamente bajo la definición anterior. Las versiones anteriores se preservan para reproducir y explicar diferencias.

Cada incidencia registra identificador, regla, campo, referencia de fuente, impacto, responsable, estado y evidencia de resolución. El cierre requiere una comprobación del resultado; una regla escrita no acredita que el ETL la haya ejecutado.

## Acceso y publicación

La política funcional reserva la modificación de RAW y de las cargas a la operación de ingeniería, conserva la revisión de contratos en el Data Administrator y proporciona a BI y análisis salidas de lectura. Los permisos separan escritura de datos y acceso de lectura para los consumidores.

La entrega utiliza datos operacionales de vuelos y no incorpora información de pasajeros. Las fuentes complementarias deberán mantener atribución y condiciones de uso documentadas. Las credenciales, tokens y configuraciones privadas no forman parte de la documentación compartida ni de los manifiestos públicos.

## Monitoreo, mantenimiento y recuperación

Cada nueva versión deberá comprobar disponibilidad de archivos, cobertura, esquema, filas, dominios, correspondencias y reconciliación. Los umbrales de volumen y distribución se interpretarán por período y población; no se exige cero nulos en campos de aplicación excepcional.

Una carga fallida conserva el último conjunto aceptado y sus referencias. El reprocesamiento no debe duplicar filas en la versión destino; su idempotencia debe probarse con conteos y claves técnicas. La recuperación se apoya en originales, reglas y código versionados, no en modificar un resultado publicado sin registro.

Las modificaciones de reglas, catálogos y permisos se registran junto con sus pruebas de validación.
