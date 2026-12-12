"""Genera el DDL de staging a partir del contrato de columnas (esquema.py): una sola fuente de verdad.
`sql/ddl/04_staging.sql` se regenera con `python -I -m bts_etl.cli sql-staging` y una prueba
automática verifica que el archivo versionado coincide con este generador."""
from .esquema import COLUMNAS, nombre_sql, tipo_sql


def semillas_reglas():
    from .calidad import REGLAS
    esc = lambda s: s.replace("'", "''")
    filas = ',\n'.join(f"  ('{k}', '{esc(a)}', '{esc(d)}', '{s}', '{o}', '{u}')" for k, (a, d, s, o, u) in REGLAS.items())
    return ("-- GENERADO por bts_etl.ddl desde calidad.REGLAS (no editar a mano).\n"
            "INSERT INTO calidad.regla (regla, area, descripcion, severidad, origen, unidad) VALUES\n"
            f"{filas}\nON CONFLICT (regla) DO UPDATE SET area = EXCLUDED.area, descripcion = EXCLUDED.descripcion,\n"
            "  severidad = EXCLUDED.severidad, origen = EXCLUDED.origen, unidad = EXCLUDED.unidad;\n")


def ddl_staging():
    cols = ['    periodo              integer  NOT NULL',
            '    registro_ordinal     integer  NOT NULL',
            '    huella_fila          bytea    NOT NULL']
    cols += [f'    {nombre_sql(c):<32} {tipo_sql(c)}' for c in COLUMNAS]
    cols += ['    col_110_sin_nombre   text']
    comentarios = '\n'.join(
        f"COMMENT ON COLUMN staging.vuelos.{nombre_sql(c)} IS 'BTS: {c}';" for c in COLUMNAS)
    return f"""-- GENERADO por bts_etl.ddl (no editar a mano). Staging técnico: 109 columnas BTS tipificadas
-- sin pérdida + columnas técnicas de linaje. NO es el modelo dimensional.
CREATE TABLE IF NOT EXISTS staging.vuelos (
{(','+chr(10)).join(cols)},
    CONSTRAINT pk_staging_vuelos PRIMARY KEY (periodo, registro_ordinal)
) PARTITION BY LIST (periodo);

COMMENT ON TABLE staging.vuelos IS 'Staging técnico BTS On-Time 2011-2021. Una partición por mes (AAAAMM). Referencia de linaje: (periodo, registro_ordinal) = archivo mensual + ordinal CSV tras la cabecera.';
COMMENT ON COLUMN staging.vuelos.huella_fila IS 'SHA-256 del registro original interpretado (misma función canónica que el diagnóstico del Data Administrator).';
COMMENT ON COLUMN staging.vuelos.col_110_sin_nombre IS 'Columna física 110 sin nombre (coma final); se conserva hasta que se apruebe su retirada.';
{comentarios}
"""
