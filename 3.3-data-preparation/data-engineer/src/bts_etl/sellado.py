"""Sellado de materializaciones anteriores al control de dependencias (que no registraban huella).

Evita reprocesar 30 min de curado cuando puede DEMOSTRARSE que la materialización existente corresponde a los
insumos vigentes. Para cada periodo exige:
  1. la transformación de curado es posterior a la carga vigente de staging de ese periodo;
  2. es posterior a la última identidad global, referencias y zonas registradas (insumos sin cambios desde entonces);
  3. las versiones lógicas vigentes son las mismas con las que se construyó (los cambios posteriores en las
     plantillas fueron de concurrencia: candado consultivo y tabla plantilla, sin efecto en los valores);
  4. el contenido real de la partición coincide con lo registrado (filas, B, R, S, causas evaluables).
Si alguna condición falla, el periodo NO se sella y queda no vigente (se reprocesa normalmente).
El sello es un registro NUEVO en control.transformacion_periodo (detalle.sellado = true); el original no se modifica.
"""
import json

from .bd import consultar, psql
from . import dependencias as D

VERSIONES_COMPATIBLES = {'20_curado_periodo.sql': 'curado-1.1.0', '07_curado.sql': 'curado-funciones-1.0.0'}


def sellar(pg, capa, id_ej):
    from .transformar import VERSION_REGLAS_NEGOCIO
    if capa != 'curado':
        raise ValueError('solo se admite sellar la capa curado')
    actuales = {'20_curado_periodo.sql': D.vl('20_curado_periodo.sql'), '07_curado.sql': D.vl('07_curado.sql', 'ddl')}
    if actuales != VERSIONES_COMPATIBLES:
        raise RuntimeError(f'versiones lógicas distintas de las selladas: {actuales}')
    esperadas = D.esperadas_curado(pg, VERSION_REGLAS_NEGOCIO)
    filas = consultar(pg, """
        WITH t AS (SELECT * FROM control.v_transformacion_vigente WHERE capa = 'curado'),
             c AS (SELECT DISTINCT ON (periodo) periodo, cargado_utc FROM control.carga_periodo ORDER BY periodo, id DESC),
             g AS (SELECT max(registrado_utc) FILTER (WHERE capa = 'identidad') AS ide,
                          max(registrado_utc) FILTER (WHERE capa = 'referencias') AS ref,
                          max(registrado_utc) FILTER (WHERE capa = 'zonas') AS zon FROM control.transformacion_periodo),
             v AS (SELECT periodo, count(*) n, count(*) FILTER (WHERE elegible_b) b, count(*) FILTER (WHERE elegible_r) r,
                          count(*) FILTER (WHERE elegible_s) s, count(*) FILTER (WHERE causas_evaluables) ce
                   FROM curado.vuelo GROUP BY periodo)
        SELECT t.periodo, t.id, coalesce(t.huella_dependencias, ''),
               (t.registrado_utc > c.cargado_utc AND t.registrado_utc > g.ide AND t.registrado_utc > g.ref
                AND t.registrado_utc > g.zon)::text,
               (v.n = t.filas_salida AND v.b = (t.detalle->>'elegible_b')::bigint AND v.r = (t.detalle->>'elegible_r')::bigint
                AND v.s = (t.detalle->>'elegible_s')::bigint AND v.ce = (t.detalle->>'causas_evaluables')::bigint)::text,
               t.filas_entrada, t.filas_salida, t.detalle::text
        FROM t JOIN c USING (periodo) CROSS JOIN g LEFT JOIN v USING (periodo)""")
    sellados, rechazados, ya = [], {}, []
    valores = []
    for p, id_orig, huella, orden_ok, contenido_ok, fe, fs, det in filas:
        p = int(p)
        if huella and huella == esperadas.get(p):
            ya.append(p); continue
        if orden_ok != 'true' or contenido_ok != 'true' or p not in esperadas:
            rechazados[p] = {'orden_temporal': orden_ok, 'contenido': contenido_ok}; continue
        d = json.loads(det); d.update({'sellado': True, 'id_transformacion_original': int(id_orig),
                                       'justificacion': 'insumos sin cambios desde la construcción y contenido verificado'})
        valores.append(f"('curado', {p}, '{id_ej}', 'sellado-3.1.0', '{VERSION_REGLAS_NEGOCIO}', {fe}, {fs}, "
                       f"$j${json.dumps(d, ensure_ascii=False)}$j$::jsonb, '{esperadas[p]}')")
        sellados.append(p)
    if valores:
        psql(pg, 'INSERT INTO control.transformacion_periodo (capa, periodo, id_ejecucion, version_codigo, version_reglas, '
                 'filas_entrada, filas_salida, detalle, huella_dependencias) VALUES ' + ',\n'.join(valores) + ';')
    return {'sellados': len(sellados), 'ya_vigentes': len(ya), 'rechazados': rechazados}
