# 2. Fuentes de datos y campos calculados en Looker Studio

## 2.1 Fuentes

En https://lookerstudio.google.com: **Crear → Fuente de datos → BigQuery → proyecto `bts-grupo3` → dataset `bts_grupo3` → vista**. Una fuente por vista:

| Fuente en Looker | Vista | Páginas |
| --- | --- | --- |
| Ruta | `lk_ruta` | 1, 2, 5, 6, 7 |
| Aeropuerto por rol | `lk_aeropuerto_rol` | 3, 6 |
| Distribución | `lk_distribucion` | 4 |
| Segmentos | `lk_segmentos` | 4 |
| Causas | `lk_causas` | 7 |
| Mediana K11 | `lk_mediana` | 1, 2 |
| Excluidos | `lk_excluidos` | 1 |

**Frescura de datos:** 12 horas, el valor por defecto. Los datos solo cambian cuando se recarga BigQuery.

## 2.2 Ajustes de tipo en cada fuente

Se hacen en la pantalla de campos de la fuente, antes de crear el informe.

| Campo | Tipo | Agregación |
| --- | --- | --- |
| `fecha_mes` | Fecha y hora → **Fecha** (la dimensión de periodo no acepta "Año y mes") | Ninguna |
| `mes_key` | Ocultar (Looker lo toma como fecha y lo pone de dimensión de periodo por defecto) | — |
| `anio`, `mes`, `trimestre`, `dia_semana`, `*_airport_id`, `airport_id`, `grupo_retraso_key`, `limite_inferior_min` | **Texto**, o Número sin agregación | Ninguna |
| `origen_lat_long`, `destino_lat_long`, `aeropuerto_geo` | Geo → **Latitud, longitud** | Ninguna |
| `origen_estado_iso`, `destino_estado_iso`, `aeropuerto_estado_iso` | Geo → **Subdivisión de país (1.er nivel)** | Ninguna |
| `n_*`, `sum_*`, `minutos` | Número | Suma |
| `k11_mediana_min` | Número | Ninguna (se usa a través del campo calculado K11, nunca se suman medianas) |
| `*_key`, `version_*` | Ocultar | — |

Los mismos nombres de campo en todas las fuentes (`fecha_mes`, `anio`, `periodo_comparacion`, `codigo_aerolinea`, `aerolinea`, `tipo_operador`, `origen_codigo`, `destino_codigo`, `origen_estado`, `destino_estado`) permiten que un solo control filtre todas las fuentes. `lk_mediana` usa nombres propios (`anio_nivel`, `aerolinea_nivel`…) a propósito: K11 no se recalcula con filtros arbitrarios ([guía DE](../../3.3-data-preparation/data-engineer/docs/guia_consumo_bi.md)).

## 2.3 Campos calculados

Se crean **en la fuente** (no en el gráfico) para que sean iguales en todas las páginas. Todos son cociente de sumas, nunca promedio de tasas. Formatos:

- **Porcentaje:** tipo Número → Porcentaje, con 2 decimales. Looker multiplica por 100.
- **Minutos:** Número con 2 decimales.

Los KPIs de K12 a K22 llevan **"(propuesto)"** en el nombre hasta que el equipo los acepte.

### Fuente Ruta (y la misma lista en Aeropuerto por rol)

| Nombre del campo | Fórmula | Formato |
| --- | --- | --- |
| K01 Vuelos evaluables (B) | `SUM(n_b)` | Número |
| K02 Llegadas evaluables (R) | `SUM(n_r)` | Número |
| K03 Puntualidad de llegada | `SUM(n_p) / SUM(n_r)` | Porcentaje |
| K04 Llegadas retrasadas | `SUM(n_t) / SUM(n_r)` | Porcentaje |
| K05 Cancelaciones | `SUM(n_cancelados) / SUM(n_b)` | Porcentaje |
| K06 Desvíos | `SUM(n_desviados) / SUM(n_b)` | Porcentaje |
| K07 Cumplimiento sobre programados | `SUM(n_p) / SUM(n_b)` | Porcentaje |
| K08 Demora media (min) | `SUM(sum_retraso_llegada_min) / SUM(n_r)` | Minutos |
| K09 Diferencia media con signo (min) | `SUM(sum_retraso_llegada) / SUM(n_r)` | Minutos |
| K10 Severidad media de retrasados (min) | `SUM(sum_retraso_retrasados) / SUM(n_t)` | Minutos |
| K12 Puntualidad de salida (propuesto) | `SUM(n_s_puntual) / SUM(n_s)` | Porcentaje |
| K13 Demora media de salida (propuesto) | `SUM(sum_retraso_salida_min) / SUM(n_s)` | Minutos |
| K14 Llegadas anticipadas (propuesto) | `SUM(n_anticipados) / SUM(n_r)` | Porcentaje |
| K15 Retrasos ≥ 180 min (propuesto) | `SUM(n_severos) / SUM(n_r)` | Porcentaje |
| K17 Rodaje de salida (propuesto) | `SUM(sum_taxi_out) / SUM(n_taxi_out)` | Minutos |
| K18 Duración real − programada (propuesto) | `SUM(sum_diferencia_duracion) / SUM(n_duracion_eval)` | Minutos |
| K19 Recuperación en vuelo (propuesto) | `SUM(sum_recuperacion) / SUM(n_recuperacion_eval)` | Minutos |
| K20 A Aerolínea (propuesto) | `SUM(n_cancel_a) / SUM(n_cancelados)` | Porcentaje |
| K20 B Clima (propuesto) | `SUM(n_cancel_b) / SUM(n_cancelados)` | Porcentaje |
| K20 C NAS (propuesto) | `SUM(n_cancel_c) / SUM(n_cancelados)` | Porcentaje |
| K20 D Seguridad (propuesto) | `SUM(n_cancel_d) / SUM(n_cancelados)` | Porcentaje |
| K21 Retornos a puerta (propuesto) | `SUM(n_retorno_puerta) / SUM(n_b)` | Porcentaje |
| K22 Minutos de retraso (propuesto) | `SUM(sum_retraso_llegada_min)` | Número |
| N_R promedio por mes | `SUM(n_r) / COUNT_DISTINCT(anio_mes)` | Número, 0 decimales |
| N_T Llegadas retrasadas | `SUM(n_t)` | Número |

### Fuente Segmentos

Lleva K01–K10, K12 y K13 con las mismas fórmulas (no tiene taxi, duración, cancelación por motivo ni retornos).

### Fuente Distribución

| Nombre | Fórmula | Formato |
| --- | --- | --- |
| Llegadas R | `SUM(n_r)` | Número |
| Severidad (orden) | `CASE severidad_retraso WHEN "leve_15_59" THEN "1 Leve (15–59)" WHEN "moderado_60_179" THEN "2 Moderado (60–179)" WHEN "severo_180_mas" THEN "3 Severo (≥180)" END` | Texto |
| Categoría (orden) | `CASE categoria_retraso WHEN "anticipado" THEN "1 Anticipado" WHEN "puntual_sin_anticipacion" THEN "2 Puntual" WHEN "retrasado" THEN "3 Retrasado" END` | Texto |

Ordenar el histograma por `limite_inferior_min`. El grupo −2 (< −15) no tiene límite: se ordena con el campo `Orden grupo = IF(grupo_retraso_key = -2, -30, limite_inferior_min)`.

### Fuente Causas

| Nombre | Fórmula | Formato |
| --- | --- | --- |
| Minutos por causa | `SUM(minutos)` | Número |

K16 es la cuota de cada causa sobre los minutos de las cinco causas **del mismo filtro**. En gráficos se usa *Mostrar como → Porcentaje del total* (anillo, o barras apiladas al 100 %). No se divide por `sum_retraso_total_causas` de Ruta.

### Fuente Mediana K11

| Nombre | Fórmula | Formato |
| --- | --- | --- |
| K11 Severidad mediana (min) | `MAX(k11_mediana_min)` | Número |

Con el filtro por `nivel` queda una fila por celda, así que `MAX` devuelve la mediana precalculada sin combinarla. Los gráficos usan este campo con un filtro por `nivel`:

| Uso | Filtro |
| --- | --- |
| K11 total | `nivel = total` |
| K11 por año | `nivel = anio`, dimensión `anio_nivel` |
| K11 por aerolínea y año | `nivel = anio_aerolinea`, dimensiones `anio_nivel` y `aerolinea_nivel` |
| K11 por aeropuerto y año | `nivel = anio_origen` o `anio_destino`, dimensiones `anio_nivel` y `aeropuerto_nivel` |
| K11 mensual | `nivel = mes`, dimensión `anio_mes_nivel` |

## 2.4 Umbrales de ranking

Se aplican como **filtro de gráfico sobre la métrica** `N_R promedio por mes` (Looker filtra después de agregar):

| Entidad | Filtro "cumple" | Filtro "volumen insuficiente" |
| --- | --- | --- |
| Aerolínea | Incluir `N_R promedio por mes ≥ 3000` | Excluir la misma condición |
| Aeropuerto | Incluir `N_R promedio por mes ≥ 1000` | Excluir la misma condición |
| Ruta (provisional) | Incluir `N_R promedio por mes ≥ 150` | Excluir la misma condición |

Crear los seis filtros una vez y reutilizarlos (Recurso → Gestionar filtros).

Looker no admite filtros de métrica en gráficos con funciones analíticas o filas de resumen (por ejemplo, una línea de referencia con cálculo "Total"). En esos gráficos el umbral va dentro de la métrica:

| Nombre | Fórmula | Formato |
| --- | --- | --- |
| K03 aerolíneas con umbral | `CASE WHEN SUM(n_r) / COUNT_DISTINCT(anio_mes) >= 3000 THEN SUM(n_p) / SUM(n_r) END` | Porcentaje |

Las entidades bajo el umbral quedan sin valor y se ocultan o caen al final del orden.
