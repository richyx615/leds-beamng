# Installs the Leds BeamNG mod (g923leds) into BeamNG.drive's mods folder.
# Instala el mod de Leds BeamNG (g923leds) en la carpeta de mods de BeamNG.drive.
$mods    = Join-Path $env:LOCALAPPDATA 'BeamNG\BeamNG.drive\current\mods\unpacked'
$origen  = Join-Path $PSScriptRoot 'beamng_mod\lua\vehicle\protocols\g923leds.lua'
$destino = Join-Path $mods 'g923leds\lua\vehicle\protocols'
New-Item -ItemType Directory -Force $destino | Out-Null
Copy-Item $origen $destino -Force

# Other name this mod had / otro nombre que tuvo este mod
$viejo = Join-Path $mods 'ledsbeamng'
if (Test-Path $viejo) { Remove-Item -Recurse -Force $viejo }

Write-Host "Mod installed / Mod instalado: $destino\g923leds.lua"
Write-Host "Restart BeamNG.drive / Reinicia BeamNG.drive"
