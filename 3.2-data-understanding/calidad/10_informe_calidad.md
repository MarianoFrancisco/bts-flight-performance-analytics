# Calidad de los datos

El diagnóstico cubre los 132 archivos mensuales de BTS y 66.794.677 registros. Se evalúan estructura, tipos, identidad, faltantes, coherencia de indicadores, duraciones y cobertura temporal.

| Comprobación | Resultado | Tratamiento |
| --- | --- | --- |
| Cobertura mensual | 132 de 132 meses | Inventario y SHA-256 por archivo |
| Rechazos de estructura | 0 | Conservación de todas las operaciones |
| Copias exactas | 0 | Identificación mediante huella de fila |
| Claves repetidas con contenido distinto | 4 grupos, 8 filas | Conservación y exclusión analítica por identidad |
| Hora programada ausente en la clave | 1 fila | Exclusión mediante bandera |
| Cancelado y desviado simultáneamente | 13 filas | Estado compuesto, fuera de B |
| Llegadas regulares sin medida de llegada | 353 filas | Fuera de R |
| Duraciones negativas | 8 CRSElapsedTime y 9 DivActualElapsedTime | Original conservado; valor analítico nulo |
| Campos Div4/Div5 sin valores | 16 columnas | Fuera de las salidas de consumo |
| Llegadas programadas normalizadas a UTC | 66.793.087 | Verificación contra horario publicado |

## Faltantes y extremos

Los faltantes se interpretan según el estado del vuelo. Una llegada ausente en una operación cancelada no representa puntualidad. Las demoras negativas se conservan como anticipaciones; una duración negativa se inhabilita para los cálculos que la requieren.

Los retrasos extremos permanecen en el histórico con indicadores de calidad. Las causas se utilizan cuando sus cinco componentes están presentes, son no negativos y su suma concuerda con el retraso de llegada dentro de la tolerancia definida.

## Poblaciones de consumo

| Población | Registros |
| --- | --- |
| Programados evaluables B | 66.794.655 |
| Llegadas evaluables R | 65.347.021 |
| Salidas evaluables S | 65.502.198 |
| R con horario programado completo | 65.347.019 |

Los controles por archivo están en [diagnostico_132_meses/](diagnostico_132_meses/). La [evaluación de ingeniería](../../3.3-data-preparation/data-engineer/docs/evaluacion_tecnica.md) y la [conciliación entre capas](../../3.5-evaluation/conciliacion/) describen el curado y los resultados publicados.
