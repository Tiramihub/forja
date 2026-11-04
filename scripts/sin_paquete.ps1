# Ejecuta una orden como proceso normal de Windows, fuera del paquete de Claude Desktop.
#
# Claude Desktop es una app empaquetada: sus procesos ven una copia aparte de %APPDATA%, sin las
# cuentas ni el historico del terminal real (docs/mql.md). Lo que necesite el MT5 de verdad se
# lanza con esto. Deja la salida en D:\forja_salidas\<Nombre>.txt y, al acabar, <Nombre>.fin con
# el codigo de salida. Desde una terminal normal no hace falta.
#
# Uso: pwsh -NoProfile -File scripts\sin_paquete.ps1 -Nombre p01 -Orden "uv run pytest -m mt5 ..."
param([Parameter(Mandatory)][string]$Nombre, [Parameter(Mandatory)][string]$Orden)
$d = 'D:\forja_salidas'
New-Item -ItemType Directory -Force $d | Out-Null
$sal = "$d\$Nombre.txt"; $fin = "$d\$Nombre.fin"
Remove-Item $sal, $fin -ErrorAction SilentlyContinue
$cmd = "$d\$Nombre.cmd"
Set-Content -Path $cmd -Encoding ascii -Value "@echo off`r`nchcp 65001 >nul`r`nset PYTHONIOENCODING=utf-8`r`ncd /d D:\forja`r`n$Orden > `"$sal`" 2>&1`r`necho %ERRORLEVEL% > `"$fin`"`r`nexit`r`n"
Start-Process explorer.exe -ArgumentList "`"$cmd`""
"lanzado: $cmd"
