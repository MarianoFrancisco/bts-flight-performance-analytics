# Entrega del Data Analyst predictivo

**Proyecto:** análisis de vuelos BTS, Grupo 3.
**Responsable:** Luis Monterroso, Data Analyst 2 – Predictivo.
**Fases CRISP-DM:** Modeling (*Construir el modelo*) y Evaluation (*Evaluar el modelo*).
**Fecha:** 11 de diciembre de 2026 (versión 2: población del contrato v1.1 desde el paquete de Data Engineering y umbral operativo P14).

Modelo que anticipa, con la programación del vuelo, si un vuelo llegará con 15 minutos o más de retraso (`ArrDel15`). Usa el paquete de consumo de Data Engineering (`datos/predictivo/`), construido sobre los 132 archivos mensuales de BTS *Reporting Carrier On-Time Performance* (2011–2021, **66 794 677 registros**). La población del modelo es **R con horario programado completo: 65 347 019 vuelos**. Se comparan tres modelos y dos referencias, con partición temporal. Los datos no se versionan en este repositorio.

## Contenido

| Ruta | Contenido |
| --- | --- |
| [resultados/README.md](resultados/README.md) | **Informe de modelado:** variables, diseño de la prueba, métricas, matrices de confusión, modelo elegido, errores por segmento, conclusiones y mejoras futuras. |
| [resultados/](resultados/) | Métricas por partición (CSV), matrices de confusión, curvas ROC y PR, comparación de métricas, importancia de variables, segmentos, ablación y `experiment.json` (versiones, hiperparámetros, umbrales y todas las métricas). |
| [modelos/](modelos/) | Los tres modelos entrenados (`joblib`): M1 regresión logística, M2 Random Forest y M3 Gradient Boosting (elegido). |
| [docs/especificacion_datos_modelado.md](docs/especificacion_datos_modelado.md) | Especificación de datos para el ETL: columnas, 18 predictores, fórmulas de las variables derivadas, filtros, conteos de control por año y particiones. |
| [docs/respuesta_checklist_predictivo.md](docs/respuesta_checklist_predictivo.md) | Respuesta a los 16 puntos pedidos al rol predictivo: objetivo, momento de la predicción, disponibilidad de cada predictor, tratamiento de 2020, fuentes externas, unidades y recursos. |
| [docs/columnas_seleccionadas.csv](docs/columnas_seleccionadas.csv) | Las 48 columnas seleccionadas, con categoría BTS, tipo, uso en el modelo y clasificación (predictor, etiqueta, validación de población, procedencia). |
| [scripts/](scripts/) | Pipeline completo, del 00 al 06 (ver *Reproducción*). |

## Resultado principal

Prueba sobre **2021 completo** (5 878 219 vuelos, 17,2 % con retraso). Umbrales e hiperparámetros elegidos en validación 2019.

| Modelo | ROC-AUC | PR-AUC | F1 | Precisión | Recall |
| --- | --- | --- | --- | --- | --- |
| R1 Regla histórica (origen × hora) | 0,612 | 0,237 | 0,325 | 0,213 | 0,685 |
| M1 Regresión logística | 0,637 | 0,259 | 0,339 | 0,240 | 0,580 |
| M2 Random Forest | 0,653 | **0,292** | 0,347 | 0,248 | 0,576 |
| **M3 Gradient Boosting** | **0,656** | 0,290 | **0,351** | **0,260** | 0,538 |

**Modelo elegido: M3.** Es el mejor en validación (donde se decide). En prueba empata con Random Forest en PR-AUC y lo supera en ROC-AUC, F1, precisión y costo. Es el que mejor resiste 2020 (ROC-AUC 0,607) y el más liviano de los dos modelos de árboles. Con información disponible antes del vuelo, el retraso individual es predecible solo de forma moderada: el modelo sirve para **priorizar riesgo**, no para predecir con certeza cada vuelo. El detalle está en el [informe](resultados/README.md).

**Criterio operativo P14** (recall ≥ 60 % y costo FN:FP de 3:1, umbral elegido en 2019 y congelado): **ningún modelo cumple en 2021**. M3 tiene el menor costo ponderado (0,497), pero detecta el 52,1 % de los retrasos. Ver [§5 del informe](resultados/README.md#5-umbral-operativo-p14-scripts06_umbral_p14py).

## Correspondencia con el contrato del Data Administrator

Según [08_poblaciones_kpis_variables.md](../1-data-administrator/docs/08_poblaciones_kpis_variables.md) y [15_pendientes_dependencias.md](../1-data-administrator/docs/15_pendientes_dependencias.md):

- **Población (contrato v1.1):** el modelo usa **`elegible_R` y `horario_programado_completo`** del paquete de Data Engineering: **65 347 019 registros**, igual al conteo de control del paquete. La versión 1 (10/12) usaba 65 347 023 porque incluía 4 filas de claves repetidas y no incluía 2 registros de R sin horario; esa diferencia quedó resuelta.
- **P12, lista predictiva y horizonte:** cubierto por `docs/columnas_seleccionadas.csv` y `docs/respuesta_checklist_predictivo.md` (§3: predicción el día del vuelo, antes de la salida programada).
- **P13, particiones y preprocesamiento:** cubierto por `docs/especificacion_datos_modelado.md` (§3) y el informe. 2020 no entra en entrenamiento, validación ni prueba principal; se usa solo como prueba de robustez.
- **P14, evaluación y selección:** referencias R0 y R1, tres candidatos, matrices de confusión, métricas por período y segmento, y umbral con el [criterio operativo](../1-data-administrator/docs/09_contratos_analiticos.md#criterio-operativo-p14) (revisión 1.2): elegido en 2019, congelado y aplicado a 2021 y 2020. **Veredicto: incumplimiento**, ningún modelo llega al 60 % de recall en 2021 (M3: 52,1 %). Queda documentado con su causa en el informe.
- **Festivos (P08):** `dias_a_feriado` usa las fechas **observadas** del calendario federal (`pandas USFederalHolidayCalendar`), igual que `es_dia_festivo` del contrato. Esto incluye el 31/12/2021 (Año Nuevo de 2022) y el 18/06/2021 (Juneteenth).
- **Nombres:** la variable `week` del modelo equivale a `semana_iso` del contrato.

## Reproducción

Requiere Python 3.14. El pipeline completo tarda unos 30 minutos en una laptop con 32 GB de RAM, más la descarga.

```bash
pip install -r requirements.txt

# Carpeta de datos: por defecto 4-data-analyst-predictivo/datos/ (ignorada por git).
# Para usar otra:  export PRED_DATOS=/ruta/a/datos   (PowerShell: $env:PRED_DATOS = "D:\ruta\a\datos")

# Datos del modelo: extraer datos/predictivo/ de Data_Engineering_Datos_Consumo.zip (Data Engineering)
# en $PRED_DATOS/etl_mariano/consumo/ (o definir PRED_ETL con la ruta a esa carpeta datos/predictivo).
python scripts/03_build_features.py      # población R + horario completo, variables y particiones (~2 min)
python scripts/04_train_models.py        # 3 modelos + 2 referencias, métricas y gráficos (~16 min)
python scripts/05_ablation_and_plots.py  # sensibilidad sin las variables de rotación del avión (~3 min)
python scripts/06_umbral_p14.py          # umbral operativo P14 y veredicto (~3 min)

# Verificación independiente desde los datos crudos de BTS (opcional):
python scripts/00_download_bts.py        # 132 zips de TranStats (~3,1 GB)
python scripts/01_extract_to_parquet.py  # 48 columnas -> Parquet por año, manifiesto con SHA-256 (~4 min)
python scripts/02_validate_parquet.py    # controles por año y conciliación con el resumen oficial
```

Con `SMOKE=1`, el script 04 hace una prueba rápida (menos de un minuto) con muestras pequeñas y escribe en `modelos_smoke/` y `resultados_smoke/`, también ignoradas por git.

Los modelos se cargan con `joblib.load("modelos/M3_gradient_boosting.joblib")` y necesitan la misma versión de scikit-learn. Reciben un `DataFrame` con las 18 columnas de `resultados/features_meta.json`.

## Limitaciones

Desde 2018 la fuente no incluye entre 5 y 10 aerolíneas regionales que sí aparecen en el resumen oficial; 2011–2017 concilia exactamente. `tail_leg` usa la matrícula que BTS publica, que es la del avión que efectivamente voló; sin esa variable el ROC-AUC baja de 0,656 a 0,651. El modelo está mal calibrado en meses de baja demora: en enero de 2021 marca el 38 % de los vuelos cuando solo se retrasó el 10 %. Por eso, con el umbral P14 congelado, el recall de 2021 queda bajo el mínimo. No usa datos meteorológicos.
