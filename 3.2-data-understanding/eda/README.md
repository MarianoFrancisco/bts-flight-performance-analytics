# Análisis exploratorio

El análisis estudia puntualidad, distribución de retrasos, estacionalidad, aerolíneas, aeropuertos y causas reportadas entre 2011 y 2021.

| Recurso | Contenido |
| --- | --- |
| [Análisis descriptivo](docs/seccion_2.3_exploracion_datos.md) | Métodos, tablas, interpretación y conclusiones |
| [Notebook](notebooks/EDA_descriptivo_Grupo3.ipynb) | Código del análisis con sus resultados y gráficos |
| [Gráficas](graficas/) | Las 14 visualizaciones del análisis en PNG |
| [Reporte HTML](reportes/EDA_descriptivo_Grupo3_reporte.html) | Notebook exportado sin código; [versión con código](reportes/EDA_descriptivo_Grupo3_con_codigo.html) |
| [Scripts](scripts/) | Preparación de datos y construcción del notebook |
| [Indicadores](resultados/indicadores_contrato_K.csv) | KPIs descriptivos |
| [Conciliación BTS](resultados/validacion_vs_resumen_oficial.csv) | Contraste anual con el resumen de BTS |
| [Requisitos](requirements.txt) | Dependencias de Python |

El notebook utiliza DuckDB para consultar los archivos de vuelos sin cargar el histórico completo en memoria. Las figuras quedan guardadas en `graficas/` y se regeneran al ejecutarlo con la ruta de datos configurada.
