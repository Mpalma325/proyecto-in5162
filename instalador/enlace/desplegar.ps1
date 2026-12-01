# Despliega el enlace de instalación en Google Cloud Run.
#
#   .\instalador\enlace\desplegar.ps1 -Proyecto in5162-coordinacion -ClientId 1234-abc.apps.googleusercontent.com
#
# Antes, a mano y una sola vez (docs/instalador.md, «El enlace de instalación»):
# la pantalla de consentimiento OAuth como «Interna» y el id de cliente de tipo
# «Aplicación web». El id de cliente no es secreto: la página lo muestra.
#
# Se despliega lo que git tiene en -Commit (por defecto HEAD), no la carpeta de
# trabajo: así no viajan el .env, los semestres ni cambios sin guardar.
# Se puede correr las veces que haga falta: cada paso revisa si ya está hecho.
# Necesita gcloud con sesión iniciada (gcloud auth login), git y tar.

param(
    [Parameter(Mandatory = $true)] [string] $Proyecto,
    [Parameter(Mandatory = $true)] [string] $ClientId,
    [string] $Region = "us-central1",
    [string] $Servicio = "enlace-instalacion",
    # Las cuentas que admite el servicio, además de lo que ya filtra la app
    # OAuth interna. Vacío: todas.
    [string] $Dominios = "uchile.cl",
    [string] $Commit = "HEAD"
)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if ($ClientId -notmatch '^[0-9]+-[a-z0-9]+\.apps\.googleusercontent\.com$') {
    throw "-ClientId: se espera algo como 1234-abc.apps.googleusercontent.com (Google Auth Platform › Clientes)."
}
if ($Servicio -notmatch '^[a-z][a-z0-9-]{0,48}[a-z0-9]$') { throw "-Servicio: minúsculas, números y guiones." }
if ($Dominios -and $Dominios -notmatch '^[a-z0-9.-]+(,[a-z0-9.-]+)*$') { throw "-Dominios: como uchile.cl o uchile.cl,otra.cl" }

function Paso($texto) { Write-Host "`n=== $texto" -ForegroundColor Cyan }

# Igual que en motor/desplegar.ps1: gcloud escribe avisos en stderr, y con
# "Stop" PowerShell 5.1 los toma como error. Se juzga por el código de salida.
function G {
    $antes = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { $salida = & gcloud @args 2>&1 } finally { $ErrorActionPreference = $antes }
    $avisos = @($salida | Where-Object { $_ -is [System.Management.Automation.ErrorRecord] })
    $avisos | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }
    if ($LASTEXITCODE -ne 0) { throw "Falló: gcloud $($args -join ' ')" }
    return @($salida | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] })
}

function Existe {
    $antes = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { & gcloud @args 2>&1 | Out-Null } finally { $ErrorActionPreference = $antes }
    return $LASTEXITCODE -eq 0
}

Paso "Proyecto $Proyecto"
$numero = (G projects describe $Proyecto --format "value(projectNumber)" | Select-Object -First 1).Trim()
$padre = (G projects describe $Proyecto --format "value(parent.type,parent.id)" | Select-Object -First 1)
Write-Host "  número $numero; dentro de: $padre"
Write-Host "  (la app OAuth «Interna» exige que el proyecto esté en la organización de las cuentas)"

Paso "APIs"
G services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com `
    iam.googleapis.com --project $Proyecto | Out-Null
Write-Host "  ✓ Cloud Run, Cloud Build, Artifact Registry e IAM"

Paso "Cuenta de servicio, sin permisos"
# El servicio no toca el proyecto donde corre: crea todo en los proyectos de
# los profesores con el permiso que cada uno da al entrar con Google.
$cuenta = "$Servicio@$Proyecto.iam.gserviceaccount.com"
if (Existe iam service-accounts describe $cuenta --project $Proyecto) {
    Write-Host "  ✓ $cuenta"
} else {
    G iam service-accounts create $Servicio --project $Proyecto `
        --display-name "Enlace de instalación (sin permisos)" | Out-Null
    Write-Host "  + $cuenta"
    Start-Sleep -Seconds 15  # IAM tarda en ver una cuenta recién creada
}

Paso "Lo que se sube, desde git ($Commit)"
$armado = Join-Path ([System.IO.Path]::GetTempPath()) ("enlace-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
$app = Join-Path $armado "app"
New-Item -ItemType Directory -Force $app | Out-Null
try {
    # Lista de lo que entra, no de lo que sale: un archivo nuevo con datos no
    # viaja por accidente. Dockerfile, .gcloudignore y .dockerignore son los
    # del motor, que el instalador sube a cada proyecto con gcloud run deploy.
    $rutas = @("instalador", "modulos", "motor", "web", "semestres/_template", "docs/guia_instalacion",
               "Dockerfile", ".gcloudignore", ".dockerignore")
    # En zip y no en tar: según el PATH, «tar» puede ser el de Git Bash, que
    # lee «C:» como un servidor remoto y falla. Expand-Archive es de PowerShell.
    $zip = Join-Path $armado "app.zip"
    & git -C $raiz archive --format=zip -o $zip $Commit @rutas
    if ($LASTEXITCODE -ne 0) { throw "Falló: git archive $Commit" }
    Expand-Archive -Path $zip -DestinationPath $app -Force
    Remove-Item $zip
    Copy-Item (Join-Path $PSScriptRoot "Dockerfile") (Join-Path $armado "Dockerfile")
    # Sin .gcloudignore propio, gcloud arma uno; con este, sube la carpeta tal cual.
    Set-Content -Path (Join-Path $armado ".gcloudignore") -Value "# Todo: la carpeta ya trae solo lo necesario." -Encoding ascii
    $version = (& git -C $raiz rev-parse --short $Commit).Trim()
    Write-Host "  ✓ $version, en $armado"

    $urlFija = "https://$Servicio-$numero.$Region.run.app"
    Paso "Construyendo y desplegando (unos minutos)"
    $vars = "^;^ENLACE_CLIENT_ID=$ClientId;ENLACE_DOMINIOS=$Dominios;ENLACE_VERSION=$version"
    # Una sola instancia: las instalaciones viven en su memoria. CPU siempre
    # asignada: el hilo de cada instalación trabaja entre los pedidos de la página.
    G run deploy $Servicio --source $armado --project $Proyecto --region $Region `
        --service-account $cuenta --allow-unauthenticated `
        --min-instances 0 --max-instances 1 --concurrency 80 --session-affinity `
        --cpu 2 --memory 2Gi --no-cpu-throttling --timeout 300 `
        --set-env-vars $vars --quiet | Out-Null
} finally {
    Remove-Item -Recurse -Force $armado -ErrorAction SilentlyContinue
}

$url = (G run services describe $Servicio --project $Proyecto --region $Region --format "value(status.url)" | Select-Object -First 1).Trim()
Paso "Comprobando"
try {
    $r = Invoke-WebRequest -UseBasicParsing -Uri "$urlFija/salud" -TimeoutSec 30
    Write-Host "  ✓ $urlFija/salud responde $($r.StatusCode)"
} catch {
    Write-Host "  ✗ $urlFija/salud no responde: $($_.Exception.Message)" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Enlace: $urlFija" -ForegroundColor Green
if ($url -and $url -ne $urlFija) { Write-Host "  (también responde en $url)" }
Write-Host "En Google Auth Platform › Clientes, el cliente $ClientId tiene que tener"
Write-Host "$urlFija entre los «Orígenes autorizados de JavaScript». Sin eso, Google"
Write-Host "rechaza el inicio de sesión con origin_mismatch."
