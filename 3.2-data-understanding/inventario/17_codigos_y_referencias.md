# Códigos especiales y referencias de interpretación

## CancellationCode = D

El significado de D es **seguridad**. El catálogo de cancelaciones distingue A — aerolínea, B — clima, C — sistema nacional del espacio aéreo y D — seguridad. El código original permanece intacto y su etiqueta se incorpora como atributo de referencia. La interpretación cuenta con respaldo en las directivas históricas de [BTS n.º 19, vigente desde 2010](https://www.bts.gov/topics/airlines-and-airports/number-19-technical-directive-time-reporting-effective-jan-1-2010) y [n.º 26, vigente desde 2017](https://www.bts.gov/topics/airlines-and-airports/number-26-technical-directive-time-reporting-effective-jan-1-2017).

Existe un contexto histórico relevante: la orientación de DOT del **17 de abril de 2020** permitió clasificar como seguridad determinadas cancelaciones y demoras directamente vinculadas a acciones gubernamentales para mitigar COVID-19, incluidas repercusiones operacionales descritas por esa orientación. Por tanto, D no se interpreta exclusivamente como un incidente de control aeroportuario en ese período. Tampoco permite identificar individualmente todas las cancelaciones por COVID-19: el código conserva su categoría general y no se reclasifican todos sus registros como una causa específica. La orientación también mantiene el uso de categorías más específicas cuando corresponden. [Fuente: orientación histórica de DOT](https://www.transportation.gov/sites/dot.gov/files/2020-04/Reporting%20of%20Causes%20for%20Flight%20Delays%20and%20Cancellations.pdf).

La ejecución completa registra **238.705 valores D** en 2011–2021, según el [contraste externo](../../../1-data-administrator/metadatos/verificacion_132_meses/05_contraste_68_vs_132_y_validaciones.json). La interpretación temporal no sustituye un conteo por año ni demuestra la causa individual de cada caso.

## DivAirportLandings = 9

El valor 9 identifica un **retorno aéreo al aeropuerto de origen con cancelación final del vuelo**. Es un código especial, no una cantidad de nueve aterrizajes. La [directiva BTS n.º 19](https://www.bts.gov/topics/airlines-and-airports/number-19-technical-directive-time-reporting-effective-jan-1-2010), apartados IV y XI–XII, ya contempla este uso para el período inicial del estudio.

La variable de origen se conserva. Una salida de consumo puede añadir indicador_retorno_aereo_cancelado=(DivAirportLandings=9); un conteo analítico de aterrizajes no incorpora el 9 como cantidad. Su equivalencia con uno u otro valor numérico no se deduce del código, por lo que el conteo derivado queda NULL para ese caso. Las cantidades ordinarias y los indicadores operacionales se evalúan con su contexto.

Se observaron **8.761 valores 9**. Su presencia es informativa; una discrepancia adicional con Cancelled u otros campos genera un hallazgo propio y no se corrige cambiando automáticamente esos campos. Las cancelaciones después de despegue o salida de puerta pueden conservar horarios reales válidos.

## Estado cancelado y desviado simultáneamente

La directiva histórica contempla operaciones desviadas que regresan al origen y terminan canceladas. Por ello, un estado 1/1 no se presenta como físicamente imposible. En este producto se conserva la categoría analítica contradictorio para representar el estado compuesto no admitido por la clasificación excluyente de B/R. Los **13 registros** se preservan y quedan fuera de ambas poblaciones, sin establecer prioridad entre sus indicadores. Su tratamiento es una advertencia de interpretación y elegibilidad, separada del control de dominio 0/1.

## Referencias de calendario y alcance

La definición federal de fechas nominales y observadas se apoya en [OPM — Federal Holidays](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/) y en su [criterio de observancia](https://www.opm.gov/policy-data-oversight/pay-leave/work-schedules/fact-sheets/federal-holidays-in-lieu-of-determination). El contrato del proyecto fija su uso analítico en el [diccionario de variables](../../3.3-data-preparation/contratos/08_poblaciones_kpis_variables.md).

Estas consultas cierran la interpretación documental de los códigos y la elección de calendario. No acreditan una descarga de todos los catálogos, una carga dimensional ni una integración ya ejecutada. La procedencia de cada archivo de catálogo materializado deberá acompañar su publicación.
