# Predicción de retrasos de llegada

El objetivo es clasificar `ArrDel15` antes de la salida programada del vuelo. Se comparan regresión logística, Random Forest y Gradient Boosting con dos referencias.

| Recurso | Contenido |
| --- | --- |
| [Informe de modelos](resultados/README.md) | Variables, diseño temporal, métricas y resultados |
| [Especificación de datos](docs/especificacion_datos_modelado.md) | Predictores, población y particiones |
| [Campos seleccionados](docs/columnas_seleccionadas.csv) | Origen y uso de cada variable |
| [Scripts](scripts/) | Extracción, variables, entrenamiento y evaluación |
| [Resultados](resultados/) | Métricas, umbrales, segmentos y experimentos en CSV/JSON |
| [Dependencias](requirements.txt) | Entorno Python |

## Ejecución

Definir `PRED_ETL` con la carpeta del dataset predictivo y `PRED_DATOS` con el directorio de trabajo.

```bash
python scripts/03_build_features.py
python scripts/04_train_models.py
python scripts/05_ablation_and_plots.py
python scripts/06_umbral_p14.py
```

El entrenamiento utiliza muestras de 2011–2018; la validación, 2019; la prueba principal, 2021; y la prueba de robustez, 2020. Los modelos serializados y los gráficos se generan durante la ejecución.
