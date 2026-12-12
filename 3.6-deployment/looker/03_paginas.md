# 3. Construcción página por página

Cada página sigue su [wireframe](../wireframes/README.md) y el [mockup](../mockups/README.md). Las fórmulas están en [02](02_fuentes_y_campos.md).

## 3.0 Configuración común

**Tema y diseño:** fuente Roboto, fondo `#f1f3f4`, tarjetas blancas sin sombra y acento `#1a73e8`. Lienzo de 1200 × 900 px. Navegación con pestañas superiores (Diseño → Navegación → Superior).

**Encabezado de todas las páginas**, como elementos a nivel de informe (*Convertir en elemento de informe*):

- Título "Vuelos EE. UU. 2011–2021 · Puntualidad aérea" y subtítulo "BTS On-Time Performance · Grupo 3 · contrato v1.1".
- Controles:
  - **Periodo:** control de intervalo de fechas sobre `fecha_mes`, por defecto *Fijo* de 2011-01-01 a 2021-12-31. La comparación "Δ vs año anterior" de las tarjetas usa *Periodo anterior → Año anterior*.
  - **Comparación:** desplegable sobre `periodo_comparacion` (2011-2019 / 2020-2021).
  - **Aerolínea:** desplegable con búsqueda sobre `aerolinea`.
  - **Origen** y **Destino:** desplegables sobre `origen_codigo` y `destino_codigo`.
  - **Estado de origen:** desplegable sobre `origen_estado`.
- Pie con el texto fijo "Fuente: BTS TranStats, Reporting Carrier On-Time Performance · agregados de Data Engineering · K12–K22 son propuestos", más una tabla mínima de Ruta con `version_datos` y `version_reglas` ([04 §6](../diseno/04_requerimientos_dashboard.md#6-requerimientos-de-consumo-y-actualización)).

**Gráficos de barras y líneas:** un solo eje. Nunca se usa doble eje: dos medidas de escala distinta van en dos gráficos.

## Página 1. Resumen

| Elemento | Tipo | Fuente | Dimensión | Métricas y ajustes |
| --- | --- | --- | --- | --- |
| Seis tarjetas | Cuadro de resultados | Ruta | — | K01, K03, K04, K05, K06 y K08. Comparación con el año anterior y color invertido en K04, K05, K06 y K08 (subir es malo). Subtítulo con su población: "(B)" o "(R)" |
| K03 mensual | Serie temporal | Ruta | `fecha_mes` | K03. Línea de referencia = K03 total |
| N_B mensual | Gráfico de barras | Ruta | `fecha_mes` | K01. Va debajo del anterior, con el mismo ancho |
| Severidad | Dos tarjetas | Ruta / Mediana K11 | — | K10 desde Ruta. K11 Severidad mediana (min) desde Mediana con `nivel = total`, con nota "K11 sin filtros: 38 min en 2011–2021" |
| K07 | Cuadro de resultados | Ruta | — | K07 "(B)" |
| Mapa de calor | Tabla dinámica con mapa de calor | Ruta | Filas `anio`, columnas `mes` | K04. Interacción: *Filtro cruzado* activado |
| Excluidos de B | Tabla | Excluidos | `motivo_principal` | Recuento de registros. Debajo, tabla con detalle de fecha, aerolínea, vuelo, origen, destino y motivos (22 filas) |

Texto fijo: "B = operaciones evaluables (66.794.655). R = llegadas evaluables (65.347.021). Las 22 filas fuera de B se listan aparte". Banda o nota "2020–2021: pandemia COVID-19".

## Página 2. Puntualidad por aerolínea

**Controles de página:** `tipo_operador` y un control de dimensión (*Dimensión desplegable*) entre `aerolinea` y `grupo_corporativo_actual`.

| Elemento | Tipo | Fuente | Dimensión | Métricas y ajustes |
| --- | --- | --- | --- | --- |
| K03 por aerolínea | Barras horizontales | Ruta | `aerolinea` (o el control de dimensión) | K03, orden descendente. Línea de referencia = media de K03. Filtro de umbral "aerolínea cumple" |
| K03 anual | Gráfico de líneas | Ruta | `anio`, desglose `codigo_aerolinea` | K03. Máximo 6 series y el resto en "Otros" (Estilo → Agrupar el resto) |
| Tabla | Tabla | Ruta | `codigo_aerolinea`, `aerolinea_historica` | N_B, N_R, K03, K04, K05, K06, K08, K09, K10. Barras de formato condicional en K03 y K04. Paginada |
| K11 por aerolínea | Tabla | Mediana K11 | `anio_nivel`, `aerolinea_nivel` | K11 Severidad mediana (min), filtro `nivel = anio_aerolinea` |

Textos fijos:

- "EV, 9E, MQ, OH y YX reutilizan código: la tabla muestra el nombre del tramo (`aerolinea_historica`)."
- "Desde 2018 hay aerolíneas regionales que no reportan en esta fuente: los volúmenes antes y después no se comparan directamente."

## Página 3. Mapa de aeropuertos

**Control de rol:** desplegable sobre `rol` en Aeropuerto por rol.

- **Selección única**, por defecto **Origen** y sin opción "Todos".
- Si se ven los dos roles a la vez, cada vuelo cuenta dos veces.

| Elemento | Tipo | Fuente | Dimensión | Métricas y ajustes |
| --- | --- | --- | --- | --- |
| Mapa de burbujas | Google Maps → Burbujas | Aeropuerto por rol | Ubicación `aeropuerto_geo`, ID `airport_id`, etiqueta `aeropuerto_etiqueta` | Tamaño K01. Color K04 (secuencial, un tono). Interacción: filtro cruzado |
| Coroplético | Mapa geográfico | Aeropuerto por rol | `aeropuerto_estado_iso`, zoom Estados Unidos | Color K04 |
| Aeropuerto seleccionado | Tarjetas | Aeropuerto por rol | — | N_B, N_R, K03, K04, K08. Responden al clic en la burbuja |
| Top 10 por K04 | Tabla | Aeropuerto por rol | `aeropuerto_etiqueta` | K04 ascendente, N_R. Filtro "aeropuerto cumple" (≥ 1.000) |

El mapa de Google cubre AK, HI, PR, VI y el Pacífico con zoom, así que no hace falta una lista aparte.

## Página 4. Distribución de retrasos

| Elemento | Tipo | Fuente | Dimensión | Métricas y ajustes |
| --- | --- | --- | --- | --- |
| Histograma | Barras verticales | Distribución | `grupo_retraso` ordenado por `Orden grupo` | Llegadas R. Color por `Categoría (orden)` |
| Categoría | Anillo | Distribución | `Categoría (orden)` | Llegadas R, como porcentaje |
| Severidad por año | Barras apiladas al 100 % | Distribución | `anio`, desglose `Severidad (orden)` | Llegadas R. Filtro `categoria_retraso = retrasado` |
| K04 por franja | Barras | Segmentos | `franja` (madrugada, mañana, tarde, noche) | K04. Filtro: excluir `desconocida` |
| K04 por día | Barras | Segmentos | `dia_semana_etiqueta` | K04 |
| Festivo vs no festivo | Tabla de 2 filas | Segmentos | `festivo` | K04, N_R |
| K04 por distancia | Barras | Segmentos | `rango_distancia` | K04 |

Texto fijo:

- "Solo llegadas de R. Los grupos −99 y −98 (no evaluables) no se dibujan."
- "Los cortes por franja, día, festivo y distancia vienen del agregado por aeropuerto de origen. No responden al filtro de destino y no se combinan con el histograma."

## Página 5. Programado vs real (propuesto)

Encabezado de página: "K12, K13 y K17–K19 representan puntualidad de salida y diferencias entre programación y operación."

| Elemento | Tipo | Fuente | Dimensión | Métricas y ajustes |
| --- | --- | --- | --- | --- |
| Cinco tarjetas | Cuadro de resultados | Ruta | — | K12, K13, K09, K18, K19 |
| Salida vs llegada | Serie temporal | Ruta | `fecha_mes` | K12 y K03 (misma unidad, un eje) |
| Dispersión por aerolínea | Dispersión | Ruta | `codigo_aerolinea` | X = K13, Y = K08, tamaño = N_R |
| K18 por aerolínea | Barras horizontales | Ruta | `codigo_aerolinea` | K18, con línea de referencia en 0 (negativo = vuela más rápido que lo programado) |
| K17 por origen | Tabla con barras | Ruta | `origen_etiqueta` | K17, N_R. Filtro "aeropuerto cumple", top 20 |

## Página 6. Rankings

| Elemento | Tipo | Fuente | Dimensión | Métricas y ajustes |
| --- | --- | --- | --- | --- |
| Entidad | Control de dimensión | Ruta / Aeropuerto por rol | — | Aerolínea (`aerolinea`), aeropuerto (`aeropuerto_etiqueta` con control de rol) y ruta (`origen_codigo` + `destino_codigo`). Una sección por entidad si el control no alcanza |
| Mejores 10 | Tabla | Según entidad | Entidad | K04 ascendente, N_R, K08 y Δ año anterior. Filtro "cumple" del umbral de la entidad |
| Peores 10 | Tabla | Según entidad | Entidad | K04 descendente, con las mismas columnas y el mismo filtro |
| Volumen insuficiente | Tabla | Según entidad | Entidad | N_R promedio por mes y K04 (informativo). Filtro "volumen insuficiente" |

Texto fijo: "Umbrales: aerolínea ≥ 3.000, aeropuerto ≥ 1.000 y ruta ≥ 150 (provisional) llegadas de R por mes en promedio."

## Página 7. Causas, cancelaciones y desvíos

| Elemento | Tipo | Fuente | Dimensión | Métricas y ajustes |
| --- | --- | --- | --- | --- |
| K16 | Anillo | Causas | `causa_etiqueta` | Minutos por causa, como porcentaje |
| K16 por año | Barras apiladas al 100 % | Causas | `anio`, desglose `causa_etiqueta` | Minutos por causa |
| K05 mensual | Serie temporal | Ruta | `fecha_mes` | K05 |
| K06 mensual | Serie temporal | Ruta | `fecha_mes` | K06 (gráfico aparte: escala distinta) |
| K20 por año | Barras apiladas al 100 % | Ruta | `anio` | Las cuatro métricas `SUM(n_cancel_a)`, `SUM(n_cancel_b)`, `SUM(n_cancel_c)` y `SUM(n_cancel_d)`, renombradas A Aerolínea, B Clima, C NAS y D Seguridad |
| Tabla de estados | Tabla | Ruta | `codigo_aerolinea` (o `origen_etiqueta`) | N_B, K05, K06, K21 y `SUM(n_excluidos)` |

Textos fijos:

- "WeatherDelay es demora atribuida al clima, no una observación meteorológica. Las causas son autorreportadas y prorrateadas por BTS."
- "Código D en 2020: se muestra como lo reporta BTS, sin reclasificar."

## 3.8 Publicar

1. **Compartir → Gestionar el acceso:** "Cualquier usuario de Internet con el enlace puede ver".
2. Las fuentes de BigQuery se dejan con **credenciales del propietario**, para que los lectores no necesiten acceso al proyecto.
3. Pegar el enlace en [README.md](README.md) y en el registro de validación.
