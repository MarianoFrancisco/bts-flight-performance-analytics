# KPIs y variables derivadas

Notación del contrato:

- **N_B = COUNT(B)**: operaciones evaluables.
- **N_R = COUNT(R)**: llegadas evaluables.
- **N_P = COUNT(R con ArrDelay<15)**: llegadas puntuales.
- **N_T = COUNT(R con ArrDelay>=15)**: llegadas retrasadas.

## 1. Validación de K01–K11 (documentados por Manuel)

Se revisó cada indicador de [08_poblaciones_kpis_variables.md](../../3.3-data-preparation/contratos/08_poblaciones_kpis_variables.md) en cinco aspectos:

- coherencia entre población, numerador y denominador;
- unidad;
- forma de agregación en el tablero;
- representabilidad en Looker Studio;
- contraste con los valores calculados por el Data Analyst descriptivo en [indicadores_contrato_K.csv](../../3.2-data-understanding/eda/resultados/indicadores_contrato_K.csv).

| ID | Indicador | Fórmula | Valor 2011–2021 | Resultado | Observación BI |
| --- | --- | --- | --- | --- | --- |
| K01 | Volumen programado evaluable | N_B | **66.794.655** (contrato v1.1). Referencia del EDA: 66.794.677 | Validado con observación | El valor del EDA no aplica las exclusiones del contrato v1.1: 8 filas de claves repetidas, 1 clave incompleta y 13 estados 1/1 (22 filas). El N_B v1.1 sale del SQL con `elegible_b`, no restando motivos, porque una fila puede acumular varios. Confirmado con los agregados de Data Engineering ([OBS-03](../../3.5-evaluation/validacion_bi/06_registro_validacion.md#2-observaciones)). |
| K02 | Llegadas evaluables | N_R | **65.347.021** (v1.1) | Validado con observación | El EDA reporta 65.347.026 porque no aplica v1.1. Los 5 registros de diferencia salen de las claves repetidas y la clave incompleta. Los 13 estados 1/1 no afectan R, porque R exige Cancelled=0. El predictivo verificó el valor v1.1 sobre los 132 meses; su 65.347.019 es R v1.1 con horario programado completo. Observación OBS-01 del [registro de validación](../../3.5-evaluation/validacion_bi/06_registro_validacion.md). |
| K03 | Puntualidad de llegada | 100 × N_P / N_R | 81,83 % | Validado | KPI principal por aerolínea. |
| K04 | Llegadas retrasadas | 100 × N_T / N_R | 18,17 % | Validado | K03 + K04 = 100 % en cualquier corte (prueba TC07). |
| K05 | Cancelaciones | 100 × cancelados B / N_B | 1,93 % | Validado | — |
| K06 | Desvíos | 100 × desviados B / N_B | 0,23 % | Validado con observación | El CSV del EDA lo llama "Desvíos programados"; se usa el nombre del contrato. |
| K07 | Cumplimiento puntual programado | 100 × N_P / N_B | 80,05 % | Validado con observación | Se etiqueta "sobre vuelos programados" para no confundirlo con K03. Es la definición que publica BTS. |
| K08 | Demora media no negativa | SUM(ArrDelayMinutes en R) / N_R | 12,19 min | Validado | — |
| K09 | Diferencia media con signo | SUM(ArrDelay en R) / N_R | 4,07 min | Validado con observación | Puede ser negativa, así que lleva escala divergente centrada en 0. |
| K10 | Severidad media de retrasados | SUM(ArrDelay en R retrasada) / N_T | 61,14 min | Validado | — |
| K11 | Severidad mediana de retrasados | MEDIANA(ArrDelay en R retrasada) | 38,0 min | Validado con observación | No es aditiva. Se precalcula en `agg_mediana` y solo se muestra en esos niveles. |

**Conclusión.** Las once fórmulas son correctas y consistentes entre sí, y se adoptan sin cambios. Hay tres ajustes de presentación, que no cambian ninguna definición:

1. Los valores de referencia del EDA sirven para contrastar, pero **la aceptación final se hace contra SQL** sobre la misma versión, con las exclusiones del contrato (P02).
2. Cada tasa se muestra con su denominador visible.
3. K11 solo aparece en los niveles precalculados.

## 2. KPIs adicionales

Los indicadores adicionales representan la comparación programada vs real, la puntualidad de salida, las causas, el retorno a puerta y la cantidad de minutos de retraso (O2).

Para la salida se define la población **S = B con Cancelled=0 y DepDelay, DepDelayMinutes y DepDel15 presentes y coherentes** (DepDel15=1 si y solo si DepDelay>=15). Incluye los desviados, porque sí salieron. Se materializa como `elegible_s`.

| ID | Indicador | Numerador | Denominador | Unidad |
| --- | --- | --- | --- | --- |
| K12 | Puntualidad de salida | COUNT(S con DepDelay<15) | N_S | % |
| K13 | Demora media de salida no negativa | SUM(DepDelayMinutes en S) | N_S | min |
| K14 | Llegadas anticipadas | COUNT(R con ArrDelay<0) | N_R | % |
| K15 | Retrasos severos (≥ 180 min) | COUNT(R con ArrDelay>=180) | N_R | % |
| K16 | Cuota de minutos por causa c | SUM(causa c en causas_evaluables) | SUM(retraso_total_causas) | % (las 5 suman 100) |
| K17 | Rodaje de salida medio | SUM(TaxiOut en S con TaxiOut>0) | COUNT(S con TaxiOut>0) | min |
| K18 | Diferencia de duración real vs programada | SUM(ActualElapsedTime − CRSElapsedTime) | COUNT(R con ambas duraciones >0) | min con signo |
| K19 | Recuperación en vuelo | SUM(DepDelay − ArrDelay) | COUNT(R con DepDelay presente) | min con signo |
| K20 | Cancelaciones por motivo c (A/B/C/D) | COUNT(B cancelados con código c) | COUNT(B cancelados) | % |
| K21 | Retornos a puerta | COUNT(B con FirstDepTime presente) | N_B | % |
| K22 | Minutos totales de retraso de llegada | SUM(ArrDelayMinutes en R) | — | min |

Reglas comunes, iguales a las del contrato:

- Un denominador cero devuelve NULL, nunca 0 %.
- Las tasas se agregan como cociente de sumas, nunca como promedio de porcentajes.
- K16 usa las condiciones exactas de `causas_evaluables`: tolerancia de 0,5 min y ninguna causa ausente completada con cero.
- K20 contextualiza el código D en 2020 según el [documento 17](../../3.2-data-understanding/inventario/17_codigos_y_referencias.md), sin reclasificarlo.
- **K12–K22 están validados contra SQL** ([catalogo_kpis.csv](../../3.1-business-understanding/catalogo_kpis.csv)). Los valores de Data Engineering (CG16) coinciden con el recálculo independiente de Luis Monterroso y con `v_kpi_global` (OBS-05). Para 2011–2021:
  - K12 82,34 %
  - K13 12,04 min
  - K14 62,49 %
  - K15 0,89 %
  - K16: avión tardío 39,52 %, aerolínea 32,15 %, NAS 23,22 %, clima 4,96 % y seguridad 0,16 %
  - K17 16,12 min
  - K18 −4,89 min
  - K19 4,89 min
  - K20: A 25,97 %, B 40,95 %, C 14,61 % y D 18,48 %
  - K21 0,60 %
  - K22 796.882.557 min
- **K18 y K19 son el mismo indicador con signo opuesto.** ArrDelay − DepDelay = ActualElapsedTime − CRSElapsedTime, así que K19 = −K18 por construcción. Se conservan los dos porque responden preguntas distintas (duración frente a recuperación del retraso), y el tablero lo explica en la página 5.

## 3. Variables derivadas necesarias para el dashboard

### Del contrato (se reutilizan, no se redefinen)

`estado_vuelo`, `elegible_B`, `elegible_R`, `motivos_exclusion`, `categoria_retraso`, `severidad_retraso`, `retraso_total`, `indicador_puntualidad`, `causas_evaluables`, `retraso_total_causas`, `causa_principal`, `semana_iso`, `anio_iso`, `trimestre`, `es_fin_de_semana`, `ruta_dirigida`, `clave_duplicada`, `sin_dato_llegada`, `velocidad_implicita`, `conteo_aterrizajes_desvio`, `indicador_retorno_aereo_cancelado`, `es_festivo_nominal`, `es_festivo_observado` y `es_dia_festivo`.

Las definiciones están en el [diccionario de derivados](../../3.2-data-understanding/diccionario/diccionario_variables_derivadas.csv).

### Nuevas de BI

| Variable | Tabla | Definición |
| --- | --- | --- |
| elegible_s | fact_vuelos | Población S definida arriba |
| diferencia_duracion | fact_vuelos | ActualElapsedTime − CRSElapsedTime en R con ambas > 0; NULL en otro caso |
| recuperacion_en_vuelo | fact_vuelos | DepDelay − ArrDelay en R con DepDelay presente; NULL en otro caso |
| es_retorno_puerta | fact_vuelos | 1 si FirstDepTime presente; 0 en otro caso |
| anio_mes | dim_fecha | AAAA-MM para series temporales |
| periodo_comparacion | dim_fecha | `2011-2019` o `2020-2021` (separación del contrato) |
| nombre_festivo | dim_fecha | Nombres de eventos agregados por fecha (unión 1:1) |
| franja | dim_bloque_horario | madrugada 0–5, mañana 6–11, tarde 12–17, noche 18–23 |
| tipo_operador | dim_aerolinea | red_principal (AA, AS, CO, DL, HA, UA, US, VX); bajo_costo (B6, F9, FL, G4, NK, WN); regional (9E, EV, MQ, OH, OO, QX, XE, YV, YX) |
| grupo_corporativo_actual | dim_aerolinea | Código absorbente tras fusión: CO→UA, US→AA, FL→WN, VX→AS; el resto, su propio código |
| nombre_actual | dim_aerolinea / dim_aeropuerto | Nombre de la versión vigente (tipo 1) |
| estado_iso | dim_aeropuerto | `US-` + estado_codigo para el mapa por estado; TT se asigna por aeropuerto (GUM → US-GU, SPN → US-MP, PPG → US-AS) |
| lat_long | dim_aeropuerto | `"latitud,longitud"` de la versión vigente (formato de Looker Studio) |
| etiqueta_aeropuerto | dim_aeropuerto | `CODIGO – Ciudad, ST` |
| codigo_ruta | dim_ruta | `ORI-DES` con códigos vigentes |
| rango_distancia | dim_grupo_distancia | corta (< 500 mi, grupos 1–2), media (500–1.499, grupos 3–6), larga (≥ 1.500, grupos 7–11) |

### Campos calculados en Looker Studio (sobre los agregados)

Se escriben una vez en la fuente de datos, no en cada gráfico. Por ejemplo:

```
K03  = SUM(n_p) / NULLIF(SUM(n_r), 0)                     -- formato porcentaje
K08  = SUM(sum_retraso_llegada_min) / NULLIF(SUM(n_r), 0)
K16c = SUM(minutos) / NULLIF(SUM(minutos_total), 0)       -- en agg_causas_mensual
meses_seleccionados = COUNT_DISTINCT(anio_mes)
```

Looker Studio no tiene `NULLIF`. Se usa `CASE WHEN SUM(n_r) = 0 THEN NULL ELSE SUM(n_p) / SUM(n_r) END`.
