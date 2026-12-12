# Resumen del ETL y de la calidad de los datos

El punto de partida son los 132 CSV mensuales de BTS (28 GiB, 66.794.677 registros con 109 campos y una columna final vacía). Antes de tocar nada se inventariaron con su SHA-256 y se dejaron como solo lectura; al final del proceso los 132 hashes siguen siendo idénticos. Python lee cada mes por lotes, valida la estructura y los tipos sin perder información, ejecuta los controles de calidad del Data Administrator (Q01–Q15) y los complementarios de Data Engineering (C01–C12), y deja un staging comprimido por mes con el número de línea original y la huella de cada fila. Ningún registro se rechazó: leídos = staging = 66.794.677.

Ese staging se carga en PostgreSQL 17.4 (que corre en Docker) con COPY, un mes por transacción, y desde ahí todo continúa en SQL. Primero se calcula la identidad global entre archivos (copias exactas y claves repetidas), y luego cada mes se transforma a la capa curada aplicando las reglas RD01–RD14: tipificación, banderas de población, motivos de exclusión, variables derivadas, calendario de festivos, catálogos y horas normalizadas a UTC. Con la capa curada se construyen las dimensiones a partir de los catálogos originales de BTS, las tablas de hechos y los agregados. Las salidas de este paquete se exportan de esas tablas y vistas.

## Cifras de control

| Comprobación | Resultado |
|---|---|
| Archivos y periodos | 132 de 132 (2011-01 a 2021-12) |
| Registros RAW / staging / curado / fact_vuelos | 66.794.677 en cada capa, periodo por periodo |
| Rechazos técnicos | 0 |
| Copias exactas / claves repetidas distintas / claves incompletas / estados 1/1 | 0 / 4 grupos (8 filas) / 1 / 13 |
| Q01–Q15 con incumplimientos | Q10 = 1, Q12 = 353, Q14 = 17; el resto en 0 |
| Grupos de retraso BTS frente a ArrDelay en R | 100 % coherentes |
| Causas evaluables | 11.875.651 de 11.875.654 llegadas retrasadas (3 con alguna causa faltante) |
| Llegadas programadas normalizadas a UTC | 66.793.087 (99,998 %) |
| Zonas IANA | 452 aeropuertos, todas verificadas contra el offset de BTS |
| Controles globales CG01–CG20 | Todos los de clase error cumplen, incluida la igualdad exacta entre KPIs calculados desde el detalle y desde los agregados |
| SQL de referencia K01–K22 (PostgreSQL y DuckDB) | Iguales a las vistas de indicadores (0 diferencias); en 2019, el detalle del dataset descriptivo da los mismos K01–K22 que el agregado (K11 = 41 min) |

Las cifras de identidad, Q10, Q12, Q14 y códigos especiales coinciden con el diagnóstico independiente del Data Administrator, y la población R coincide con la que obtuvo el análisis predictivo por su cuenta.

## Trazabilidad e idempotencia

Cada fila conserva el mes y la línea del CSV de donde salió (`vuelo_id`, `periodo`, `registro_ordinal`), y cada tabla y archivo exportado guarda la huella de sus dependencias. Repetir el proceso no duplica nada: cada mes se reemplaza completo dentro de una transacción, y si cambia un insumo (un CSV, una regla, una dimensión) solo se reprocesa lo que depende de él. Las exportaciones de este paquete están verificadas contra la base: 9 métricas por mes en los datasets descriptivo y predictivo, y SHA-256 de todos los archivos.

## Infraestructura

La base definitiva corre en PostgreSQL 17.4 dentro de Docker (WSL2 y Docker Compose), publicada solo en `127.0.0.1:5433`. Se migró con un respaldo lógico (`pg_dump`/`pg_restore`) y se comparó campo por campo con la instancia de origen (12 de 12 comprobaciones iguales). Las pruebas del ETL (unitarias, de integración, de aceptación y una prueba integral desde los CSV de enero de 2011) y las de persistencia se ejecutaron contra ese contenedor.
