# Temporary: which setting makes her window white when always-on-top is off
# from the start. Each case is the unpacked app with one line of main.js changed.
$App = "$PWD\app\REM Lab Studio\REM Lab Studio.exe"; $Out = "$env:RUNNER_TEMP\probe"; $Scale = 1
$source = Get-Content "$PSScriptRoot\win-live-check.ps1" -Raw
$start = $source.IndexOf('$ErrorActionPreference'); $end = $source.IndexOf('$focus = [W]::GetForegroundWindow()')
. ([scriptblock]::Create($source.Substring($start, $end - $start)))
for ($i = 0; $i -lt 40 -and [W]::FindWindow([NullString]::Value, 'behind') -eq [IntPtr]::Zero; $i++) { Start-Sleep -Milliseconds 500 }
$main = "$PWD\app\REM Lab Studio\resources\app\main.js"; $code = [IO.File]::ReadAllText($main)
$level = 'win.setAlwaysOnTop(settings.top, TOP);'; $off = '{"character":"sandrone","height":480,"top":false}'
$show = "win.once('ready-to-show', () => win.showInactive());"
$cases = @(
  @('a_fresh', $null, '', ''),
  @('b_on_saved', '{"character":"sandrone","height":480,"top":true,"x":237,"y":213}', '', ''),
  @('c_off', $off, '', ''),
  @('d_off_no_level_call', $off, $level, "if (settings.top) $level"),
  @('e_off_after_shown', $off, $level, "win.setAlwaysOnTop(true, TOP); win.once('show', () => setTimeout(() => win.setAlwaysOnTop(settings.top, TOP), 500));"),
  @('f_off_not_toolbar', $off, "type: 'toolbar', focusable: false", 'focusable: false'),
  @('g_off_focusable', $off, "type: 'toolbar', focusable: false", "type: 'toolbar'"),
  @('h_off_occlusion_on', $off, "if (WIN) app.commandLine.appendSwitch('disable-features', 'CalculateNativeWinOcclusion');", ''),
  @('i_off_no_first_setbounds', $off, 'if (WIN) win.setBounds(initialBounds());', ''),
  @('j_off_repaint', $off, $show, "win.once('ready-to-show', () => { win.showInactive(); setTimeout(() => win.setBackgroundColor('#00000000'), 1500); });")
)
foreach ($c in $cases) {
  $name, $settings, $from, $to = $c
  if ($from -and -not $code.Contains($from)) { "$name  not in main.js: $from"; continue }
  [IO.File]::WriteAllText($main, $(if ($from) { $code.Replace($from, $to) } else { $code }))
  $data = "$Out\data_$name"; New-Item -ItemType Directory -Force $data | Out-Null; $env:REMLAB_DESKTOP_DATA = $data
  if ($settings) { [IO.File]::WriteAllText("$data\desktop.json", $settings) }
  $run = Start-Process $App -PassThru -RedirectStandardOutput "$Out\$name.txt"
  for ($i = 0; $i -lt 40 -and -not (Her); $i++) { Start-Sleep -Milliseconds 300 }
  $seen = foreach ($n in 1..3) {
    Start-Sleep -Milliseconds 1500; $her = Her; if (-not $her) { 'gone'; continue }
    $s = Shot $(if ($n -eq 3) { $name }); $p = $s.GetPixel([math]::Max($her.x, 0) + 8, $her.y + 200); $s.Dispose(); "$($p.R),$($p.G),$($p.B)"
  }
  "$name  top=$($her.top) ex=0x$('{0:X8}' -f $her.ex)  $($seen -join ' | ')"
  Get-Process 'REM Lab Studio' -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep -Milliseconds 700
}
Get-ChildItem $Out -Directory | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Stop-Process $back.Id -Force -ErrorAction SilentlyContinue
exit 0
