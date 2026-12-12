# Poblaciones, indicadores y variables comunes

## Definición definitiva de B y R

La unidad analítica es una operación reportada con identidad conciliada y procedencia. La población **B** incluye una representación por contenido exacto verificado, dentro del período, con estructura y FlightDate/calendario válidos, componentes de clave candidata presentes y válidos en sus dominios, y Cancelled/Diverted presentes, numéricos, 0/1 y distintos de 1/1. La clave se compone de FlightDate, Reporting_Airline, Flight_Number_Reporting_Airline, OriginAirportID, DestAirportID y CRSDepTime.

Las cuatro claves repetidas y sus ocho filas distintas quedan **fuera de B/R hasta conciliar su identidad**, conservadas con motivo identidad_no_conciliada. La fila con CRSDepTime ausente queda fuera con motivo clave_incompleta. Los 13 registros 1/1 quedan fuera con motivo estado_compuesto. No se impone unicidad global a la clave de negocio ni se confunde identificador técnico con prueba de identidad del vuelo.

Para futuras copias exactas verificadas se elige un representante determinista por período, nombre de archivo y ordinal, en orden ascendente, dentro de la misma versión; todos los vínculos al origen se preservan. El histórico evaluado contiene cero duplicados exactos.

La población **R** es el subconjunto de B que satisface todas las condiciones siguientes:

- Cancelled=0 y Diverted=0.
- ArrDelay, ArrDelayMinutes y ArrDel15 presentes y numéricos finitos; ArrDel15 pertenece a 0/1.
- ArrDelayMinutes=max(ArrDelay,0).
- ArrDel15=1 si y solo si ArrDelay>=15.

La coherencia de la terna se compara en minutos mediante valores decimales, sin redondear para forzar igualdad. No se exige una duración programada positiva para calcular puntualidad si la llegada es coherente. Los filtros predictivos específicos se aplican después de R y se documentan por separado.

Las banderas elegible_B/elegible_R son booleanas; motivos_exclusion conserva todos los motivos y su versión. La ausencia o incoherencia de una medida de salida afecta ese uso, no automáticamente R. La inclusión en B no implica que todas las medidas de esa fila puedan utilizarse.

La conciliación de BI toma `N_B` del SQL sobre `elegible_b`, porque los motivos de exclusión pueden superponerse. Los 66.794.677 registros corresponden al histórico fuente. Para K02, la referencia del contrato v1.1 es **65.347.021** llegadas evaluables, verificada por el [analista predictivo](../../3.5-evaluation/predictivo/docs/especificacion_datos_modelado.md#3-filtros-en-este-orden) y registrada en [OBS-01](../../3.5-evaluation/validacion_bi/06_registro_validacion.md#2-observaciones). El filtro adicional de horario programado completo da **65.347.019** vuelos para modelado. La aceptación de los conteos y tasas publicados se realiza contra SQL sobre la misma versión de datos y reglas.

## Definición de S

La población de salidas evaluables **S** es el subconjunto de B con `Cancelled = 0` y `DepDelay`, `DepDelayMinutes` y `DepDel15` presentes, numéricos y finitos. La terna debe cumplir `DepDelayMinutes = max(DepDelay, 0)` y `DepDel15 = 1` si y solo si `DepDelay >= 15`, con `DepDel15` en 0/1. Incluye vuelos desviados que cumplan estas condiciones. Data Engineering materializa `elegible_s`. BI usa `N_S = COUNT(S)` como denominador de K12 y K13. K17 usa el subconjunto con `TaxiOut > 0`.

## Fórmulas de indicadores

Se define N_B=COUNT(B), N_R=COUNT(R), N_P=COUNT(R con ArrDelay<15) y N_T=COUNT(R con ArrDelay>=15).

| ID | Indicador | Fórmula | Unidad |
| --- | --- | --- | --- |
| K01 | Volumen programado evaluable | N_B | Operaciones de B. |
| K02 | Llegadas evaluables | N_R | Operaciones de R. |
| K03 | Puntualidad de llegada | 100 × N_P / N_R | Porcentaje. |
| K04 | Llegadas retrasadas | 100 × N_T / N_R | Porcentaje. |
| K05 | Cancelaciones | 100 × COUNT(B con Cancelled=1) / N_B | Porcentaje. |
| K06 | Desvíos | 100 × COUNT(B con Diverted=1) / N_B | Porcentaje. |
| K07 | Cumplimiento puntual programado | 100 × N_P / N_B | Porcentaje complementario. |
| K08 | Demora media no negativa | SUM(ArrDelayMinutes en R) / N_R | Minutos. |
| K09 | Diferencia media con signo | SUM(ArrDelay en R) / N_R | Minutos con signo. |
| K10 | Severidad media de retrasados | SUM(ArrDelay en R con ArrDelay>=15) / N_T | Minutos. |
| K11 | Severidad mediana de retrasados | MEDIANA(ArrDelay en R con ArrDelay>=15) | Minutos. |

Un denominador cero devuelve NULL. Las tasas se agregan sumando numeradores y denominadores. K11 se muestra en los niveles donde se calcula la mediana sobre el detalle correspondiente. El conteo de operaciones no multiplica origen y destino. Los rankings presentan denominador y mínimo visible según los [requisitos de BI](../../3.6-deployment/diseno/04_requerimientos_dashboard.md#2-criterios-de-volumen-mínimo-para-rankings). Las definiciones complementarias [K12–K22](../../3.6-deployment/diseno/03_kpis_y_variables.md#2-kpis-adicionales) se incorporan al [registro común](../../../1-data-administrator/docs/18_registro_definiciones_comunes.md) para su validación con SQL.

## Definiciones de variables

| Variable | Tipo | Definición y nulabilidad |
| --- | --- | --- |
| estado_vuelo | Texto categórico | regular=0/0; cancelado=1/0; desviado=0/1; contradictorio=1/1; no_determinado si falta estado o su dominio es inválido. La etiqueta contradictorio identifica el estado compuesto del contrato. |
| elegible_B / elegible_R | Booleano | Condiciones anteriores; no se imputan a partir del contexto regular. |
| motivos_exclusion | Lista de códigos | Todos los motivos aplicables, sin tratarlos como conjuntos disjuntos. |
| categoria_retraso | Texto categórico | En R: anticipado si ArrDelay<0; puntual_sin_anticipacion si 0<=ArrDelay<15; retrasado si ArrDelay>=15. Fuera de R: no_evaluable. |
| severidad_retraso | Texto categórico nullable | En R: leve_15_59 si 15<=ArrDelay<60; moderado_60_179 si 60<=ArrDelay<180; severo_180_mas si ArrDelay>=180. En los demás casos: NULL. |
| retraso_total | Decimal nullable, minutos | ArrDelayMinutes únicamente en R; NULL fuera. No suma salida y llegada ni suma causas. |
| indicador_puntualidad | Entero nullable | En R: 1 si ArrDelay<15 y 0 en otro caso; NULL fuera. |
| retraso_total_causas | Decimal nullable, minutos | Suma de las cinco causas solo cuando se cumplen todas las condiciones de la sección siguiente. |
| causas_evaluables | Booleano | Resultado de esas condiciones; no se deduce solo de ArrDel15=1. |
| diferencia_causas_llegada | Decimal nullable, minutos | Suma de las cinco causas menos ArrDelayMinutes, si la fila pertenece a R retrasada y las cinco causas son válidas, antes de aplicar tolerancia. |
| causa_principal | Texto nullable | Máximo de las cinco causas entre causas_evaluables; un empate se representa como multiple. Fuera de esa población: NULL. |
| semana_iso / anio_iso | Entero | Semana ISO 1–53 y año ISO de FlightDate, conservados juntos. |
| trimestre | Entero | 1+FLOOR((mes(FlightDate)-1)/3), contrastado con Quarter. |
| es_fin_de_semana | Booleano | Día ISO de FlightDate igual a 6 o 7. |
| ruta_dirigida | Texto o par de IDs | Par ordenado OriginAirportID–DestAirportID; el sentido inverso es otra ruta. |
| clave_duplicada | Booleano | Clave candidata completa repetida con contenido distinto; los cuatro grupos actuales permanecen excluidos de B/R. |
| sin_dato_llegada | Booleano | Estado regular y al menos una medida de la terna de llegada ausente. La incoherencia con datos presentes tiene bandera separada. |
| velocidad_implicita | Decimal nullable, mph | 60 × Distance / AirTime solo con ambas medidas finitas y estrictamente positivas; en otro caso NULL. Más de 700 mph genera advertencia. |
| indicador_retorno_aereo_cancelado | Booleano nullable | TRUE si DivAirportLandings=9; FALSE para un código ordinario válido; NULL si falta o no pertenece al dominio documentado. |
| conteo_aterrizajes_desvio | Entero nullable | DivAirportLandings si es un entero entre 0 y 5; NULL para 9, ausencias o valores inválidos. |
| es_festivo_nominal / es_festivo_observado | Booleano nullable | Coincidencia de FlightDate con cada modalidad del calendario federal definido abajo. |
| es_dia_festivo / es_feriado_us | Booleano nullable | Alias del indicador observado; no es la unión implícita de ambos calendarios. |

Las variables de calidad y los indicadores derivados de resultados del vuelo no se utilizan como predictores anteriores a la salida. Las definiciones anteriores quedan documentadas; no se presentan como columnas ya calculadas en los perfiles históricos.

## Condiciones exactas de retraso_total_causas

La suma de causas es `CarrierDelay + WeatherDelay + NASDelay + SecurityDelay + LateAircraftDelay`. La suma es evaluable únicamente si:

1. La fila pertenece a R y ArrDelay>=15, con ArrDel15=1.
2. Las cinco causas están presentes, son numéricas finitas y no negativas.
3. La diferencia absoluta entre la suma y `ArrDelayMinutes` es de hasta 0,5 minutos, tolerancia operativa coherente con el control complementario C09.

Cuando se cumplen todas las condiciones, `causas_evaluables = TRUE` y `retraso_total_causas` toma el valor de la suma, conservando la diferencia observada. Cuando alguna falla, causas_evaluables=FALSE y retraso_total_causas=NULL. Un cero explícito es válido; una causa ausente nunca se completa con cero. No se calcula una suma parcial con COALESCE ni se presenta cero fuera de la población aplicable.

La tolerancia no autoriza una corrección de los originales ni sustituye la coherencia exacta de la terna de R. Una discrepancia de causas restringe el análisis de causas, sin excluir por sí sola la llegada de R. Las cuotas de causa se calculan sobre SUM(retraso_total_causas) de la misma población causas_evaluables; un denominador cero devuelve NULL.

La exigencia de atribución de causas para llegadas demoradas y su relación con los minutos de llegada tienen respaldo en la [directiva histórica BTS n.º 26](https://www.bts.gov/topics/airlines-and-airports/number-26-technical-directive-time-reporting-effective-jan-1-2017), sección IX. La tolerancia de 0,5 es una decisión operativa del contrato; no se atribuye a BTS.

## Calendario definitivo de festivos

Se conservan **ambas fechas**, nominal y observada, en una tabla de eventos con nombre, año nominal, fecha_nominal, fecha_observada, fuente y versión. El indicador común es_dia_festivo utiliza la **fecha observada**; es_festivo_nominal permite el contraste. Si ambas fechas coinciden, no se duplica el vuelo al unir el calendario. Los nombres de eventos se agregan antes de una unión uno-a-uno por fecha.

El alcance comprende los festivos federales nacionales de Estados Unidos, con Juneteenth incorporado desde 2021. Quedan fuera festividades estatales/locales, cierres extraordinarios y la toma de posesión de ámbito territorial limitado. La regla federal ordinaria de observancia es viernes anterior cuando la fecha fija cae en sábado y lunes siguiente cuando cae en domingo. La referencia es [OPM](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/).

La unión utiliza FlightDate, sin reconstruir la fecha de llegada ni aplicar UTC. La cobertura debe considerar años nominales adyacentes: el 31/12/2021 corresponde a la observancia del Año Nuevo de 2022. Juneteenth 2021 conserva 19/06 como nominal y 18/06 como observada. Las [reglas tabulares](reglas_calendario_festivos.csv) fijan los eventos incluidos.

El indicador expresa pertenencia a ese calendario, sin implicar cierre de aeropuertos ni demostrar un efecto causal sobre las demoras. El uso predictivo requiere que el evento fuera conocido en el instante de predicción.

Sin una tabla materializada y validada para la fecha, los indicadores son NULL; con cobertura validada y sin coincidencia son FALSE. La selección del calendario y sus definiciones quedan cerradas; su materialización y unión en el ETL requieren evidencia de implementación.

## Horarios y comparación temporal

Los HHMM originales se preservan. Una fecha/hora con 2400 se desplaza al día siguiente cuando el campo cuenta con fecha contextual suficiente. La normalización UTC exige aeropuerto, zona IANA vigente, fecha y reglas DST, además de resolver la llegada nocturna. Esa infraestructura no se presupone implementada.

Las comparaciones 2011–2019 y 2020–2021 conservan población, volumen y reglas. Las medias de los perfiles son evidencia descriptiva de los valores disponibles, no resultados recalculados de B/R.
