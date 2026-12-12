<#
Pruebas de persistencia del PostgreSQL del proyecto en Docker (sin borrar el volumen):
  1) stop + start   2) restart   3) down (SIN -v) + up -d
Tras cada operación verifica: salud del contenedor, marcador de instancia, conteos exactos de las tres capas,
huella de control, configuración efectiva y acceso desde el ETL (estado-capas). Registro en resultados\logs\.
#>
$ErrorActionPreference = 'Stop'
$raiz = Resolve-Path (Join-Path $PSScriptRoot '..')
$compose = Join-Path $PSScriptRoot 'compose.ps1'
$log = Join-Path $raiz ("resultados\logs\persistencia_docker_{0:yyyyMMdd_HHmmss}.log" -f (Get-Date))
Start-Transcript -Path $log | Out-Null
# Archivo de contraseñas: variable PGPASSFILE o clave pgpassfile de config/local.toml (fuera del repositorio)
if (-not $env:PGPASSFILE) {
  $m = Select-String -Path (Join-Path $raiz 'config\local.toml') -Pattern '^\s*pgpassfile\s*=\s*"([^"]+)"' | Select-Object -First 1
  if ($m) { $env:PGPASSFILE = $m.Matches[0].Groups[1].Value } else { throw 'Definir PGPASSFILE o pgpassfile en config/local.toml' }
}
$env:PGPORT = $null; $env:PGHOST = $null
# Cliente psql: variable BTS_PSQL, clave psql de config/local.toml o el que esté en el PATH
$psqlExe = $env:BTS_PSQL
if (-not $psqlExe) {
  $m = Select-String -Path (Join-Path $raiz 'config\local.toml') -Pattern '^\s*psql\s*=\s*"([^"]+)"' -ErrorAction SilentlyContinue | Select-Object -First 1
  $psqlExe = if ($m) { $m.Matches[0].Groups[1].Value } else { 'psql' }
}
function Psql($sql) { & $psqlExe -X -w -h 127.0.0.1 -p 5433 -U bts_etl -d bts_vuelos -At -v ON_ERROR_STOP=1 -c $sql }
function Esperar { for ($i = 0; $i -lt 60; $i++) { if ((docker inspect -f '{{.State.Health.Status}}' bts_postgres 2>$null) -eq 'healthy') { return }; Start-Sleep 5 }; throw 'contenedor no saludable' }
function Verificar($etapa) {
  Esperar
  $r = [ordered]@{
    etapa = $etapa
    contenedor = (docker inspect -f '{{.Id}}' bts_postgres).Substring(0, 12)
    inicio_contenedor = docker inspect -f '{{.State.StartedAt}}' bts_postgres
    volumen = ((docker inspect -f '{{json .Mounts}}' bts_postgres | ConvertFrom-Json) | Where-Object { $_.Destination -eq '/var/lib/postgresql/data' }).Name
    marcador = Psql 'SELECT string_agg(id, '','') FROM control.instancia'
    filas = Psql 'SELECT (SELECT count(*) FROM staging.vuelos) || ''/'' || (SELECT count(*) FROM curado.vuelo) || ''/'' || (SELECT count(*) FROM dw.fact_vuelos)'
    huella_control = Psql "SELECT md5(string_agg(capa || periodo || coalesce(huella_dependencias,''), ',' ORDER BY capa, periodo)) FROM control.v_transformacion_vigente"
    config = Psql "SELECT string_agg(name || '=' || setting, ' ' ORDER BY name) FROM pg_settings WHERE name IN ('shared_buffers','wal_level','max_wal_size','data_checksums')"
  }
  Push-Location $raiz
  $etl = (python -I -B ejecutar.py estado-capas 2>&1 | Select-String '"vigentes"|agregados_vigentes' | ForEach-Object { $_.Line.Trim() }) -join ' '
  Pop-Location
  $r['etl_estado_capas'] = $etl
  [pscustomobject]$r | Format-List | Out-Host
  foreach ($k in 'volumen', 'marcador', 'filas', 'huella_control', 'config', 'etl_estado_capas') {
    if ([string]::IsNullOrWhiteSpace([string]$r[$k])) { throw "Verificación vacía en '$etapa': $k" }   # evita comparaciones nulas
  }
  return $r
}
$base = Verificar 'inicial'
& powershell -NoProfile -File $compose stop; & powershell -NoProfile -File $compose start; $a = Verificar 'stop + start'
& powershell -NoProfile -File $compose restart; $b = Verificar 'restart'
& powershell -NoProfile -File $compose down; & powershell -NoProfile -File $compose up -d; $c = Verificar 'down (sin -v) + up -d'
$ok = $true
foreach ($x in $a, $b, $c) { foreach ($k in 'volumen', 'marcador', 'filas', 'huella_control', 'config', 'etl_estado_capas') { if ($x[$k] -ne $base[$k]) { $ok = $false; "DIFERENCIA en $($x.etapa): $k" } } }
"Contenedor recreado en down/up: $($c.contenedor -ne $base.contenedor)"
if ($ok) { 'PERSISTENCIA: datos, marcador, huellas, configuración y acceso del ETL iguales tras stop/start, restart y down/up' } else { throw 'PERSISTENCIA: diferencias encontradas' }
Stop-Transcript | Out-Null
