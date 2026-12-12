# Calidad de datos: reglas, controles y resultados

Este documento explica cómo se implementaron las reglas de negocio del Data Administrator, qué controles de calidad se ejecutan, qué anomalías se encontraron en los 132 meses y cómo se trataron. Las poblaciones B, R y S y los indicadores están en `poblaciones_e_indicadores.md`; las transformaciones, en `preparacion_de_datos.md`.

## 1. Criterio general

Los controles detectan y registran; nunca corrigen, excluyen ni imputan por su cuenta. Cuando una fila no sirve para un análisis, queda en todas las capas con una bandera y su motivo, y la decisión de excluirla de un indicador la toma la población correspondiente. Solo se rechazaría en el staging una fila que no se pudiera representar sin perder información, y en los 132 meses no hubo ninguna.

## 2. Reglas de negocio RD01–RD14

La versión de reglas es `RD-1.1` (contrato del Data Administrator, versión 1.1). La implementación principal está en `sql/transformacion/20_curado_periodo.sql` (por periodo) y `10_identidad_global.sql` (identidad entre archivos). Los conteos salen de `calidad.control_global` y los ejemplos verificables, con su `vuelo_id`, están en el JSON de cada control.

| Regla | Campos afectados | Condición | Acción implementada | Clase | Registros afectados / evidencia |
|---|---|---|---|---|---|
| RD01 Conservación y trazabilidad | Todos | Siempre | RAW de solo lectura (SHA-256 antes y después). Staging con `periodo`, `registro_ordinal` y `huella_fila`; `vuelo_id = periodo×10⁷+ordinal`. `control.archivo_fuente`, `carga_periodo` y `transformacion_periodo` con id de ejecución y versiones | — | CG01: staging = curado = hechos en los 132 periodos |
| RD02 Ausencias por contexto | Todos | Vacío o solo espacios | NULL tipificado en staging. No se transforma `NA`/`NULL` textual ni se sustituye por cero. Los valores no interpretables van a rechazos | Informativo | 0 rechazos; ausencias por contexto en `calidad.resumen_periodo` |
| RD03 Anticipaciones | DepDelay, ArrDelay | Negativos | Se conservan con signo. `categoria_retraso = anticipado`. Las versiones `*Minutes` se contrastan con max(demora, 0) (Q06/Q07) | Informativo | K14 y CG02 |
| RD04 Copias exactas y claves repetidas | 110 campos (huella) y clave candidata | Misma huella / misma clave con más de una huella | `curado.copia_exacta` (representante = menor periodo y ordinal) y `curado.clave_repetida`. Las filas con clave repetida se conservan con `clave_duplicada` e `identidad_no_conciliada`, fuera de B y R | Advertencia | CG04: 0 copias exactas; 4 grupos y 8 filas |
| RD05 Extremos | DepDelay, ArrDelay, DivArrDelay; velocidad | > 1.440 min; > 700 mph | Banderas `demora_extrema` y `velocidad_elevada`, sin recorte ni exclusión | Advertencia | CG07: 1.020 y 319 filas |
| RD06 Duraciones no utilizables | CRSElapsedTime, ActualElapsedTime, AirTime, DivActualElapsedTime | < 0 (NULL analítico); = 0 (marcado) | Columnas `*_an` = valor si > 0. `medidas_inhabilitadas` lista `campo:negativa` o `campo:cero`. El original se conserva. Una `CRSElapsedTime` inválida no saca de R una llegada coherente | Error (negativa), advertencia (cero) | CG06: 8 + 9 negativas y 5 en cero |
| RD07 Cancelaciones y desvíos | Cancelled, Diverted | 1/0, 0/1 | Se conservan en B. Fuera de R con los motivos `cancelado` o `desviado`; la llegada no se completa | Informativo | CG05: 1.291.819 y 155.466 |
| RD08 Estado 1/1 | Cancelled, Diverted | 1/1 | `estado_vuelo = contradictorio`, motivo `estado_compuesto`, fuera de B y R, sin prioridad entre indicadores | Advertencia | CG05: 13 |
| RD09 Identidad incompleta | Clave candidata | Componente ausente o fuera de dominio | `clave_incompleta` o `clave_dominio_invalido`, fuera de B y R. No se reconstruye la hora programada | Error | CG04: 1 |
| RD10 Códigos documentados | CancellationCode, DivAirportLandings | D; 9 | Se conserva el código. `dim_estado_vuelo` lleva la descripción y la nota sobre COVID-19. `indicador_retorno_aereo_cancelado` = TRUE y `conteo_aterrizajes_desvio` = NULL para 9 | Informativo | CG11: 238.705 D; 8.761 códigos 9 |
| RD11 Rechazo técnico frente a exclusión analítica | — | Fila no representable / fuera de B o R | Rechazo solo en staging (con la fila original). Una exclusión de B o R es una bandera; la fila no se pierde | Error / advertencia | 0 rechazos; CG01 |
| RD12 Horario local y 2400 | HHMM | 2400; horario de verano | Se conserva el HHMM original. 2400 = 00:00 del día siguiente al construir la fecha y hora. UTC solo con zona IANA, fecha y reglas de horario de verano | Informativo | CG08; 62.085 horas 2400 |
| RD13 Selección de columnas | Columna 110 y Div4/Div5 | Vacías en los 132 meses | Staging conserva los 109 campos más la columna 110. Curado y consumo excluyen la columna sin nombre y los 16 campos Div4/Div5 | Informativo | Q11 = 0 |
| RD14 Sin imputación general | Operación y etiqueta | Siempre | No se reconstruyen horas, demoras, estados ni etiquetas. `ArrDel15` se verifica y no se recalcula. Causas sin `COALESCE` | — | Pruebas de integración |

`ref.motivo_exclusion` asigna a cada motivo su población (B o R), la regla y la clase (error, advertencia o informativo) de la clasificación del Data Administrator. La prioridad técnica histórica de Q01–Q15 se conserva aparte en `calidad.regla`.

## 3. Controles

| Nivel | Controles | Dónde se registran |
|---|---|---|
| Por archivo, durante el staging | Q01–Q15 del diagnóstico del Data Administrator, reimplementados con la misma semántica, y C01–C12 de Data Engineering (estados contradictorios, demoras extremas, horas 2400, duplicados, colisiones, entre otros) | `calidad.resultado_regla` (por regla y columna) y `calidad.hallazgo` (fila a fila, con periodo y ordinal) |
| En cada transformación | Afirmaciones SQL que abortan la transacción: conversión entera sin pérdida, filas curadas = filas de staging, R ⊂ B y S ⊂ B, filas de hechos = filas curadas, conciliación de los agregados por mes, zonas con desfase verificado y toda operación con versión de aerolínea | Error de la transacción; el mes anterior queda intacto |
| Globales, en la base | CG01–CG20 (`sql/transformacion/60_calidad_global.sql`): conservación, poblaciones, motivos superpuestos, identidad, estados, duraciones, extremos, normalización temporal, grupos de retraso, causas, códigos especiales, miembros desconocidos, cardinalidad del desvío, vigencias, dimensiones, KPIs detalle = agregados, Q y C globales, calendario, zonas e historial | `calidad.control_global`; un control de clase error que incumple termina el comando con error y bloquea la publicación |

## 4. Resultados

Todos los controles globales de clase error cumplen (`resultados/evidencias/controles_globales_CG01_CG20.txt`).

| Control | Resultado |
|---|---|
| Conservación (CG01) | 66.794.677 filas en staging, curado y hechos, mes por mes; 0 rechazos |
| Q01–Q15 (Data Administrator) | Todos en 0 salvo Q10 = 1 (clave incompleta), Q12 = 353 (vuelos regulares sin llegada) y Q14 = 17 (duraciones negativas), igual que el diagnóstico del Data Administrator |
| C01–C12 (Data Engineering) | Registrados con evidencia; por ejemplo, 13 estados contradictorios, 62.085 horas 2400, 8.761 códigos 9 de desvío y 37.160 cancelados con evidencia de salida |
| Identidad (CG04) | 0 copias exactas; 4 claves repetidas con contenido distinto (8 filas); 1 clave incompleta |
| Estados (CG05) | 65.347.379 regulares, 1.291.819 cancelados, 155.466 desviados y 13 contradictorios |
| Grupos de retraso BTS (CG09) | 100 % coherentes con `ArrDelay` en R (0 incoherentes en 65.347.021) |
| Causas (CG10) | Evaluables en 11.875.651 de las 11.875.654 llegadas retrasadas de R |
| Horas UTC (CG08) | 66.793.087 llegadas normalizadas (99,998 %); 452 aeropuertos con zona IANA verificada (CG19) |
| Claves sin resolver (CG12) | 0 en fecha, aerolínea, aeropuertos, ruta, estado, distancia y lote; 1 bloque horario de salida y 2 de llegada |
| Versiones de aeropuerto (CG14) | 88.979 vuelos informan un AirportSeqID que no está vigente en su fecha según Master Coordinate; se conserva la versión que informa BTS |
| KPIs (CG16) | K01–K10 y K12–K22 calculados desde el detalle iguales a los agregados; K11 igual a `agg_mediana` |
| Calendario (CG18) | 9 festivos observados en 2011, 10 por año en 2012–2020 y 12 en 2021 |
| Integridad RAW | 132 de 132 SHA-256 iguales al manifiesto |

Los tres bloques horarios sin resolver vienen vacíos en el CSV original y no se imputan: el WN 935 del 12/07/2012 no trae `CRSDepTime`, `DepTimeBlk` ni `ArrTimeBlk` (y está fuera de B por clave incompleta), y el VX 1315 del 01/07/2012 no trae `CRSArrTime` ni `ArrTimeBlk`.

## 5. Anomalías y tratamientos

| Anomalía | Volumen | Tratamiento |
|---|---|---|
| Claves repetidas con contenido distinto | 8 filas en 4 claves: F9 170 (21/05/2017), AS 608 (05/07/2017), OO 4529 (16/11/2017), YX 3624 (21/06/2018) | Se conservan con `identidad_no_conciliada`, fuera de B y R; no se elige una al azar |
| Clave incompleta | 1 fila: WN 935 del 12/07/2012, sin hora programada de salida | Fuera de B y R con `clave_incompleta`; no se reconstruye la hora |
| Cancelado y desviado a la vez | 13 filas | `estado_compuesto`, fuera de B y R |
| Vuelos regulares sin dato de llegada | 353 filas | En B, fuera de R con `sin_dato_llegada` |
| Duraciones negativas o en cero | 17 negativas y 5 en cero | Original conservado, versión analítica nula |
| Demoras de más de 1.440 minutos y velocidades de más de 700 mph | 1.020 y 319 filas | Advertencia, sin recorte ni exclusión |
| Llegada programada no reproducible en UTC | 1.590 filas | Hora UTC nula con su motivo; hora local original disponible |
| AirportSeqID fuera de vigencia | 88.979 vuelos | Se usa la versión que informa BTS |

Las 9 filas con problemas de identidad (8 de claves repetidas y 1 clave incompleta) quedan fuera de B y R hasta que el Data Administrator decida cómo conciliarlas; se conservan con su motivo y no entran en los indicadores.

## 6. Trazabilidad

Cada fila se puede seguir desde el archivo y la línea del CSV (`vuelo_id`, `periodo`, `registro_ordinal`) hasta las exportaciones, y cada hallazgo de calidad guarda el periodo y el ordinal de la fila afectada. La auditoría previa a la publicación rastreó 25 vuelos reales de 2011 a 2021 desde la línea del CSV hasta los datasets y no encontró diferencias, y recalculó B y R con DuckDB desde las columnas BTS, sin usar las banderas, con coincidencia fila por fila (ver `evaluacion_tecnica.md`).
