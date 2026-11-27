# Start exactly one database service and wait until it is healthy.
# Usage (from the repository root):  .\docker\switch.ps1 pg-default
param(
    [Parameter(Mandatory)]
    [ValidateSet("pg-default", "pg-tuned", "mongo", "mongo-rs", "mongo-auth")]
    [string]$Target
)
$compose = @("compose", "-f", "docker/compose.yaml", "--env-file", "docker/.env")
$all = "pg-default", "pg-tuned", "mongo", "mongo-rs", "mongo-auth"
foreach ($p in $all) {
    if ($p -ne $Target) { docker @compose --profile $p stop 2>$null | Out-Null }
}
docker @compose --profile $Target up -d
do {
    Start-Sleep -Seconds 2
    $state = docker inspect -f "{{.State.Health.Status}}" $Target
} until ($state -eq "healthy")
Write-Host "$Target is healthy"
docker ps --format "table {{.Names}}\t{{.Status}}"
