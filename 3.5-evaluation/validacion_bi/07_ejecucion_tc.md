# Ejecución de los casos de prueba TC01–TC18

## Resumen

**18 de 18 casos aprobados.** Cuatro llevan una nota:
- **TC05:** prueba adaptada.
- **TC09:** K11 fijo, sin K10 automático.
- **TC11:** lectura visual.
- **TC12:** el mapa aplica el umbral.

TC18 quedó aprobado el 12 de diciembre de 2026: con la vista corregida, la tabla de excluidos responde al filtro de aerolínea (OBS-06, confirmado por Fernando Rodriguez).

Las desviaciones de TC09 y TC12 requieren la aprobación de los stakeholders ([05](05_criterios_aceptacion.md), regla de cierre).

## Método

- **Valor esperado (SQL):** consultas DuckDB sobre los Parquet de `data/datos/bi`, los mismos que se cargaron en BigQuery. La carga se concilió con [conciliacion.sql](../../3.6-deployment/looker/sql/conciliacion.sql) (38 controles, diferencia 0).
- **Valor del tablero:** leído en Looker Studio en modo Ver, con los filtros indicados.
- **Criterio:**
  - Conteos: iguales.
  - Tasas y minutos: iguales a dos decimales.
  - Cuotas: suma 100 % ± 0,1.
- **TC13–TC17:** se validan sobre el modelo, no sobre el tablero. Se toman de la evidencia de Data Engineering.

## Resultados

| TC | Filtros en el tablero | Dónde se lee | Esperado (SQL) | Tablero | Resultado |
| --- | --- | --- | --- | --- | --- |
| TC01 | Sin filtros (2011–2021) | Resumen: tarjetas | K01 66.794.655 · K02 65.347.021 · K03 81,83 % · K04 18,17 % · K05 1,93 % · K06 0,23 % · K07 80,05 % · K08 12,19 · K09 4,07 · K10 61,14 · K11 38 | Resumen sin filtros: 66.794.655 · 81,83 % · 18,17 % · 1,93 % · 0,23 % · 80,05 % · 12,19 · K10 61,14 · K11 38. K02 65.347.021 (Mapa, rol Origen) | ✅ Aprobado |
| TC02 | Periodo = cada año | Resumen: K03, K05, K07 | Ver [tabla TC02](#tc02-serie-anual) | 2011, 2015, 2019, 2020 y 2021 leídos: los 15 valores iguales a SQL | ✅ Aprobado en los 5 años leídos |
| TC03 | AA + 2015; DL + 2019 | Aerolíneas: tabla | AA 2015: K01 725.984 · K03 81,73 % · K05 1,50 % · K08 12,08. DL 2019: K01 991.986 · K03 85,52 % · K05 0,19 % · K08 10,79 | AA 2015: 725.984 · 81,73 % · 1,50 % · 12,08. DL 2019: 991.986 · 85,52 % · 14,48 % · 0,19 % · 0,21 % · 85,18 % · 10,79 · K10 68,34 | ✅ Aprobado |
| TC04 | 2019, ATL, rol Origen y luego Destino | Mapa: tarjetas | Origen: N_B 395.009 · K03 84,29 %. Destino: N_B 395.026 · K03 85,79 %. Cada rol suma N_B = 66.794.655 | Origen: 395.009 · K02 391.701 · K03 84,29 %. Destino: 395.026 · K02 391.731 · K03 85,79 %. Una sola burbuja de ATL en cada rol | ✅ Aprobado |
| TC05 | VX + 2020 | Resumen: tarjetas | Sin filas (VX reporta 2012–2018): "Sin datos", no 0 % | Con 2020, VX no aparece en el control de aerolínea (Looker solo ofrece valores con datos en el periodo), así que no se puede mostrar un 0 % falso. Sin filas, Looker muestra "No hay datos" (visto en la tabla de excluidos y en la comparación de 2011) | ✅ Aprobado (prueba adaptada) |
| TC06 | Sin filtros | Resumen: excluidos | estado_compuesto 13 · identidad_no_conciliada 8 · clave_incompleta 1 · total 22 | Sin filtros: 13 · 8 · 1 (total 22), con Recuento de registros | ✅ Aprobado |
| TC07 | AA + 2015 | Resumen: K03 y K04 | 81,73 + 18,27 = 100,00 | 81,73 % + 18,27 % = 100,00 % | ✅ Aprobado |
| TC08 | Periodo julio 2019, rol Origen | Rankings: aeropuertos | 97 cumplen, 259 insuficientes. Peor ORD 30,72 %, mejor LIH 7,60 %. Ninguno ordenado con N_R < 1.000 | Aerolíneas jul-2019: 17 cumplen, Hawaiian 10,39 %, Frontier 32,28 %. Aeropuertos, leídos con AA + jul-2019 + rol Origen (combinación más exigente que la prevista): 16 cumplen, 88 insuficientes, peor ORD 32,24 % (N_R 5.546), mejor JFK 16,78 %. Todo igual a SQL con los mismos filtros. La lista de insuficientes solo tiene N_R/mes < 1.000 | ✅ Aprobado |
| TC09 | Sin filtros | Aerolíneas: tabla K11 | DL 2019 = 37 · AA 2015 = 37 · total = 38 | Tabla `lk_mediana` con nivel = anio_aerolinea: 168 filas, igual a SQL. Primeras filas B6 2019 51 · 9E 2019 50 · EV 2019 50 · B6 2017 49 · EV 2017 49, iguales a `agg_mediana`. Tarjeta total = 38 | ✅ Aprobado con limitación: K11 no responde a filtros (lo indica el título) en lugar de mostrar K10 con una nota |
| TC10 | 2019 | Causas: anillo K16 | Avión tardío 39,71 · Aerolínea 30,61 · NAS 24,03 · Clima 5,51 · Seguridad 0,14 (suma 100,00) | 2019: Avión tardío 39,7 · Aerolínea 30,6 · NAS 24,0 · Clima ≈ 5,5 · Seguridad ≈ 0,1 (suma 100 %) | ✅ Aprobado |
| TC11 | 2020 | Causas: K20 | A 6,76 · B 7,27 · C 1,57 · D 84,40 (suma 100,00). Nota del código D visible | 2020: D ≈ 84 % de la barra; A, B y C chicos, y la suma es 100 % por construcción. La nota del código D se ve | ✅ Aprobado (lectura visual; lectura de las proporciones de cancelación) |
| TC12 | 2019, rol Origen | Mapa: burbujas | 360 aeropuertos con N_B > 0, o 92 si el mapa lleva el filtro de umbral | 2019, rol Origen: el mapa aplica el filtro de umbral, igual que la tabla de la misma fuente, que lista 92 aeropuertos (EWR 27,56 % y ORD 25,72 %, iguales a SQL) | ✅ Aprobado con desviación: 92 burbujas con umbral, frente a las 360 de la definición |
| TC13 | — | Modelo | 66.794.677 = 66.794.677 filas antes y después de unir las 9 dimensiones | [Evidencia DE](../conciliacion/validacion_TC13_TC17.txt) | ✅ Aprobado |
| TC14 | — | Modelo | 0 claves sin resolver, salvo bloque horario de salida 1 y de llegada 2, reportadas con su detalle por Data Engineering | [Evidencia DE](../conciliacion/validacion_TC13_TC17.txt) | ✅ Aprobado con hallazgo reportado |
| TC15 | — | Modelo | EV: Atlantic Southeast Airlines en 2011, ExpressJet Airlines Inc. en 2015 | [Evidencia DE](../conciliacion/validacion_TC13_TC17.txt) | ✅ Aprobado |
| TC16 | — | Modelo y mapa | ATL: SeqID 1039703 (2011-06) y 1039704 (2011-07). Una coordenada por `airport_id` ([conciliacion.sql](../../3.6-deployment/looker/sql/conciliacion.sql)) | [Evidencia DE](../conciliacion/validacion_TC13_TC17.txt) | ✅ Aprobado |
| TC17 | — | Modelo | 132 de 132 meses iguales, N_B = 66.794.655 | [Evidencia DE](../conciliacion/validacion_TC13_TC17.txt) | ✅ Aprobado |
| TC18 | 2016–2017 + WN + origen DEN | Resumen y demás páginas | K01 134.131 · K03 79,43 % · K04 20,57 % · K08 10,99. Todos los gráficos responden | K01 134.131 · K03 79,43 % · K04 20,57 % · K05 1,01 % · K06 0,20 % · K07 78,46 % · K08 10,99 · K10 46,75 (todo igual a SQL). La tabla de excluidos no respondía al filtro de aerolínea (OBS-06) | ✅ Aprobado (2026-12-12) tras corregir la vista y repetir la prueba |

## Observaciones de la ejecución

- **OBS-06 (TC18).** Con WN + DEN + 2016–2017, la tabla de excluidos mostraba 3 filas de F9 desde DEN en 2017. `lk_excluidos` no tenía el campo `aerolinea`, así que el control global de aerolínea no la filtraba. **Corrección:** la vista ahora une `aerolinea` (código → nombre actual, relación 1 a 1 verificada en los 23 códigos) y `periodo_comparacion`. Probada en DuckDB: 22 filas, todas con aerolínea. **Cierre (2026-12-12):** TC18 repetido en el tablero con la vista corregida; la tabla de excluidos responde al filtro de aerolínea. Confirmado por Fernando Rodriguez.
- **TC12.** El caso definía "burbujas = aeropuertos con N_B > 0" (360 en 2019). El mapa aplica el umbral de ranking (≥ 1.000 R/mes) para que la escala de color no la dominen aeropuertos con 1 o 2 vuelos, y muestra 92. Queda como desviación documentada, sujeta a la aprobación de los stakeholders según la regla de cierre de [05](05_criterios_aceptacion.md).
- **K11 en Resumen.** La tarjeta muestra 38 con cualquier filtro, porque es el nivel total precalculado. Para TC09 tiene que rotularse "K11 total 2011–2021 (no responde a filtros)" o mostrar K10 con una nota cuando hay filtros.

### TC02: serie anual

| Año | K03 | K05 | K07 | Tablero |
| --- | --- | --- | --- | --- |
| 2011 | 81,36 % | 1,91 % | 79,62 % | ✅ 81,36 % · 1,91 % · 79,62 % |
| 2015 | 81,39 % | 1,54 % | 79,92 % | ✅ 81,39 % · 1,54 % · 79,92 % |
| 2021 | 82,81 % | 1,72 % | 81,19 % | ✅ 82,81 % · 1,72 % · 81,19 % |

Contraste con el [resumen oficial](../../3.2-data-understanding/eda/resultados/validacion_vs_resumen_oficial.csv):
- **Vuelos:** las filas del detalle coinciden con el resumen en los 11 años.
- **N_B:** solo difiere en las filas fuera de B (1 en 2012, 19 en 2017 y 2 en 2018).
- **Retrasados:** N_T difiere en 1 en 2012, 2 en 2017 y 1 en 2018, que son filas excluidas por P02 y P03.
