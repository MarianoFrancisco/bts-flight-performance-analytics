#!/usr/bin/env bash
# Cadena en PostgreSQL con medición de tiempos (se detiene ante el primer fallo).
# El alcance es OBLIGATORIO, para que una prueba de un mes nunca dispare el histórico completo:
#   bash herramientas/ejecutar_cadena.sh --periodos 201101            (prueba de concepto de un mes)
#   bash herramientas/ejecutar_cadena.sh --todos                      (histórico completo, 132 meses)
#   bash herramientas/ejecutar_cadena.sh --todos --desde dimensiones  (reanuda desde ese paso)
# Requisitos previos: staging en archivos de los periodos (ejecutar.py staging) y base inicializada (bd-inicializar).
set -euo pipefail
ALCANCE=(); DESDE=referencias
while [ $# -gt 0 ]; do
  case "$1" in
    --todos) ALCANCE=(--todos); shift ;;
    --periodos) shift; ALCANCE=(--periodos); while [ $# -gt 0 ] && [[ "$1" =~ ^[0-9]{6}$ ]]; do ALCANCE+=("$1"); shift; done ;;
    --desde) DESDE=$2; shift 2 ;;
    *) echo "Argumento no reconocido: $1" >&2; exit 2 ;;
  esac
done
if [ ${#ALCANCE[@]} -eq 0 ] || [ "${ALCANCE[*]}" = "--periodos" ]; then
  echo "Indicar --periodos AAAAMM [...] o --todos" >&2; exit 2
fi
ACTIVO=0
cd "$(dirname "$0")/.."
LOG=resultados/logs/cadena_$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$LOG"
echo "Alcance: ${ALCANCE[*]}" | tee "$LOG/tiempos.txt"
paso() {
  local nombre=$1; shift
  [ "$nombre" = "$DESDE" ] && ACTIVO=1
  [ $ACTIVO -eq 1 ] || { echo "omitido $nombre (reanudación desde $DESDE)" >> "$LOG/tiempos.txt"; return 0; }
  local t0=$(date +%s)
  echo "$(date -u +%FT%TZ) INICIO $nombre" | tee -a "$LOG/tiempos.txt"
  if python -I -B ejecutar.py "$@" > "$LOG/$nombre.log" 2>&1; then
    echo "$(date -u +%FT%TZ) FIN $nombre $(( $(date +%s) - t0 )) s" | tee -a "$LOG/tiempos.txt"
  else
    echo "$(date -u +%FT%TZ) FALLO $nombre $(( $(date +%s) - t0 )) s" | tee -a "$LOG/tiempos.txt"; exit 1
  fi
}
paso referencias referencias
paso cargar cargar-todo "${ALCANCE[@]}" --procesos 3
paso zonas zonas
paso identidad identidad
paso curar curar "${ALCANCE[@]}" --procesos 5
paso dimensiones dimensiones
paso hechos hechos "${ALCANCE[@]}" --procesos 4
paso agregados agregados
paso calidad_global calidad-global
echo "CADENA_COMPLETA $LOG"
