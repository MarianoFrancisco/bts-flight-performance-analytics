# Criterios de calidad y reglas definitivas de depuración

## Diagnóstico y aplicación

Q01–Q15 se ejecutaron sobre el histórico completo mediante los programas del Data Administrator en un entorno externo. Los originales permanecieron intactos y no se aplicó limpieza. Las reglas RD01–RD14 quedan definidas para las capas analíticas; su especificación no constituye evidencia de aplicación del ETL.

## Controles ejecutados

| ID | Condición evaluada | Resultado global |
| --- | --- | --- |
| Q01 | Cantidad de campos igual a la cabecera. | 0 incumplimientos. |
| Q02 | Fecha válida y calendario consistente. | 0. |
| Q03 | Fecha correspondiente al período del archivo. | 0. |
| Q04 | Indicadores presentes representables por 0/1. | 0; no comprueba exclusividad de estados. |
| Q05 | Horarios HHMM válidos; 2400 admitido. | 0; sin conversión UTC. |
| Q06 | Coherencia de DepDelay, DepDelayMinutes y DepDel15 presentes. | 0. |
| Q07 | Coherencia de las tres medidas equivalentes de llegada presentes. | 0. |
| Q08 | Ausencias de ArrDelay/ActualElapsedTime en desviados según el README del extracto. | 0 en 155.479 registros, incluidos los 13 con ambos estados. |
| Q09 | Motivo presente en cancelados. | 0 en 1.291.832 registros, incluidos los 13 con ambos estados. |
| Q10 | Componentes de la clave candidata presentes. | 1 registro incompleto. |
| Q11 | Columna física sin nombre vacía. | 0. |
| Q12 | ArrDelay presente en regulares. | 353 registros sin medida. |
| Q13 | Valores numéricos finitos y enteros donde corresponde. | 0. |
| Q14 | Duraciones y distancias no negativas; demoras con signo fuera de esta restricción. | 17 celdas: 8 CRSElapsedTime y 9 DivActualElapsedTime. |
| Q15 | Cancelled y Diverted presentes. | 0. |

El [detalle inalterado](diagnostico_132_meses/controles_calidad.csv) conserva severidades técnicas, población y ejemplos. La clasificación funcional siguiente no reescribe esas severidades históricas. Q14 no detecta cero; los controles de duraciones no positivas son complementarios.

## RD01–RD14

| ID | Regla definitiva | Acción en capas analíticas |
| --- | --- | --- |
| RD01 | Conservar RAW, hashes, ordinal, período y versión. | Ningún tratamiento modifica el original. Cada cambio conserva valor original, regla y procedencia. |
| RD02 | Interpretar ausencias por contexto. | Vacío o solo espacios pasa a NULL en la representación tipificada. No se transforma automáticamente NA/NULL/NaN textual ni se sustituye por cero. Los valores no interpretables se registran. |
| RD03 | Conservar anticipaciones. | DepDelay y ArrDelay negativos son válidos; sus versiones no negativas se contrastan con max(demora,0). No se aplica valor absoluto. |
| RD04 | Separar duplicados exactos y claves coincidentes. | Una copia exacta verificada tiene un representante analítico y vínculos a todas sus fuentes. Filas distintas con clave repetida se conservan y permanecen fuera de B/R hasta conciliar identidad. |
| RD05 | Conservar demoras extremas y señales exploratorias. | DepDelay, ArrDelay o DivArrDelay >1.440 generan advertencia. IQR y velocidad >700 mph no autorizan recorte ni exclusión general. |
| RD06 | Inhabilitar medidas físicamente no utilizables. | Una duración negativa conserva su original; su valor analítico es NULL y queda fuera de cálculos que usan esa medida. No se imputa ni elimina toda la fila. Duraciones de vuelo CRSElapsedTime, ActualElapsedTime, AirTime y DivActualElapsedTime requieren >0 para su análisis; cero se marca aparte. Rodaje, causas, demoras no negativas y tiempos adicionales admiten cero. |
| RD07 | Conservar cancelaciones y desvíos. | Permanecen en RAW/staging y en B si cumplen sus condiciones. Se excluyen de R y de la clasificación ordinaria de llegada; no se completan llegadas. |
| RD08 | Mantener separado el estado 1/1. | Cancelled=1 y Diverted=1 produce categoria contradictorio del contrato, con advertencia de estado compuesto; queda fuera de B/R. No se da prioridad a un estado ni se corrigen indicadores por inferencia. |
| RD09 | Conservar identidad incompleta sin reconstrucción. | La fila sin CRSDepTime mantiene referencia técnica y queda fuera de B/R hasta contar con evidencia de conciliación. No se obtiene la hora programada restando demora de una hora real. |
| RD10 | Aplicar significados documentados conservando códigos. | CancellationCode D = seguridad, con contexto histórico de 2020; DivAirportLandings 9 = retorno aéreo al origen con cancelación final. El 9 no se suma como nueve aterrizajes. |
| RD11 | Separar rechazo técnico de exclusión analítica. | Un error que impide representar una fila se registra en rechazos. Una medida inválida o una exclusión de B/R no implica pérdida de la fila de staging. |
| RD12 | Conservar HHMM local y fecha contextual. | 2400 se representa como 00:00 del día siguiente cuando se construye una fecha/hora con contexto suficiente. No se usa 0000 para ausencias ni se obtiene UTC sin zona y fecha válidas. |
| RD13 | Seleccionar columnas por uso y evidencia. | Se conservan 109 campos en staging. Las salidas analíticas de esta versión excluyen la columna sin nombre y las 16 columnas Div4/Div5 vacías; se mantiene su registro de exclusión. Las necesidades adicionales se versionan. |
| RD14 | No imputar operación ni etiqueta sin regla específica. | No se reconstruyen horas, demoras, estados o etiquetas. El preprocesamiento predictivo se ajusta solo con entrenamiento, conserva parámetros y no rebalancea evaluación. |

La resolución de RD06 queda determinada por campo: los 17 valores negativos se mantienen como evidencia y se inhabilitan como medidas analíticas. La corrección del valor verdadero solo puede incorporarse con una fuente acreditada. Un CRSElapsedTime inválido no elimina una llegada coherente de R; sí impide usar ese valor como predictor o duración.

Los [códigos especiales](../inventario/17_codigos_y_referencias.md) cuentan con respaldo oficial. El estado 1/1 es incompatible con la taxonomía excluyente de este contrato, pero no demuestra por sí solo un error físico: BTS contempla desvíos que terminan en cancelación tras retornar al origen. La conservación y exclusión analítica son definitivas para esta versión.

## Faltantes según contexto

| Contexto | Tratamiento |
| --- | --- |
| Regular 0/0 | Las tres medidas de llegada deben estar presentes y coherentes para R. Si faltan, la fila sigue disponible en B si cumple su identidad/estado; puntualidad, etiqueta y retraso_total son NULL. |
| Cancelado 1/0 | Las ausencias de llegada y de operación no realizada son contextuales. CancellationCode ausente se registra como advertencia; no se inventa motivo. Puede existir salida de puerta o despegue antes de la cancelación. |
| Desviado 0/1 | Las medidas ordinarias de llegada ausentes no se imputan. Los análisis específicos utilizan Div* según DivReachedDest y disponibilidad, sin incorporar la fila a R. |
| Compuesto 1/1 | Se preservan todos los campos; exclusión de B/R con motivo específico. |
| Estado ausente o fuera de 0/1 | Categoria no_determinado; exclusión de B/R y error del campo requerido. |
| Causas | Se aplican las condiciones exactas de [retraso_total_causas](../../3.3-data-preparation/contratos/08_poblaciones_kpis_variables.md). Un faltante no es cero. |
| Retorno y escalas de desvío | No se exige completitud global; se comprueba presencia solo cuando el evento y el campo sean aplicables. |
| DepDelay ausente | Inhabilita análisis de salida que lo requieren; no elimina automáticamente una llegada coherente de R. |

## Clasificación funcional de incidencias

| Clase | Ejemplos | Acción |
| --- | --- | --- |
| Error | Estructura no representable; fecha/dominio inválidos; medida negativa donde no procede; terna de llegada incoherente; identidad incompleta para B. | Rechazo técnico únicamente si no puede persistirse; en otro caso, conservación y restricción del campo/población afectados. |
| Advertencia | Clave repetida con contenido distinto; estado compuesto; llegada regular incompleta; causa incompleta o no conciliada; demora extrema; velocidad elevada; duración de vuelo igual a cero o componentes no conciliados. | Bandera, motivo, conteo y restricción específica cuando corresponda. No implica eliminación global. |
| Informativo | Anticipaciones; 2400; ausencias estructurales; código 9 interpretado; cancelación después de salida; columnas sin información retiradas de consumo. | Conservación y documentación contextual. Una contradicción adicional puede producir otro hallazgo independiente. |

La prioridad técnica Alta/Media/Baja de un control no equivale a esta clasificación funcional. Una advertencia puede excluir de B/R por identidad o taxonomía sin convertir toda la fuente en inválida. Los motivos simultáneos se conservan y los afectados se cuentan por referencia única.

## Aceptación de calidad

La aceptación distingue tres niveles:

1. **Fuente diagnosticada:** 132 períodos esperados presentes, estructura y fecha/período verificables, inventario y hashes, conteos conciliados y hallazgos explícitos. La evidencia recibida acredita esta cobertura; la salvedad documental de la verificación final se conserva en el informe.
2. **Capa analítica:** cero pérdidas o multiplicaciones no explicadas; cada entrada se reconcilia con filas persistidas/rechazos; cero copias exactas doblemente contabilizadas; cero filas que incumplan B/R dentro de esas poblaciones; medidas inhabilitadas sin uso en sus cálculos; reglas y versiones identificadas. No se exige cero nulos globales.
3. **Producto consumidor:** SQL, EDA y dashboard deben conciliar población, filtros, numeradores y denominadores. Los conteos coinciden exactamente; el redondeo se aplica después del cálculo y no justifica diferencias de población.

Un error bloquea el uso afectado mientras no esté contenido por rechazo, bandera o inhabilitación trazable. Una advertencia documentada no bloquea todos los usos. Se exige cero error conocido sin tratamiento en una salida publicada, no cero hallazgo en RAW. Los controles C01–C12 deben aportar resultados globales para los usos que cubren; esa ejecución y el curado no se acreditan mediante Q01–Q15.

Las reglas quedan cerradas; su materialización y aceptación se comprobarán con los resultados de ingeniería. La [clasificación por control](../../../1-data-administrator/metadatos/clasificacion_incidencias.csv) y el [registro consolidado](../../../1-data-administrator/docs/18_registro_definiciones_comunes.md) permiten su implementación.
