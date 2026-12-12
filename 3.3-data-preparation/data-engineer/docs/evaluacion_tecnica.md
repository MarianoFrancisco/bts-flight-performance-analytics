# Evaluación técnica de Data Engineering

Esta evaluación revisa si el ETL y la infraestructura cumplen lo que prometen: que no se pierdan ni se inventen registros, que las reglas se apliquen como dice el contrato, que los resultados concilien entre capas y con los demás roles, y que todo se pueda repetir. La evaluación estadística de los análisis y la de los modelos predictivos (incluida la matriz de confusión) les corresponden al Data Analyst descriptivo y al predictivo, y la aceptación del tablero al BI Analyst; aquí no se evalúan.

Todas las cifras salen de registros reales: `resultados/evidencias/` (pruebas, resultados y verificaciones), la tabla `calidad.control_global` de la base y los manifiestos de las exportaciones.

## 1. Pruebas automatizadas

| Suite | Qué cubre | Resultado | Última ejecución |
|---|---|---|---|
| Unitarias (`tests/test_*.py`) | Esquema, extracción, Q01–Q15 y C01–C12, staging e idempotencia, calendario, zonas IANA, catálogos, vistas, fórmulas de KPI, plantillas SQL, protección del entorno, huellas de dependencias, integridad de la exportación BI en Parquet y CSV.gz, vigencia de las capas de origen de las exportaciones, validación exhaustiva de los CSV, códigos de salida de la prueba integral y de la conciliación del paquete de consumo | 102/102 | Sobre la carpeta publicada, en una copia aislada sin configuración local |
| Integración (`tests/integracion`) | DDL y plantillas reales sobre 25 filas sintéticas en una base aislada (`bts_pruebas`): cada regla RD, horario de verano, 2400, Arizona, Juneteenth, idempotencia, cascada de invalidación y protección | 19/19 en 25 s | Contra el contenedor, después de la reorganización final del código |
| Aceptación (`tests/aceptacion`) | Criterios sobre los 66,8 millones de registros: cobertura, conservación, identidad, RD06, poblaciones, causas y KPIs, controles, cardinalidad y Parquet | 8/8 | Contra el contenedor, con la base completa |
| Prueba integral (`herramientas/prueba_integral_docker.sh`) | Del CSV de enero de 2011 a las exportaciones en una base y carpetas aisladas, repetición completa para medir idempotencia y 13 verificaciones finales que terminan con error si algo no se cumple | 21/21 pasos y 13/13 verificaciones | Contra el contenedor, después de la reorganización final del código |
| Persistencia (`herramientas/prueba_persistencia_docker.ps1`) | stop/start, restart y down sin `-v` seguido de up (recrea el contenedor) | Datos, marcador, huellas, configuración y acceso iguales en las tres operaciones | Contra el contenedor con la base completa |

Las pruebas unitarias no necesitan base ni datos; las de integración y la integral usan bases aisladas dentro del contenedor y nunca escriben en `bts_vuelos`; la de aceptación y la de persistencia leen la base completa.

**Observación operativa en la prueba de persistencia.** La primera ejecución de la prueba de persistencia sobre la base completa se detuvo con error: mientras se contaban las tres capas después de un stop/start, un proceso del servidor terminó con código 2 sin dejar mensaje, y PostgreSQL entró en recuperación y se recuperó solo, sin necesidad de rehacer transacciones porque solo había lecturas en curso. No hubo falta de memoria registrada en WSL2 ni en el contenedor. En ese momento el equipo estaba ejecutando en paralelo un proceso pesado de lectura y escritura de Parquet. La misma consulta repetida sola terminó bien, con las 66.794.677 filas en cada capa y las sumas de verificación de páginas activas, y la prueba completa, repetida sin otros procesos en paralelo, aprobó las tres operaciones. No se determinó con certeza la causa de la terminación inicial; queda como observación y como recomendación de no lanzar procesos pesados en el equipo mientras se reinicia el contenedor.

## 2. Auditoría independiente

Antes de publicar se revisaron los resultados con cálculos independientes del código del ETL. Las poblaciones se recalcularon con DuckDB desde las columnas BTS del Parquet, sin usar las banderas, y B (66.794.655) y R (65.347.021) coincidieron fila por fila. 26 comprobaciones de reglas y derivadas sobre las 66,8 millones de filas dieron cero violaciones, y 25 vuelos reales de 2011 a 2021 se rastrearon desde la línea del CSV hasta las exportaciones sin diferencias. K01–K10 se recalcularon desde el detalle en siete segmentos (global, 2019, 2020, julio de 2019, una aerolínea, un aeropuerto y una ruta) y K11 en el total y en 2019; K12, K16 y K20 tuvieron comprobaciones adicionales. Todos coincidieron con los agregados, la exportación BI y las vistas. También se recalculó el SHA-256 de los 458 archivos de datos exportados y se contrastó con el ZIP entregado al grupo.

El alcance tiene límites: no se recalcularon los 22 indicadores en todos los segmentos; la ausencia de copias exactas sobre los 110 campos se apoya en el diagnóstico del Data Administrator y en la identidad del ETL. La auditoría no encontró hallazgos críticos ni altos; los de impacto medio y bajo eran de documentación o de rendimiento de una consulta de ejemplo y se corrigieron sin tocar los datos.

## 3. Conservación y reconciliación

| Comprobación | Resultado |
|---|---|
| Archivos y periodos | 132 de 132 |
| RAW = staging = `staging.vuelos` = curado = `fact_vuelos` | 66.794.677 en cada capa, mes por mes |
| Rechazos técnicos | 0 |
| Integridad de los CSV | 132 de 132 SHA-256 iguales al manifiesto; los 132 ZIP de BTS contienen exactamente esos CSV (`verificacion_zips_originales_bts.json`) |
| Unión de hechos con sus 9 dimensiones (TC13) | 66.794.677 = 66.794.677 |
| Agregados frente a detalle (TC17) | `SUM(n_b)` = conteo de B en los 132 meses; B, R y S iguales mes a mes entre `fact_vuelos` y `agg_ruta_mensual` (`conciliacion_poblaciones_hechos_agregados.txt`) |
| KPIs desde el detalle frente a los agregados (CG16) | Iguales |
| SQL de referencia K01–K22 (PostgreSQL y DuckDB) | Los KPIs calculados desde `agg_ruta_mensual` son iguales a `v_kpi_global` (0 diferencias); en julio de 2019 las medidas de K14–K22 desde `fact_vuelos` son iguales al agregado; en 2019, K01–K22 desde el dataset descriptivo son iguales a los del agregado, K11 = 41 min igual a `agg_mediana` y K16 igual por causa (`kpis_K01_K22_referencia.txt`) |
| Paquete de consumo | B, R y S iguales en los 132 meses entre el descriptivo, el predictivo, el agregado de BI y PostgreSQL; totales iguales a los controles y K03 y K05 iguales a la auditoría (`conciliacion_paquete_consumo.json`, ejecutada con el script que termina con error ante cualquier diferencia) |

Las cifras de identidad, controles Q y códigos especiales coinciden con el diagnóstico independiente del Data Administrator, y R coincide exactamente con la del Data Analyst predictivo (65.347.021, y 65.347.019 con horario programado completo). El descriptivo informaba 65.347.026 porque no aplicaba las exclusiones de identidad del contrato; la diferencia de 5 filas está explicada y el BI adoptó 65.347.021 como valor oficial de K02.

## 4. Calidad de datos

Todos los controles globales de clase error cumplen. Q01–Q15 están en 0 salvo Q10 = 1 (clave incompleta), Q12 = 353 (vuelos regulares sin llegada) y Q14 = 17 (duraciones negativas); los grupos de retraso de BTS son 100 % coherentes con `ArrDelay` en R; las causas son evaluables en 11.875.651 de 11.875.654 llegadas retrasadas; y 66.793.087 llegadas (99,998 %) quedaron normalizadas a UTC. El detalle de cada regla, control y anomalía está en `calidad_de_datos.md`.

## 5. Modelo dimensional

Además de TC13 y TC17, se verificaron las claves y las dos dimensiones SCD2 con los casos que propuso el BI. Las consultas están en `sql/consultas/validacion_modelo.sql` y el resultado en `resultados/evidencias/validacion_TC13_TC17_docker.txt`.

| Caso | Resultado |
|---|---|
| TC13 Cardinalidad | Conforme: la unión con las 9 dimensiones por sus 12 claves conserva las 66.794.677 filas |
| TC14 Claves sin resolver | Conforme con observación: 0 en fecha, aerolínea, aeropuertos, ruta, estado, distancia y lote; 3 referencias de bloque horario en el miembro desconocido (1 de salida y 2 de llegada), de dos vuelos que no traen ese dato en el CSV original |
| TC15 SCD2 de aerolínea | Conforme: EV es Atlantic Southeast Airlines en 2011 y ExpressJet Airlines Inc. en 2015, con el mismo código |
| TC16 SCD2 de aeropuerto | Conforme en SQL: ATL tiene AirportSeqID 1039703 en junio y 1039704 en julio de 2011, con el mismo AirportID. La representación geográfica agrupa por `airport_id` |
| TC17 Agregados = detalle | Conforme: 132 de 132 meses con N_B = 66.794.655 |

Estos resultados se registraron en el registro de validación del BI (`2-bi-analyst/docs/06_registro_validacion.md`).

## 6. Idempotencia y reproducibilidad

Cada capa registra la huella de sus dependencias, y repetir un paso sin cambios no hace nada: en la prueba integral, el staging repetido se omite por idempotente, la carga permanece vigente, curado y hechos siguen vigentes, los agregados se omiten y la exportación sigue vigente. Si cambia un insumo, se invalida en cascada solo lo que depende de él (pruebas de regresión de integración). Las exportaciones entregadas al grupo se verificaron contra la base con su huella de dependencias, su SHA-256 y 9 métricas de contenido por mes, y los paquetes completos con el SHA-256 de cada archivo.

La reproducibilidad se probó de tres formas: copiando la carpeta pública del componente en un repositorio aislado sin configuración local (las pruebas unitarias pasan), reconstruyendo enero de 2011 desde el CSV en una base nueva (prueba integral) y comprobando que los ZIP originales que se comparten contienen exactamente los CSV procesados. Las rutas son relativas o configurables y las contraseñas viven fuera del repositorio.

## 7. Infraestructura, persistencia y rendimiento

La base histórica se construyó primero en una instancia local de PostgreSQL 17.4, porque Docker todavía no estaba instalado en el equipo, y después se trasladó al contenedor con `pg_dump` y `pg_restore`. El traslado se validó con 12 comparaciones entre ambas instancias (filas por capa, poblaciones, agregados, huellas, dimensiones, KPIs, relaciones, restricciones, índices, clima y controles), todas iguales, y la instancia local se eliminó. Desde entonces todas las suites se ejecutan contra el contenedor, que es la infraestructura definitiva, y la reconstrucción completa dentro de Docker sigue el mismo ETL que se prueba con enero de 2011.

| Paso | Paralelismo | Tiempo medido |
|---|---|---|
| Staging de los 132 meses | 6 procesos | 42 min 27 s (pico de 478 MB por proceso) |
| COPY a `staging.vuelos` | 2–3 procesos | 8–22 s por mes |
| Curado de los 132 meses | 5 procesos | 1.762 s |
| Hechos de los 132 meses | 4 procesos | unos 6 min |
| Agregados | — | 1.493 s |
| CG01–CG20 | — | 1.077 s |
| Parquet descriptivo / predictivo | 1 proceso | 1.279 s / 974 s |
| Exportación de `fact_vuelos` (132 meses) | 1 proceso | 624 s |
| Restauración del respaldo en Docker | 4 procesos | unos 45 min |

| Objeto | Tamaño |
|---|---|
| Base `bts_vuelos` | 76–78 GB (curado 37,4 GB, staging 24,0 GB, hechos 13,3 GB, agregados 3,2 GB) |
| Exportaciones | Descriptivo 3,46 GB, predictivo 2,20 GB, `fact_vuelos` 1,90 GB, BI 0,54 GB |
| Paquetes de datos | Completo 7,55 GiB; consumo 4,58 GiB (39,4 % menos, sin pérdida de datos) |

## 8. Limitaciones

| Tipo | Limitación |
|---|---|
| Del dataset original | En 2018 las aerolíneas que reportan pasan de 12 a 18 y el volumen anual salta de 5,67 a 7,21 millones, sobre todo por aerolíneas que se incorporan al archivo, así que los volúmenes antes y después de 2018 no se comparan directamente (las tasas sí, aclarando el cambio de composición). Según el contraste del Data Analyst descriptivo, desde 2018 el resumen oficial de BTS incluye además entre 5 y 10 regionales que no reportan en este archivo. 2020 y 2021 son atípicos por la pandemia. Las causas de retraso las reportan las aerolíneas y BTS las prorratea; no son una medición física. 88.979 vuelos informan un AirportSeqID que no está vigente en su fecha según Master Coordinate |
| Decisiones de Data Engineering | Clima solo en piloto: correspondencia aeropuerto–estación para todo el periodo (398 de 453 aeropuertos con estación a 15 km o menos), pero observaciones integradas solo para los 10 aeropuertos con más salidas en enero de 2011; una observación no es un pronóstico. Vigencias anuales de aerolíneas, porque L_CARRIER_HISTORY solo publica años, con versión de transición en los años con dos tramos y huecos en los años sin vuelos de un código (9E, MQ), sin pérdida de registros. 1.590 llegadas sin hora UTC por falta de evidencia, con la hora local conservada. Una zona por aeropuerto para todo el periodo; un cambio de zona dentro del periodo no se modelaría |
| Operativas | No hay monitoreo automático ni alertas de disponibilidad, frescura, volumen o calidad: el estado se revisa con procedimientos manuales (`estado-capas`, `calidad-global`, `--verificar`, `docker compose ps`), descritos en el manual técnico. Un reinicio del contenedor coincidió con la terminación de un proceso del servidor mientras el equipo estaba bajo carga (sección 1); PostgreSQL se recuperó sin pérdida y la prueba repetida aprobó. El paquete de consumo usa una codificación Parquet que alguna versión antigua de Excel o Power Query podría no leer; en ese caso se usan los CSV.gz del paquete completo |
