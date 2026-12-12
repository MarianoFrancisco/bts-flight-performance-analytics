#!/usr/bin/env bash
# Prueba integral del ETL contra PostgreSQL en Docker: CSV de enero de 2011 -> staging -> COPY -> curado -> dimensiones
# -> hechos -> agregados -> controles globales -> exportaciones, y después idempotencia (repetición sin cambios).
# AISLADA: base `bts_poc_docker` en el contenedor y carpetas en $BTS_POC_RAIZ (por defecto ../_bts_poc_docker, fuera
# del componente); no toca bts_vuelos ni las salidas.
# Uso: bash herramientas/prueba_integral_docker.sh [puerto]        (5433 por defecto)
# Código de salida: 0 solo si todos los pasos y todas las verificaciones finales se cumplen; 1 en cualquier otro caso.
set -euo pipefail
cd "$(dirname "$0")/.."
PUERTO=${1:-5433}
RAIZ=${BTS_POC_RAIZ:-$(cd .. && pwd)/_bts_poc_docker}
export BTS_PG_BASE=bts_poc_docker BTS_PG_PUERTO=$PUERTO
export BTS_SALIDAS="$(cygpath -m "$RAIZ")/resultados" BTS_SALIDAS_EXPORT="$(cygpath -m "$RAIZ")/salidas"
LOG="resultados/logs/prueba_integral_docker_$(date -u +%Y%m%dT%H%M%SZ)"; mkdir -p "$LOG" "$RAIZ"
PY=python; PYV=./.venv/Scripts/python.exe
paso() {
  local n=$1; shift; local t0=$(date +%s)
  if "$@" > "$LOG/$n.log" 2>&1; then echo "OK    $n $(( $(date +%s)-t0 )) s" | tee -a "$LOG/resumen.txt"
  else echo "FALLO $n $(( $(date +%s)-t0 )) s" | tee -a "$LOG/resumen.txt"; return 1; fi
}
echo "Prueba integral en Docker, puerto $PUERTO, base $BTS_PG_BASE ($(date -u +%FT%TZ))" | tee "$LOG/resumen.txt"
# Base aislada nueva (se recrea en cada corrida; solo esta base de pruebas)
docker exec bts_postgres psql -U bts_etl -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS bts_poc_docker" -c "CREATE DATABASE bts_poc_docker" > "$LOG/00_base.log" 2>&1 || exit 1
rm -rf "$RAIZ/resultados" "$RAIZ/salidas"
paso 01_staging_desde_csv   $PY -I -B ejecutar.py staging --periodos 201101
paso 02_bd_inicializar      $PY -I -B ejecutar.py bd-inicializar --marcar-instancia-docker
paso 03_referencias         $PY -I -B ejecutar.py referencias
paso 04_cargar_copy         $PY -I -B ejecutar.py cargar-todo --periodos 201101 --procesos 1
paso 05_zonas               $PY -I -B ejecutar.py zonas
paso 06_identidad           $PY -I -B ejecutar.py identidad
paso 07_curar               $PY -I -B ejecutar.py curar --periodos 201101 --procesos 1
paso 08_dimensiones         $PY -I -B ejecutar.py dimensiones
paso 09_hechos              $PY -I -B ejecutar.py hechos --periodos 201101 --procesos 1
paso 10_agregados           $PY -I -B ejecutar.py agregados
paso 11_calidad_global      $PY -I -B ejecutar.py calidad-global
paso 12_export_descriptivo  $PYV -I -B ejecutar_exportar.py descriptivo --periodos 201101
paso 13_export_predictivo   $PYV -I -B ejecutar_exportar.py predictivo --periodos 201101
paso 14_export_bi           $PYV -I -B ejecutar_exportar.py bi
# Idempotencia: repetir todo sin cambios no reprocesa ni agrega filas
paso 21_staging_repetido    $PY -I -B ejecutar.py staging --periodos 201101
paso 22_cargar_repetido     $PY -I -B ejecutar.py cargar-todo --periodos 201101 --procesos 1
paso 23_curar_repetido      $PY -I -B ejecutar.py curar --periodos 201101
paso 24_hechos_repetido     $PY -I -B ejecutar.py hechos --periodos 201101
paso 25_agregados_repetido  $PY -I -B ejecutar.py agregados
paso 26_export_repetido     $PYV -I -B ejecutar_exportar.py predictivo --periodos 201101
paso 27_estado_capas        $PY -I -B ejecutar.py estado-capas
# ---------------------------------------------------------------- verificaciones finales (con código de salida)
FALLOS=0
exigir() {                       # exigir <nombre> <comando...>: el comando debe terminar con 0
  local n=$1; shift
  if "$@" > /dev/null 2>&1; then echo "OK    verificación $n" | tee -a "$LOG/resumen.txt"
  else echo "FALLO verificación $n" | tee -a "$LOG/resumen.txt"; FALLOS=$((FALLOS + 1)); fi
}
sql_si() {                       # sql_si "<condición SQL>": la consulta debe devolver exactamente 'si'
  [ "$($PY -I -B herramientas/consulta.py "SELECT CASE WHEN $1 THEN 'si' ELSE 'no' END" | tr -d '\r' | tail -1)" = "si" ]
}
FILAS=494400                     # registros del CSV de enero de 2011 (manifiesto RAW)
exigir conteos_staging_curado_hechos sql_si "(SELECT count(*) FROM staging.vuelos) = $FILAS AND (SELECT count(*) FROM curado.vuelo) = $FILAS AND (SELECT count(*) FROM dw.fact_vuelos) = $FILAS"
exigir conteos_poblaciones sql_si "(SELECT count(*) FILTER (WHERE elegible_b) FROM curado.vuelo) > 0 AND (SELECT count(*) FILTER (WHERE elegible_r AND NOT elegible_b) FROM curado.vuelo) = 0"
exigir calidad_controles_globales bash -c "grep -aqE 'CG[0-9]+ (ok|informativo)' '$LOG/11_calidad_global.log' && ! grep -aq 'INCUMPLE' '$LOG/11_calidad_global.log'"
exigir idempotencia_staging   grep -aq '"estado": "omitido_idempotente"' "$LOG/21_staging_repetido.log"
exigir idempotencia_carga     grep -aq '"pendientes": 0' "$LOG/22_cargar_repetido.log"
exigir idempotencia_curado    grep -aq '"omitidos_vigentes": 1' "$LOG/23_curar_repetido.log"
exigir idempotencia_hechos    grep -aq '"omitidos_vigentes": 1' "$LOG/24_hechos_repetido.log"
exigir idempotencia_agregados grep -aq '"estado": "omitido_vigente"' "$LOG/25_agregados_repetido.log"
exigir idempotencia_export    grep -aq '"vigentes": 1' "$LOG/26_export_repetido.log"
exigir vigencia_capas $PY -I -c "import json,sys; t=open(sys.argv[1],encoding='utf-8').read(); r=json.JSONDecoder().raw_decode(t[t.index('{'):])[0]['resultado']; sys.exit(0 if r['curado']['vigentes'] == 1 and not r['curado']['no_vigentes'] and r['hechos']['vigentes'] == 1 and not r['hechos']['no_vigentes'] and r['agregados_vigentes'] else 1)" "$LOG/27_estado_capas.log"
exigir exportaciones_descriptivo $PYV -I -B ejecutar_exportar.py descriptivo --verificar
exigir exportaciones_predictivo  $PYV -I -B ejecutar_exportar.py predictivo --verificar
exigir exportaciones_bi          $PYV -I -B ejecutar_exportar.py bi --verificar
$PY -I -B herramientas/consulta.py "SELECT 'instancia=' || string_agg(id, ','), (SELECT 'k03=' || round(k03_puntualidad_llegada_pct, 4) FROM publica.v_kpi_global), (SELECT 'servidor=' || split_part(version(), ' on ', 2)) FROM control.instancia" | tee -a "$LOG/resumen.txt" || true
echo "Evidencia: $LOG"
if [ "$FALLOS" -ne 0 ]; then echo "PRUEBA INTEGRAL FALLIDA: $FALLOS verificaciones no se cumplen" | tee -a "$LOG/resumen.txt"; exit 1; fi
echo "PRUEBA INTEGRAL APROBADA" | tee -a "$LOG/resumen.txt"
