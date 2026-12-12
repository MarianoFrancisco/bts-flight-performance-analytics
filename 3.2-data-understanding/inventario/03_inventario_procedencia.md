# Inventario de fuentes y procedencia

La fuente principal es BTS Reporting Carrier On-Time Performance. El histórico contiene 132 archivos mensuales de enero de 2011 a diciembre de 2021, con 66.794.677 registros y 30.096.328.380 bytes de CSV.

## Archivos y estructura

| Elemento | Descripción |
| --- | --- |
| Periodicidad | Mensual |
| Granularidad | Una operación reportada por fila |
| Esquema | 109 campos con nombre y una columna física final vacía |
| Lectura | CSV delimitado por comas, comillas dobles y UTF-8-sig |
| Fecha de vuelo | Formato AAAA-MM-DD |
| Identificación | Periodo, archivo, SHA-256 y ordinal de fila |
| Unidades | Minutos, millas y horarios HHMM locales |

El [manifiesto RAW](manifiesto_raw_132.csv) registra tamaño, hash y cobertura de cada CSV. El [manifiesto de ZIP](manifiesto_zip_bts_132.csv) permite identificar los archivos mensuales distribuidos por BTS. El [inventario del diagnóstico](../calidad/diagnostico_132_meses/inventario_archivos.csv) contiene los conteos y el esquema observado.

## Referencias complementarias

Los catálogos BTS describen aerolíneas, aeropuertos y códigos de operación. Master Coordinate proporciona coordenadas y atributos temporales de aeropuerto. El calendario federal incorpora fechas nominales y observadas; la normalización temporal utiliza zonas IANA.

La integración meteorológica utiliza NOAA Global Hourly y una correspondencia entre aeropuerto y estación. Su ejecución piloto analiza los diez aeropuertos con más salidas en enero de 2011.

## Acceso y reproducción

Los originales y recursos de ejecución se distribuyen en la [carpeta de Google Drive](https://drive.google.com/drive/folders/11X_0v0IjVWeWo6i2hQKC1ia2d-yoTbxz?usp=sharing). La [guía de regeneración](../../3.3-data-preparation/REGENERAR_DATOS.md) describe la verificación de los originales, carga y exportación.
