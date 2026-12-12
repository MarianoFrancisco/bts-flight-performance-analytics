# Modelo dimensional físico

El diseño funcional del modelo es del BI Analyst: una constelación con dos tablas de hechos que comparten dimensiones conformadas, más agregados mensuales para el tablero. A Data Engineering le tocó la implementación física en SQL, es decir, los tipos, las claves, las restricciones, el particionamiento, los índices y la carga. El DDL está en `sql/ddl/08_dw.sql` y la carga en `sql/transformacion/30_dimensiones.sql`, `40_hechos_periodo.sql` y `50_agregados.sql`.

La estructura utiliza `dw.fact_vuelos`, `dw.dim_aerolinea`, `dw.dim_aeropuerto` y `dw.dim_fecha`, junto con dimensiones de ruta, estado, bloques horarios, grupos de distancia/retraso y lote de carga. El modelo conserva identificadores, fechas, medidas operativas y claves de relación.

## 1. Diagramas

El diagrama simplificado (`diagramas/modelo_dimensional.png`) se generó a partir de las claves foráneas reales de la base y sirve para exponer el modelo. El diagrama físico de abajo agrega las claves, los tipos principales y las cardinalidades.

[Modelo dimensional](../../../3.4-modeling/diseno_bi/modelo/modelo_estrella.mmd)

```mermaid
erDiagram
    dim_fecha ||--o{ fact_vuelos : "fecha_key"
    dim_aerolinea ||--o{ fact_vuelos : "aerolinea_key"
    dim_aeropuerto ||--o{ fact_vuelos : "aeropuerto_origen_key"
    dim_aeropuerto ||--o{ fact_vuelos : "aeropuerto_destino_key"
    dim_ruta ||--o{ fact_vuelos : "ruta_key"
    dim_bloque_horario ||--o{ fact_vuelos : "bloque_salida_key / bloque_llegada_key"
    dim_estado_vuelo ||--o{ fact_vuelos : "estado_vuelo_key"
    dim_grupo_retraso ||--o{ fact_vuelos : "grupo_retraso_llegada_key / salida"
    dim_grupo_distancia ||--o{ fact_vuelos : "grupo_distancia_key"
    dim_lote_carga ||--o{ fact_vuelos : "lote_key"
    fact_vuelos ||--o{ fact_desvio_aterrizaje : "vuelo_id (1:0..3)"
    dim_aeropuerto ||--o{ fact_desvio_aterrizaje : "aeropuerto_key"
    dim_fecha ||--o{ agg_ruta_mensual : "mes_key"
    dim_aerolinea ||--o{ agg_ruta_mensual : "aerolinea_key"
    dim_aeropuerto ||--o{ agg_ruta_mensual : "origen / destino"
    fact_vuelos {
        bigint vuelo_id PK "periodo x 10^7 + línea; RANGE por mes"
        int periodo
        int fecha_key FK
        int aerolinea_key FK
        int aeropuerto_origen_key FK
        int aeropuerto_destino_key FK
        int ruta_key FK
        smallint estado_vuelo_key FK
        boolean elegible_b
        boolean elegible_r
        boolean elegible_s
        smallint retraso_salida
        smallint retraso_llegada
        smallint distancia
    }
    fact_desvio_aterrizaje {
        bigint vuelo_id PK
        smallint secuencia PK "1 a 3"
        int aeropuerto_key FK
    }
    dim_aerolinea {
        int aerolinea_key PK
        int dot_id_aerolinea
        varchar codigo_aerolinea
        varchar nombre_aerolinea "nombre del tramo"
        varchar nombre_actual
        date fecha_inicio_vigencia "EXCLUDE sin solapes"
        date fecha_fin_vigencia
    }
    dim_aeropuerto {
        int aeropuerto_key PK "= AirportSeqID"
        int airport_id
        varchar codigo_aeropuerto
        varchar zona_iana
        date fecha_inicio_vigencia
        date fecha_fin_vigencia
    }
```

## 2. Tablas, granularidad y claves

| Tabla | Tipo | Grano | Clave primaria | Filas |
|---|---|---|---|---|
| `fact_vuelos` | Hechos | Operación reportada, incluidas las excluidas de B/R | `vuelo_id` | 66.794.677 |
| `fact_desvio_aterrizaje` | Hechos | Vuelo × aterrizaje de desvío (secuencia 1–3) | (`vuelo_id`, `secuencia`) | 165.854 |
| `dim_fecha` | Dimensión | Día de 2011 a 2021 | `fecha_key` (AAAAMMDD) | 4.019 |
| `dim_aerolinea` | Dimensión SCD2 | Versión por DOT_ID, código y tramo de L_CARRIER_HISTORY | `aerolinea_key` | 32 |
| `dim_aeropuerto` | Dimensión SCD2 de rol múltiple | Versión por AirportSeqID | `aeropuerto_key` = AirportSeqID | 1.813 |
| `dim_ruta` | Dimensión | Par dirigido origen–destino (AirportID) | `ruta_key` | 9.023 |
| `dim_bloque_horario` | Dimensión de rol múltiple | Bloque horario de L_DEPARRBLK | `bloque_horario_key` | 20 |
| `dim_estado_vuelo` | Dimensión | Estado y motivo de cancelación | `estado_vuelo_key` | 10 |
| `dim_grupo_retraso` | Dimensión de rol múltiple | Grupo BTS de 15 minutos | `grupo_retraso_key` | 17 |
| `dim_grupo_distancia` | Dimensión | Grupo de 250 millas | `grupo_distancia_key` | 12 |
| `dim_lote_carga` | Dimensión de auditoría | Archivo mensual cargado | `lote_key` = periodo | 132 |
| `agg_ruta_mensual` | Agregado | Mes × aerolínea × origen × destino | compuesta | 972.177 |
| `agg_distribucion_mensual` | Agregado | Lo anterior × grupo de retraso (solo R) | compuesta | 6.857.712 |
| `agg_causas_mensual` | Agregado | Lo anterior × causa (solo causas evaluables) | compuesta | 4.421.230 |
| `agg_mediana` | Agregado no aditivo | Nivel × clave × periodo (K11) | compuesta | 7.616 |
| `agg_segmentos_mensual` | Agregado | Mes × aerolínea × origen × día de semana × festivo × franja × distancia | compuesta | 4.659.261 |

`fact_vuelos` tiene 12 claves foráneas N:1 hacia 9 dimensiones. El aeropuerto aparece dos veces (origen y destino) y lo mismo pasa con el bloque horario y el grupo de retraso (salida y llegada); es la misma dimensión usada con distintos roles, y en la capa `publica` hay vistas con alias para cada rol (`v_aeropuerto_origen`, `v_aeropuerto_destino`). Las dimensiones son conformadas porque las comparten las dos tablas de hechos y los agregados. Por eso el modelo es una constelación de hechos y no una estrella simple: hay dos tablas de hechos con granos distintos (vuelo y aterrizaje de desvío) que usan las mismas dimensiones.

`fact_vuelos` trae las medidas en minutos y millas: retrasos de salida y llegada con signo, minutos no negativos, rodajes, duraciones programadas y reales (en versión analítica, nula si no eran positivas), distancia, las cinco causas de retraso y `retraso_total_causas`, además de las banderas `elegible_b`, `elegible_r`, `elegible_s` y la lista `motivos_exclusion`.

## 3. Cardinalidad garantizada

Unir los hechos con todas sus dimensiones devuelve exactamente las 66.794.677 filas (validación TC13 del BI, ejecutada sobre la base en Docker). Esto no es casualidad, lo garantiza el diseño físico:

- todas las claves foráneas son `NOT NULL` y apuntan a claves primarias o únicas;
- en `dim_aerolinea`, una restricción `EXCLUDE USING gist` impide que dos versiones del mismo DOT_ID y código se superpongan en el tiempo, de modo que la resolución por fecha nunca devuelve dos filas;
- en `dim_aeropuerto` el hecho guarda directamente el AirportSeqID que informa BTS para ese vuelo, así que no hay que resolver vigencias en la consulta;
- cada dimensión de catálogo tiene un miembro desconocido (−1; en `dim_grupo_retraso` es −98, porque −1 es un código BTS válido), y una clave sin resolver apunta a él en lugar de perder la fila. `dim_lote_carga` no lo tiene ni lo necesita: cada hecho apunta al archivo mensual del que salió.

En el histórico no hay claves sin resolver de fecha, aerolínea, aeropuerto, ruta, estado, distancia ni lote. Solo quedan en el miembro desconocido 1 bloque horario de salida y 2 de llegada (TC14): el WN 935 del 12/07/2012 (sin `CRSDepTime`, `DepTimeBlk` ni `ArrTimeBlk` en el CSV, y fuera de B por clave incompleta) y el VX 1315 del 01/07/2012 (sin `CRSArrTime` ni `ArrTimeBlk`). No se imputan.

## 4. SCD2

| Dimensión | Por qué cambia | Cómo se implementó | Ejemplo verificado |
|---|---|---|---|
| `dim_aerolinea` | Un mismo código pasó por varias empresas | Una versión por tramo de L_CARRIER_HISTORY; como el catálogo solo publica años, el año en que se cruzan dos tramos tiene una versión de transición explícita | EV: Atlantic Southeast Airlines en 2011 (327.845 vuelos) y ExpressJet Airlines Inc. en 2015 (571.977), con el mismo código |
| `dim_aeropuerto` | BTS crea un AirportSeqID nuevo cuando cambia un atributo | La clave es el AirportSeqID y la vigencia sale de Master Coordinate | ATL: SeqID 1039703 en junio de 2011 y 1039704 en julio de 2011, mismo AirportID 10397 |

Para series continuas se usa `nombre_actual` (tipo 1); para el detalle histórico, `nombre_aerolinea`. En los mapas se agrupa por `airport_id`: 443 de los 453 aeropuertos tienen más de una versión, pero todas las versiones de un mismo `airport_id` comparten las coordenadas (`lat_long`), así que agrupar por `airport_id` da una sola burbuja por aeropuerto.

Las versiones de aerolínea se crearon para los años con vuelos observados. Por eso hay huecos de vigencia en códigos que no aparecen algunos años en el archivo: 9E no tiene vuelos en 2011–2012 ni en 2014–2017, y MQ no los tiene en 2016–2017. Los huecos no se rellenan y no hacen perder registros: ningún vuelo queda en el miembro desconocido de aerolínea.

## 5. Particionamiento e índices

| Tabla | Particionamiento | Motivo |
|---|---|---|
| `staging.vuelos` | LIST por periodo (132 particiones) | Reemplazar un mes completo con `TRUNCATE` dentro de la transacción de carga |
| `curado.vuelo` | LIST por periodo (132) | Reconstruir un mes sin tocar los demás |
| `fact_vuelos` | RANGE por `vuelo_id` (132, una por mes) | Clave primaria simple (`vuelo_id`) que puede referenciar `fact_desvio_aterrizaje`, y consultas por periodo que leen solo su partición |

Cada mes se construye en una tabla nueva y se adjunta con `ATTACH PARTITION` en la misma transacción que retira la anterior, de modo que una interrupción nunca deja medio mes cargado.

| Índice | Tabla | Uso |
|---|---|---|
| `pk_fact_vuelos (vuelo_id)` | `fact_vuelos` (en cada partición) | Identidad y unión con desvíos y con la capa curada |
| PK compuesta | Cada agregado | Unicidad del grano y acceso por mes, aerolínea y ruta |
| `ex_dim_aerolinea_sin_solape` (gist) | `dim_aerolinea` | SCD2 sin solapes |
| `dim_aeropuerto_airport_seq_id_key`, `ix_dim_aeropuerto_id` | `dim_aeropuerto` | Versión exacta y agrupación por aeropuerto |
| `uq_dim_ruta (origen_airport_id, destino_airport_id)` | `dim_ruta` | Un par dirigido por ruta |
| `uq_dim_estado (estado_vuelo, codigo_cancelacion) NULLS NOT DISTINCT` | `dim_estado_vuelo` | Combinación única aunque el código sea nulo |
| `ix_desvio_periodo` | `fact_desvio_aterrizaje` | Reemplazo por mes |

No agregamos índices secundarios a `fact_vuelos` porque el consumo masivo pasa por los agregados y las exportaciones Parquet, y cada índice sobre 66,8 millones de filas cuesta alrededor de 1,4 GB.

## 6. Agregados

Los agregados se construyen desde `fact_vuelos`, nunca desde los CSV. Cuatro de ellos (`agg_ruta_mensual`, `agg_distribucion_mensual`, `agg_causas_mensual` y `agg_segmentos_mensual`) son mensuales y guardan solo medidas aditivas (`n_b`, `n_r`, `n_p`, `n_t`, sumas de minutos, cancelados por motivo, etc.), de modo que las tasas se recalculan en cualquier corte como cociente de sumas. El quinto, `agg_mediana`, no es aditivo: las medianas no se pueden sumar ni promediar, así que se calculan desde el detalle solo para los niveles que pidió el BI (total, año, año × aerolínea, año × origen, año × destino y mes) y no admiten otros filtros. `agg_segmentos_mensual` es una extensión de Data Engineering: el grano mes × ruta del diseño no tiene día de semana, festivo, franja ni distancia, y sin este agregado los filtros de página del tablero se aplicarían sobre datos que no tienen esos atributos. La suma de `n_b` de `agg_ruta_mensual` coincide con el conteo de B en `fact_vuelos` en los 132 meses (TC17).

## 7. Ajustes al diseño recibido

| Diseño del BI | Implementación | Motivo |
|---|---|---|
| `aeropuerto_key` generado | `aeropuerto_key` = AirportSeqID | Entero estable, único y trazable al catálogo |
| Vigencias de aerolínea por año | Versión de transición en los años con dos tramos | No inventar la fecha exacta del cambio |
| Medidas `NUMERIC(7,2)` | `smallint` | Minutos y millas enteros verificados; ocupan menos espacio |
| Total de la celda en `agg_causas_mensual` | Denominador = suma de las cinco causas | Evita duplicar el denominador de K16 al sumar filas |
| Filtros de página sobre agregados mensuales | `agg_segmentos_mensual` | El grano mensual no tiene esos atributos |
| `elegible_s` y K12–K22 | Implementados con el sufijo `_propuesto` en las vistas mientras no tengan aceptación final | No alteran B, R ni K01–K11; el Data Administrator aceptó sus definiciones para validación técnica (revisión 1.2) |

## 8. Tablas auxiliares que no forman parte del modelo dimensional

| Esquema | Contenido | Uso |
|---|---|---|
| `staging` | `vuelos`: 109 campos tipificados y linaje | Carga técnica |
| `curado` | `vuelo`, identidad, copias exactas y claves repetidas | Capa curada común |
| `ref` | Catálogos BTS, calendario, festivos, zonas IANA, motivos de exclusión | Referencia para dimensiones y reglas |
| `control` | Archivos fuente, ejecuciones, cargas, transformaciones, huellas, marcador de instancia | Auditoría e idempotencia |
| `calidad` | Reglas, resultados por mes, hallazgos fila a fila, controles globales | Calidad de datos |
| `clima` | Estaciones, observaciones y vista del piloto NOAA | Enriquecimiento piloto |
| `publica` | Vistas de consumo y de KPI | Publicación |

El diccionario físico completo, generado desde el catálogo de PostgreSQL, está en `diccionario_de_datos.md`, y el orden de ejecución de los scripts SQL en el manual técnico (sección 7).
