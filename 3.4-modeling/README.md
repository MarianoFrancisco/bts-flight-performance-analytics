# Modelo dimensional

La constelación contiene dos tablas de hechos, nueve dimensiones y cinco agregados. `dw.fact_vuelos` mantiene una fila por operación reportada y relaciona fecha, aerolínea, origen, destino, ruta y estado.

| Recurso | Contenido |
| --- | --- |
| [Modelo físico](modelo_fisico.md) | Tablas, claves, granularidad, particiones e índices |
| [Diagrama Mermaid](diseno_bi/modelo/modelo_estrella.mmd) | Relaciones del modelo en formato de texto |
| [DDL](sql/ddl/) | Creación de esquemas, tablas, restricciones y vistas |
| [Ejemplo de carga COPY](sql/carga/ejemplo_carga_copy_201101.sql) | Carga transaccional de un periodo mensual |
| [Transformaciones](sql/transformacion/) | Curado, dimensiones, hechos y agregados |
| [Diccionario dimensional](diseno_bi/modelo/diccionario_modelo.csv) | Campos, tipos, claves y significado |
| [Mapeo BTS](diseno_bi/mapeo_bts_dimensional.csv) | Correspondencia entre campos de origen y destino |
| [Catálogos](diseno_bi/catalogos_lookup.csv) | Tablas de referencia BTS utilizadas en las dimensiones |

Las dimensiones de aerolínea y aeropuerto conservan atributos históricos mediante SCD2. La carga resuelve los identificadores de cada vuelo contra la versión correspondiente.
