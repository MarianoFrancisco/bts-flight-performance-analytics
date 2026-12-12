"""Control de dependencias entre capas mediante HUELLAS (versión 3.1).

Cada materialización (curado o hechos por periodo, dimensiones, agregados, exportaciones) registra una huella
SHA-256 de todo aquello de lo que depende. Una materialización está VIGENTE solo si su huella registrada coincide
con la huella esperada recalculada hoy. Basta con que cambie cualquier insumo para que la huella cambie, aunque se
conserve la cantidad de filas:

  RAW ──> staging(p)        clave de idempotencia: SHA del CSV + versión de reglas QC + SHA del código + configuración
  staging(p) ┐
  identidad(p) ├─> curado(p)  + reglas RD + versión lógica de 20_curado y de las funciones de 07_curado
  referencias ┘
  curado(p) + dimensiones ──> hechos(p)            + versión lógica de 40_hechos
  hechos(1..n) + dimensiones ──> agregados          + versión lógica de 50_agregados
  curado(p) + definición de la vista ──> Parquet descriptivo / predictivo (p)
  agregados + dimensiones + vistas ──> exportación BI

Las huellas de contenido (referencias, identidad por periodo, dimensiones) se calculan en SQL sobre el contenido
real de las tablas, así que una modificación de valores también las invalida.
"""
from pathlib import Path
import hashlib
import re

from .bd import consultar
from .config import BASE

SQL = BASE / 'sql'
VERSION_ESQUEMA_EXPORT = 'export-1.1'
SIN_DATO = 'ausente'


def h(*partes):
    return hashlib.sha256('|'.join(str(p) for p in partes).encode('utf-8')).hexdigest()


def version_logica(ruta):
    """Lee la línea `-- VERSION_LOGICA: x` de un archivo SQL. Se sube SOLO cuando cambia la semántica del resultado
    (no por comentarios, candados u optimizaciones), y forma parte de la huella."""
    m = re.search(r'^-- VERSION_LOGICA:\s*(\S+)', Path(ruta).read_text(encoding='utf-8'), re.M)
    if not m:
        raise ValueError(f'{ruta}: falta la cabecera VERSION_LOGICA')
    return m.group(1)


def vl(nombre, carpeta='transformacion'):
    return version_logica(SQL / carpeta / nombre)


# ------------------------------------------------------------------ huellas de insumos (consultas reales)
def huella_staging(pg):
    """{periodo: clave_idempotencia de la carga vigente}; la clave cambia si cambia el CSV, las reglas o el código."""
    return {int(r[0]): r[1] for r in consultar(pg, """SELECT periodo, clave_idempotencia FROM control.carga_periodo c
        WHERE id = (SELECT max(id) FROM control.carga_periodo d WHERE d.periodo = c.periodo)""")}


def huella_referencias(pg):
    return consultar(pg, """SELECT md5(concat_ws('|',
        (SELECT string_agg(catalogo || ':' || sha256, ',' ORDER BY catalogo) FROM ref.catalogo_archivo),
        (SELECT md5(string_agg(t::text, '|' ORDER BY fecha)) FROM ref.calendario_dia t),
        (SELECT md5(string_agg(z::text, '|' ORDER BY airport_id)) FROM ref.aeropuerto_zona z),
        (SELECT md5(string_agg(m::text, '|' ORDER BY codigo)) FROM ref.motivo_exclusion m)))""")[0][0]


def huella_identidad(pg):
    """{periodo: md5 de sus filas en curado.identidad_fila}; los periodos sin filas usan una constante."""
    return {int(r[0]): r[1] for r in consultar(pg, """SELECT periodo, md5(string_agg(i::text, '|' ORDER BY registro_ordinal))
        FROM curado.identidad_fila i GROUP BY periodo""")}


def huella_dimensiones(pg):
    return consultar(pg, """SELECT md5(concat_ws('|',
        (SELECT md5(string_agg(t::text, '|' ORDER BY fecha_key)) FROM dw.dim_fecha t),
        (SELECT md5(string_agg(t::text, '|' ORDER BY aerolinea_key)) FROM dw.dim_aerolinea t),
        (SELECT md5(string_agg(t::text, '|' ORDER BY aeropuerto_key)) FROM dw.dim_aeropuerto t),
        (SELECT md5(string_agg(t::text, '|' ORDER BY ruta_key)) FROM dw.dim_ruta t),
        (SELECT md5(string_agg(t::text, '|' ORDER BY bloque_horario_key)) FROM dw.dim_bloque_horario t),
        (SELECT md5(string_agg(t::text, '|' ORDER BY estado_vuelo_key)) FROM dw.dim_estado_vuelo t),
        (SELECT md5(string_agg(t::text, '|' ORDER BY grupo_retraso_key)) FROM dw.dim_grupo_retraso t),
        (SELECT md5(string_agg(t::text, '|' ORDER BY grupo_distancia_key)) FROM dw.dim_grupo_distancia t),
        (SELECT md5(string_agg(t.lote_key || ':' || t.sha256_origen || ':' || t.filas, '|' ORDER BY lote_key)) FROM dw.dim_lote_carga t)))""")[0][0]


def huella_vista(pg, esquema, vista):
    return consultar(pg, f"SELECT md5(pg_get_viewdef('{esquema}.{vista}'::regclass, true))")[0][0]


def registradas(pg, capa):
    """{periodo: huella registrada en la última transformación de la capa}."""
    return {int(r[0]): r[1] for r in consultar(pg, f"""SELECT periodo, coalesce(huella_dependencias, '')
        FROM control.v_transformacion_vigente WHERE capa = '{capa}'""")}


# ------------------------------------------------------------------ huellas esperadas por capa
def esperadas_curado(pg, version_reglas):
    stg, ide, ref = huella_staging(pg), huella_identidad(pg), huella_referencias(pg)
    v20, v07 = vl('20_curado_periodo.sql'), vl('07_curado.sql', 'ddl')
    return {p: h('curado', v20, v07, version_reglas, s, ide.get(p, SIN_DATO), ref) for p, s in stg.items()}


def esperadas_hechos(pg):
    """Solo para periodos cuyo curado está VIGENTE; los demás no tienen insumo válido."""
    from .transformar import VERSION_REGLAS_NEGOCIO
    cur_esp, cur_reg = esperadas_curado(pg, VERSION_REGLAS_NEGOCIO), registradas(pg, 'curado')
    dims, v40 = huella_dimensiones(pg), vl('40_hechos_periodo.sql')
    return {p: h('fact', v40, cur_reg[p], dims) for p, e in cur_esp.items() if cur_reg.get(p) == e}


def esperada_agregados(pg, hechos_reg):
    return h('agregados', vl('50_agregados.sql'), huella_dimensiones(pg),
             ','.join(f'{p}:{hechos_reg[p]}' for p in sorted(hechos_reg)))


def vigentes(esperadas, registradas_):
    return {p for p, e in esperadas.items() if registradas_.get(p) == e}


def estado(pg, version_reglas):
    """Resumen de vigencia por capa (para el comando `estado-capas` y la documentación)."""
    cur_e, cur_r = esperadas_curado(pg, version_reglas), registradas(pg, 'curado')
    fac_e, fac_r = esperadas_hechos(pg), registradas(pg, 'fact')
    agg_r = registradas(pg, 'agregados').get(0)
    agg_e = esperada_agregados(pg, {p: fac_r[p] for p in vigentes(fac_e, fac_r)})
    return {'staging_cargado': len(cur_e),
            'curado': {'vigentes': len(vigentes(cur_e, cur_r)), 'no_vigentes': sorted(set(cur_e) - vigentes(cur_e, cur_r))},
            'hechos': {'vigentes': len(vigentes(fac_e, fac_r)),
                       'no_vigentes': sorted(set(cur_e) - vigentes(fac_e, fac_r))},
            'agregados_vigentes': agg_r == agg_e and len(vigentes(fac_e, fac_r)) == len(cur_e) and len(cur_e) > 0}
