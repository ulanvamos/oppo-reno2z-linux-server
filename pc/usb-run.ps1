# Reno 2Z'de USB kablosu uzerinden kabuk betigi calistirir (root). Kurulum istemez, Windows PowerShell 5.1 yeter.
# En saglami (Bash araciyla, tirnak derdi olmaz):
#   powershell -NoProfile -ExecutionPolicy Bypass -File usb-run.ps1 -Sure 30 <<'EOF'
#   uptime; pil
#   EOF
# Ya da: ... -File usb-run.ps1 -Dosya betik.sh      Tek ve tirnaksiz komut icin: -Komut "uptime"
# Cikti betik bitince toplu gelir. Sure dolarsa telefondaki komut Ctrl-C ile durdurulur, kabuk takili kalmaz.
param([string]$Komut, [string]$Dosya, [int]$Sure = 30)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
if ($Dosya) { $Komut = [IO.File]::ReadAllText((Resolve-Path $Dosya)) }
elseif (-not $Komut -and [Console]::IsInputRedirected) { $Komut = (New-Object IO.StreamReader ([Console]::OpenStandardInput()), (New-Object Text.UTF8Encoding $false)).ReadToEnd() }
if (-not $Komut) { 'Kullanim: -Komut "..." ya da -Dosya betik.sh [-Sure saniye]'; exit 2 }
$Komut = $Komut -creplace "`r`n", "`n"
$ad = Get-PnpDevice -PresentOnly -Class Ports -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -cmatch 'VID_1D6B&PID_0104' } | Select-Object -First 1
if (-not $ad -or $ad.FriendlyName -cnotmatch '\((COM\d+)\)') { 'TELEFON USB DE YOK: kablo takili mi, telefon acik mi?'; exit 3 }
$s = New-Object IO.Ports.SerialPort $Matches[1], 115200
$s.ReadTimeout = 200; $s.WriteTimeout = 5000; $s.DtrEnable = $true; $s.Encoding = [Text.Encoding]::ASCII
try { $s.Open() } catch { "PORT ACILAMADI (baska bir program kullaniyor olabilir): $($_.Exception.Message)"; exit 4 }
try {
    $im = 'Z' + (Get-Random -Minimum 100000 -Maximum 999999) + 'Z'
    $b = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Komut))
    function Send-Line($x) { $s.Write($x + "`n"); Start-Sleep -Milliseconds 40; [void]$s.ReadExisting() }
    Send-Line ''; Send-Line 'stty -echo'; Send-Line "rm -f /run/$im.b64"
    for ($i = 0; $i -lt $b.Length; $i += 400) { Send-Line ("echo " + $b.Substring($i, [Math]::Min(400, $b.Length - $i)) + " >> /run/$im.b64") }
    $s.DiscardInBuffer()
    $s.Write("base64 -d /run/$im.b64 > /run/$im.sh; sh /run/$im.sh > /run/$im.out 2>&1 < /dev/null; echo; echo $im''B; base64 /run/$im.out; echo $im''S; rm -f /run/$im.*`n")
    $d = New-Object Text.StringBuilder; $t = [Diagnostics.Stopwatch]::StartNew(); $bitti = $false
    while ($t.Elapsed.TotalSeconds -lt $Sure) {
        [void]$d.Append($s.ReadExisting())
        if ($d.ToString().Contains($im + 'S')) { $bitti = $true; break }
        Start-Sleep -Milliseconds 50
    }
    if (-not $bitti) {
        1..2 | ForEach-Object { $s.Write([string][char]3); Start-Sleep -Milliseconds 400 }
        $s.Write("rm -f /run/$im.*`n"); Start-Sleep -Milliseconds 200
        "ZAMAN ASIMI: $Sure saniyede bitmedi, durduruldu. Uzun isleri telefonda arka planda baslat."; exit 5
    }
    $m = [regex]::Match($d.ToString(), $im + 'B(.*?)' + $im + 'S', 'Singleline')
    [Console]::Out.Write([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String(($m.Groups[1].Value -creplace '[^A-Za-z0-9+/=]', ''))))
} finally { $s.Close() }
