# Matrices de confusión e indicadores validados

Se usa la orientación: filas = clase real, columnas = predicción. Clase positiva: llegada con ≥15 minutos de retraso. Test: 2021 completo, 5.878.219 vuelos; positivos reales=1.010.332 y negativos reales=4.867.887.

## Modelo M3, criterio P14

| Clase real | Predicción a tiempo | Predicción retrasado |
| --- | --- | --- |
| A tiempo | 3.395.721 VN | 1.472.166 FP |
| Retrasado | 483.554 FN | 526.778 VP |

Umbral elegido en 2019 y congelado: 0,5126506231630407. Recall=VP/(VP+FN)=52,14 %; precisión=VP/(VP+FP)=26,35 %; costo=(3·FN+FP)/N=0,4972301985. No cumple recall ≥60 %.

## Modelo M3, criterio de máximo F1

| Clase real | Predicción a tiempo | Predicción retrasado |
| --- | --- | --- |
| A tiempo | 3.320.058 VN | 1.547.829 FP |
| Retrasado | 466.564 FN | 543.768 VP |

Umbral de F1: 0,5059093525996659. Recall=53,82 %; precisión=26,00 %. Esta matriz no se utiliza para decidir el cumplimiento de P14.

## Validación y evidencia

[matrices_confusion_validadas.csv](matrices_confusion_validadas.csv) reúne **10 matrices**: R0, R1, M1, M2 y M3, con ambos criterios. Se verificaron VN+FP+FN+VP=N, los marginales de clases, recall, precisión y accuracy cuando aparece en el CSV fuente; para P14 también (3·FN+FP)/N. Los resultados coinciden con los indicadores publicados dentro de tolerancia 1e-12.

Fuentes: [máximo F1](predictivo/resultados/metrics_test_2021.csv), [P14](predictivo/resultados/p14_umbral_metricas.csv) y [umbrales](predictivo/resultados/p14_umbral.json). Imágenes: [P14](../3.2-data-understanding/eda/notebooks/EDA_descriptivo_Grupo3.ipynb) y [máximo F1](../3.2-data-understanding/eda/notebooks/EDA_descriptivo_Grupo3.ipynb). Para 2020 se incluyen los CSV y las imágenes de robustez en `predictivo/resultados/`.

Las métricas se calculan desde los conteos de las matrices. ROC-AUC y PR-AUC proceden de los puntajes del experimento.
