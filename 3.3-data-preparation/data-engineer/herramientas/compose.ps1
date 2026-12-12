<#
Envoltorio de `docker compose` del proyecto. El archivo de variables (con la contraseña) queda FUERA del repositorio.
Orden de búsqueda: variable BTS_DOCKER_ENV > clave docker_env de config/local.toml > docker/.env (ignorado por Git).
Ejemplos:  powershell -File herramientas\compose.ps1 up -d
           powershell -File herramientas\compose.ps1 ps
           powershell -File herramientas\compose.ps1 stop | start | restart | logs --tail 50
Se rechaza `down -v` / `--volumes` (borraría el volumen con los datos del proyecto).
#>
$raiz = Resolve-Path (Join-Path $PSScriptRoot '..')
$envFile = $env:BTS_DOCKER_ENV
if (-not $envFile) {
  $local = Join-Path $raiz 'config\local.toml'
  if (Test-Path $local) {
    $m = Select-String -Path $local -Pattern '^\s*docker_env\s*=\s*"([^"]+)"' | Select-Object -First 1
    if ($m) { $envFile = $m.Matches[0].Groups[1].Value }
  }
}
if (-not $envFile) { $envFile = Join-Path $raiz 'docker\.env' }
if (-not (Test-Path $envFile)) { throw "No existe el archivo de variables $envFile (copiar docker/.env.example y completar la contraseña)" }
if ($args -contains '-v' -or $args -contains '--volumes') { throw 'Prohibido: down -v borraría el volumen bts_pgdata con los datos del proyecto.' }
$compose = Join-Path $raiz 'docker\docker-compose.yml'
docker compose --env-file $envFile -f $compose @args
exit $LASTEXITCODE
