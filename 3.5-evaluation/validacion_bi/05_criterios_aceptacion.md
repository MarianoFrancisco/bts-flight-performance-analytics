# Criterios de aceptación de los indicadores del dashboard

El tablero se acepta **contra consultas SQL sobre la misma versión de datos y reglas**, como exige el [contrato BI](../../3.3-data-preparation/contratos/09_contratos_analiticos.md#consumo-bi). Los valores del EDA son una referencia de contraste, no el criterio de aceptación.

## 1. Criterios generales

| ID | Criterio | Condición de aceptación |
| --- | --- | --- |
| CA01 | Exactitud de conteos | N_B, N_R, N_P, N_T, N_S, cancelados y desviados son **idénticos** a SQL, en total, por año y por aerolínea |
| CA02 | Exactitud de tasas | Diferencia ≤ **0,01 puntos porcentuales** respecto a SQL en cada corte probado |
| CA03 | Exactitud de minutos | Diferencia ≤ **0,01 min** en K08–K10, K13 y K17–K19; K11 **idéntico** en los niveles de `agg_mediana` |
| CA04 | Poblaciones | Cada tarjeta y cada gráfico indica si usa B, R o S. K03 no incluye cancelados, desviados ni registros `sin_dato_llegada` |
| CA05 | Denominador cero | Un corte sin operaciones muestra "sin datos" o vacío, **nunca 0 %** |
| CA06 | Faltantes | Una causa ausente no se muestra como 0 minutos. La categoría `no_evaluable` está identificada |
| CA07 | Sin multiplicación | Pasar de origen a destino, o unir con cualquier dimensión, no cambia el total de vuelos |
| CA08 | Rankings | Muestran el denominador y el umbral vigente. Los segmentos por debajo del umbral van a la lista "volumen insuficiente" |
| CA09 | Historia | Las aerolíneas con código reutilizado muestran el operador correcto por período. Un aeropuerto aparece una sola vez en el mapa |
| CA10 | Trazabilidad | El pie de página muestra la versión de datos y de reglas. Coincide con `dim_lote_carga` |
| CA11 | Cobertura | Están los 132 meses. Si falta alguno, se muestra explícitamente |
| CA12 | Contexto | 2020–2021 aparece con nota COVID-19. Desde 2018 hay una nota sobre las aerolíneas regionales que no reportan en esta fuente |
| CA13 | Contenido del dashboard | Están presentes: KPI de puntualidad por aerolínea, mapa por aeropuerto, distribución de retrasos, programado vs real, rankings y filtros por fecha, aerolínea y aeropuerto |

## 2. Casos de prueba

| ID | Caso | Consulta o acción | Resultado esperado |
| --- | --- | --- | --- |
| TC01 | Totales 2011–2021 | Sin filtros: K01–K11 | Igual a SQL. N_B = **66.794.655** y N_R = **65.347.021** (contrato v1.1, OBS-01 y OBS-03). Contraste con [indicadores_contrato_K.csv](../../3.2-data-understanding/eda/resultados/indicadores_contrato_K.csv): K03 ≈ 81,83 %, K07 ≈ 80,05 %. La diferencia solo puede venir de las 22 filas fuera de B (claves repetidas y clave incompleta de P02, estado compuesto de P03) |
| TC02 | Serie anual | K03, K05 y K07 por año | Igual a SQL. 2011–2017 concilia con [validacion_vs_resumen_oficial.csv](../../3.2-data-understanding/eda/resultados/validacion_vs_resumen_oficial.csv) |
| TC03 | Corte aerolínea-año | AA en 2015 y DL en 2019 | Igual a SQL |
| TC04 | Origen vs destino | ATL como origen y como destino en 2019 | Valores distintos. Cada uno igual a su SQL. La suma de vuelos de todos los orígenes = suma de todos los destinos = N_B |
| TC05 | Denominador cero | VX en 2020 (operador fusionado en 2018) | "Sin datos", no 0 % |
| TC06 | Exclusiones visibles | Tarjeta de registros excluidos | Igual a `COUNT(*) WHERE NOT elegible_b`, desglosado por motivo, sin sumar motivos superpuestos |
| TC07 | Complementariedad | K03 + K04 en cualquier filtro | 100 % (± 0,01) |
| TC08 | Umbral de ranking | Ranking de aeropuertos en un mes | Ningún aeropuerto ordenado con N_R < 1.000. Los excluidos aparecen en la lista aparte |
| TC09 | Mediana | K11 por año × aerolínea; luego un filtro sin nivel precalculado | Igual a SQL. Sin nivel precalculado se muestra K10 con una nota |
| TC10 | Cuotas de causa | K16 en cualquier filtro | Las cinco cuotas suman 100 % (± 0,1) |
| TC11 | Cancelación por motivo | K20 en 2020 | A+B+C+D = 100 %. El código D lleva la nota de contexto |
| TC12 | Mapa | Burbujas en 2019 | Número de burbujas = aeropuertos distintos con N_B > 0 en SQL |
| TC13 | Uniones | `COUNT(fact_vuelos)` vs `COUNT(fact_vuelos JOIN cada dimensión)` | Igual |
| TC14 | Claves sin resolver | `COUNT(*) WHERE <fk> = -1` por dimensión | 0. Si no es 0, se reporta con ejemplos y no se oculta |
| TC15 | SCD aerolínea | EV en 2011 vs 2015 | Atlantic Southeast en 2011 y ExpressJet en 2015, con el mismo código |
| TC16 | SCD aeropuerto | ATL 2011-06 vs 2011-07 | Versiones (SeqID) distintas en el hecho. Una sola burbuja en el mapa |
| TC17 | Agregado vs detalle | `SUM(n_b)` de agg_ruta_mensual por mes | Igual a `COUNT(*) WHERE elegible_b` de fact_vuelos por mes, en los 132 meses |
| TC18 | Filtros cruzados | Fecha 2016–2017 + aerolínea WN + origen DEN | Todos los gráficos de la página responden. K03 igual a SQL |

## 3. Validación con stakeholders

Las sesiones de validación utilizan los wireframes y el tablero con la siguiente secuencia:

1. ¿El indicador responde la pregunta de su objetivo (O1–O4)?
2. ¿Se entiende la población y el denominador?
3. ¿Los filtros dan el corte esperado?

| Stakeholder | Rol | Qué valida | Estado |
| --- | --- | --- | --- |
| Manuel | Data Administrator | Poblaciones B/R, fórmulas K01–K11, exclusiones y trazabilidad (CA01–CA06, CA10) | Aprobado (2026-12-12, [06](06_registro_validacion.md#3-aceptación-final)) |
| Mariano | Data Engineering | Modelo físico, claves, cargas, agregados y SQL de referencia (TC13–TC17) | Aprobado (2026-12-12, [06](06_registro_validacion.md#3-aceptación-final)) |
| Arturo Monterroso | Data Analyst descriptivo | Coherencia con los hallazgos del EDA (TC01–TC04, TC10) | Aprobado (2026-12-12, [06](06_registro_validacion.md#3-aceptación-final)) |
| Luis Monterroso | Data Analyst predictivo | Coherencia de R y de las variables de calendario (TC01, TC09) | Aprobado (2026-12-12, [06](06_registro_validacion.md#3-aceptación-final)) |

Cada observación se registra en el [registro de validación](06_registro_validacion.md) con su fecha, quién la hizo, el caso afectado y la resolución. La aceptación final requiere todos los TC en verde, o una limitación documentada y aprobada.

## 4. Estado actual

Los criterios y casos quedan definidos. Su ejecución depende de que existan:

- la carga real y las vistas SQL (P03/P04, P06 de Data Engineering);
- los agregados publicados;
- el tablero en Looker Studio.

Esta entrega no afirma que esas pruebas se hayan ejecutado.
