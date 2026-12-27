# Record machine details. Run from the repository root in PowerShell:
#   .\scripts\machine_info.ps1
# Writes docs\machine_and_config.md (read-only commands, changes nothing else). Stops if that file
# exists, because it records the base-reproduction machine; -Force overwrites it.
param([switch]$Force)
$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force docs | Out-Null
$out = "docs\machine_and_config.md"
if ((Test-Path $out) -and -not $Force) { Write-Host "$out already exists; use -Force to overwrite it."; exit 1 }

$cpu  = Get-CimInstance Win32_Processor | Select-Object -First 1
$ram  = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
$os   = Get-CimInstance Win32_OperatingSystem
$disk = Get-PhysicalDisk | ForEach-Object { "$($_.FriendlyName), $($_.MediaType), $([math]::Round($_.Size/1GB)) GB" }
$free = [math]::Round((Get-PSDrive C).Free / 1GB)
$power = (powercfg /getactivescheme) -join " "
$wslcfg = if (Test-Path "$env:UserProfile\.wslconfig") { (Get-Content "$env:UserProfile\.wslconfig") -join "; " } else { "(no .wslconfig)" }
$wslver = ((wsl --version 2>&1) -join "; ") -replace "`0", ""
$dockerv = (docker --version 2>&1) -join " "
$dockerinfo = (docker info --format "{{.ServerVersion}} | {{.NCPU}} CPUs | {{.MemTotal}} bytes" 2>&1) -join " "
$limits = (Select-String -Path docker\compose.yaml -Pattern "cpus|mem_limit|memory" | ForEach-Object { $_.Line.Trim() }) -join "; "
$images = (docker image ls --format "{{.Repository}}:{{.Tag}} ({{.ID}})" 2>&1 | Where-Object { $_ -match "postgres|mongo" }) -join "; "
$py = (python --version 2>&1) -join " "
$pkgs = (python -c "import psycopg2,pymongo,faker;print('psycopg2', psycopg2.__version__.split()[0], '| pymongo', pymongo.version, '| faker', faker.VERSION)" 2>&1) -join " "

$lines = @(
  "# Machine and software",
  "",
  "Generated $(Get-Date -Format 'yyyy-MM-dd HH:mm') by machine_info.ps1. Prepared with an AI assistant (Claude); include in the group's AI assistance disclosure.",
  "",
  "## This machine",
  "",
  "| Item | Value |",
  "|---|---|",
  "| CPU | $($cpu.Name.Trim()) ($($cpu.NumberOfCores) cores, $($cpu.NumberOfLogicalProcessors) threads) |",
  "| RAM | $ram GB |",
  "| Storage | $($disk -join ' ; ') ; C: free $free GB |",
  "| Operating system | $($os.Caption) $($os.Version) |",
  "| Power plan | $power |",
  "| WSL2 limits (.wslconfig) | $wslcfg |",
  "| WSL version | $wslver |",
  "| Docker | $dockerv ; engine: $dockerinfo |",
  "| Container limits (compose) | $limits |",
  "| Images | $images |",
  "| Python | $py |",
  "| Packages | $pkgs |",
  "",
  "## Differences from the article's machine",
  "",
  "| Item | Article (Section 5.1) | This reproduction |",
  "|---|---|---|",
  "| CPU | AMD Ryzen 5 2500U, 4 cores, 8 threads, 2.0 GHz base | $($cpu.Name.Trim()) |",
  "| RAM | 8 GB DDR4 | $ram GB (WSL2 limited, see above) |",
  "| Storage | SSD, SATA III | see Storage above |",
  "| Operating system | Windows 10 Home 64-bit, databases installed natively | $($os.Caption), databases in Linux containers in Docker |",
  "| PostgreSQL | 17.5, default configuration | 17.5 in the pg-default container (settings in each .meta.json) |",
  "| MongoDB | 7.0.14, WiredTiger, default cache | 7.0.14 in the mongo container |",
  "| Python | 3.12.3 | $py |",
  "",
  "Effect on results: absolute times are not comparable with the article's; the comparison is of trends and ratios."
)
$lines | Out-File $out -Encoding utf8
"Wrote $out"
Get-Content $out
