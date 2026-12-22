# Uses the installed Windows app the way a person does, with the real pointer
# and pictures of the real screen. The self-check cannot see these: whether she
# is see-through on the desktop, the toolbar on hover and its buttons, clicks
# reaching the window behind her, dragging, always-on-top, another window
# covering her, the menu closing, and focus staying where it was.
#
#   powershell -File tools\win-live-check.ps1 -App "…\REM Lab Studio.exe" -Out folder
#
# -Scale 1.25 runs the app as on a display set to 125 %. Takes the pointer for
# about a minute; only for a test machine. Exits with 1 when something is not
# as it should be.
param([string]$App, [string]$Out, [double]$Scale = 1)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
Add-Type @'
using System; using System.Text; using System.Runtime.InteropServices; using System.Collections.Generic;
public static class W {
  public struct RECT { public int L, T, R, B; }
  public struct POINT { public int X, Y; }
  public delegate bool Proc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool EnumWindows(Proc p, IntPtr l);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr h, int i);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int t, uint f);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int x, int y, uint d, UIntPtr e);
  [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT p);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  public static string Under(int x, int y) { POINT p; p.X = x; p.Y = y; IntPtr h = WindowFromPoint(p); uint i; GetWindowThreadProcessId(h, out i); var s = new StringBuilder(99); GetClassName(h, s, 99);
    uint f; GetWindowThreadProcessId(GetForegroundWindow(), out f); return h + " " + Size(h) + " " + s + " of " + System.Diagnostics.Process.GetProcessById((int)i).ProcessName + ", active: " + System.Diagnostics.Process.GetProcessById((int)f).ProcessName; }
  public static string Size(IntPtr h) { RECT r; GetWindowRect(h, out r); return (r.R - r.L) + "x" + (r.B - r.T); }
  public static List<string> Windows(HashSet<uint> pids) {
    var o = new List<string>();
    EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p); RECT r; GetWindowRect(h, out r);
      if (pids.Contains(p) && IsWindowVisible(h) && r.R - r.L > 40 && r.B - r.T > 40) { var s = new StringBuilder(99); GetClassName(h, s, 99);
        o.Add(h + "," + r.L + "," + r.T + "," + (r.R - r.L) + "," + (r.B - r.T) + "," + GetWindowLong(h, -20) + "," + s); }
      return true; }, IntPtr.Zero);
    return o;
  }
}
'@
[void][W]::SetProcessDPIAware()
New-Item -ItemType Directory -Force $Out | Out-Null
$failed = 0
# Every line also goes to steps.txt with the time, to read beside the app's trace.
function Step($text) { Add-Content "$Out\steps.txt" "$([DateTimeOffset]::Now.ToUnixTimeMilliseconds()) $text" }
function Check($name, $ok, $detail) { if (-not $ok) { $script:failed++ }; $line = "{0}  {1}  {2}" -f $(if ($ok) { 'ok    ' } else { 'FAILED' }), $name, $detail; Step $line; Write-Output $line }
function Shot($name) {
  $b = [Windows.Forms.SystemInformation]::VirtualScreen; $i = New-Object Drawing.Bitmap $b.Width, $b.Height
  $g = [Drawing.Graphics]::FromImage($i); $g.CopyFromScreen($b.Location, [Drawing.Point]::Empty, $b.Size); $g.Dispose()
  if ($name) { $i.Save("$Out\$name.png") }; return $i
}
# The app's windows on screen: hers, the toolbar (564 wide) and menus.
function Mine {
  $ids = New-Object 'Collections.Generic.HashSet[uint32]'
  Get-Process 'REM Lab Studio' -ErrorAction SilentlyContinue | ForEach-Object { [void]$ids.Add([uint32]$_.Id) }
  [W]::Windows($ids) | ForEach-Object { $f = $_ -split ','; [pscustomobject]@{h = $f[0]; x = [int]$f[1]; y = [int]$f[2]; w = [int]$f[3]; ht = [int]$f[4]; ex = [int]$f[5]; top = ([int]$f[5] -band 8) -ne 0; class = $f[6]} }
}
function Her { Mine | Where-Object { [math]::Abs($_.w / $_.ht - 1.25) -lt 0.02 } | Select-Object -First 1 }
function Bar { Mine | Where-Object { [math]::Abs($_.w / $_.ht - 564 / 440) -lt 0.01 -and [math]::Abs($_.w / $_.ht - 1.25) -ge 0.02 } | Select-Object -First 1 }
# Real mouse input, as from a mouse. Not SetCursorPos: that moves the pointer
# without the input event the app is told about the pointer by.
$screen = [Windows.Forms.Screen]::PrimaryScreen.Bounds
function Glide($x, $y) {
  $p = [Windows.Forms.Cursor]::Position
  1..12 | ForEach-Object {
    $a = $p.X + ($x - $p.X) * $_ / 12; $b = $p.Y + ($y - $p.Y) * $_ / 12
    [W]::mouse_event(0x8001, [int][math]::Ceiling([math]::Round($a) * 65536 / $screen.Width), [int][math]::Ceiling([math]::Round($b) * 65536 / $screen.Height), 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 25
    if ($script:watch) { [void]$script:sizes.Add([W]::Size($script:watch)) }
  }
}
$watch = $null; $sizes = New-Object 'Collections.Generic.HashSet[string]'
function Press($f) { [W]::mouse_event($f, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 120 }

function Click { Press 2; Press 4 }
# A place in the toolbar's window, in its own units (bar/bar.css).
function OnBar($bar, $x, $y) { @([int]($bar.x + $x * $Scale), [int]($bar.y + $y * $Scale)) }
function Clicks { @(Get-Content "$Out\clicks.txt" -ErrorAction SilentlyContinue) }
# The window behind writes a click down a moment later, the first one slowly.
function ClicksReach($n) { for ($i = 0; $i -lt 30 -and (Clicks).Count -lt $n; $i++) { Start-Sleep -Milliseconds 200 }; Start-Sleep -Milliseconds 300; (Clicks).Count -eq $n }
# The app's menu, once it is on screen. Without a graphics card the first one
# can take more than a second.
function OpenMenu {
  $script:menuAfter = [Diagnostics.Stopwatch]::StartNew(); Press 8; Press 16
  while ($script:menuAfter.ElapsedMilliseconds -lt 6000) {
    $bars = @(Bar | ForEach-Object { $_.h }); $m = Mine | Where-Object { $_.h -ne $her.h -and $bars -notcontains $_.h } | Select-Object -First 1
    if ($m) { $script:menuAfter.Stop(); Start-Sleep -Milliseconds 700; return $m }
    Start-Sleep -Milliseconds 100
  }
}
# Right click where the pointer is: the menu opens, and a click elsewhere closes it.
function MenuCheck($name, $at) {
  Step "under the pointer: $([W]::Under($at[0], $at[1])), her window: $($her.h)"
  $m = OpenMenu; [void](Shot $name)
  Check "right click opens the menu ($name)" ($null -ne $m) "after $($script:menuAfter.ElapsedMilliseconds) ms $($m | ConvertTo-Json -Compress)"
  Glide ($screen.Width - 14) 10; Click; Start-Sleep 2; [void](Shot "$($name)_closed")
  $left = @(Mine | Where-Object { $_.h -ne $her.h })
  Check 'a click elsewhere closes it' ($left.Count -eq 0) ($left | ConvertTo-Json -Compress)
}
function Dark($shot, $at) { $c = $shot.GetPixel($at[0], $at[1]); ($c.R + $c.G + $c.B) -lt 210 }
function Open {
  $switches = @("--force-device-scale-factor=$($Scale.ToString([Globalization.CultureInfo]::InvariantCulture))")
  return Start-Process $App -PassThru -ArgumentList $switches -RedirectStandardOutput "$Out\trace$((Get-ChildItem $Out -Filter 'trace*').Count).txt"
}
function Launch {
  $p = Open
  for ($i = 0; $i -lt 60 -and -not (Her); $i++) { Start-Sleep -Milliseconds 500 }
  Start-Sleep 6; return $p
}
# Her toolbar's last button, with the pointer on her at $at.
function QuitButton($run, $at) {
  Glide $at[0] $at[1]; Start-Sleep -Milliseconds 1200; $bar = Bar
  Check 'the toolbar is there to quit' ($null -ne $bar) ''
  if ($bar) {
    $quit = OnBar $bar 282 273; Glide $quit[0] $quit[1]; Start-Sleep -Milliseconds 300; Click
    [void]$run.WaitForExit(8000); Check 'its quit button quits' $run.HasExited ''
  }
}
$env:REMLAB_DESKTOP_TRACE = '1'

# A plain window of one colour that fills the screen: what is behind her.
$back = Start-Process powershell -PassThru -ArgumentList '-NoProfile', '-Command', @"
Add-Type -AssemblyName System.Windows.Forms; `$f = New-Object Windows.Forms.Form; `$f.Text = 'behind'; `$f.FormBorderStyle = 'None'; `$f.WindowState = 'Maximized'
`$f.BackColor = [Drawing.Color]::FromArgb(30, 140, 90); `$f.Add_MouseDown({ Add-Content '$Out\clicks.txt' ('{0},{1}' -f `$_.X, `$_.Y) }); [void]`$f.ShowDialog()
"@
Start-Sleep 4
for ($i = 0; $i -lt 40 -and [W]::GetForegroundWindow() -ne [W]::FindWindow([NullString]::Value, 'behind'); $i++) { Start-Sleep -Milliseconds 500 }
Start-Sleep 1; $focus = [W]::GetForegroundWindow()
$run = Launch
$her = Her
Check 'she is on the desktop' ($null -ne $her) ($her | ConvertTo-Json -Compress)
if ($null -eq $her) { [void](Shot '01_start'); Mine; exit 1 }
Check 'always on top' $her.top $her.top
# WS_EX_TOOLWINDOW keeps her out of the taskbar and Alt+Tab, WS_EX_NOACTIVATE
# keeps the focus where it is.
Check 'not in the taskbar, cannot be activated' (($her.ex -band 0x80) -and ($her.ex -band 0x08000000)) ('0x{0:X8}' -f $her.ex)
$s = Shot '01_start'
$corners = @(@(3, 3), @(($her.w - 4), 3), @(3, [int]($her.ht / 2))) | ForEach-Object { $c = $s.GetPixel($her.x + $_[0], $her.y + $_[1]); "$($c.R),$($c.G),$($c.B)" }
Check 'the empty part of her window is see-through' (@($corners | Where-Object { $_ -ne '30,140,90' }).Count -eq 0) ($corners -join ' ')
Check 'opening her did not take the focus' ([W]::GetForegroundWindow() -eq $focus) "$([W]::GetForegroundWindow()) $focus"

# Positions in her window for 桑多涅 standing: skirt, and empty top left corner.
$skirt = @([int]($her.x + $her.w * 0.5), [int]($her.y + $her.ht * 0.86)); $empty = @([int]($her.x + 12), [int]($her.y + 12))
Glide $skirt[0] $skirt[1]; Start-Sleep -Milliseconds 1200
$s = Shot '02_hover'; $bar = Bar
Check 'the toolbar appears when the pointer is on her' ($null -ne $bar) ($bar | ConvertTo-Json -Compress)
if ($bar) { Check 'and is drawn' (Dark $s (OnBar $bar 260 150)) '' }
Glide $empty[0] $empty[1]; Start-Sleep 2
Check 'and goes away again' ($null -eq (Bar)) ''
Click
Check 'a click on the empty part reaches the window behind' (ClicksReach 1) ((Clicks) -join ' ')

$focus = [W]::GetForegroundWindow(); $watch = [IntPtr][long]$her.h
# At 125 % and 150 % Windows rounds her window by a few pixels, depending on where it is.
$near = if ($Scale -eq 1) { 0 } else { 6 }; $width = 600 * $Scale; $height = 480 * $Scale
function RightSize($w, $h) { [math]::Abs($w - $width) -le $near -and [math]::Abs($h - $height) -le $near }
foreach ($step in @(-160, -50), @(70, 25), @(-33, 14)) {
  $from = Her; $at = @([int]($from.x + $from.w * 0.5), [int]($from.y + $from.ht * 0.86))
  Glide $at[0] $at[1]; Start-Sleep -Milliseconds 400; Press 2; Glide ($at[0] + $step[0]) ($at[1] + $step[1]); Start-Sleep -Milliseconds 300; Press 4; Start-Sleep -Milliseconds 600
  $to = Her
  Check "dragging moves her by as much as the pointer ($($step -join ','))" ([math]::Abs($to.x - $from.x - $step[0]) -le 2 -and [math]::Abs($to.y - $from.y - $step[1]) -le 2) "$($from.x),$($from.y) -> $($to.x),$($to.y)"
}
[void](Shot '03_dragged')
$watch = $null
Check 'and leaves her size alone' (RightSize $to.w $to.ht) "$($width)x$($height): $($sizes -join ' ')"
Check 'dragging her did not take the focus' ([W]::GetForegroundWindow() -eq $focus) ''

$at = @([int]($to.x + $to.w * 0.5), [int]($to.y + $to.ht * 0.86))
Glide $at[0] $at[1]; Start-Sleep 1; MenuCheck '03_menu' $at

# Choosing something in the menu (the wind, its eighth line): it is done, and
# the window that was active is active again, so typing goes on there.
$focus = [W]::GetForegroundWindow(); Glide $at[0] $at[1]; Start-Sleep 1
$menu = OpenMenu
if ($menu) {
  Glide ($menu.x + 110 * $Scale) ($menu.y + 268 * $Scale); Start-Sleep -Milliseconds 300; [void](Shot '03_menu_item'); Click; Start-Sleep 1
  $saved = Get-Content "$env:APPDATA\REM Lab Studio\desktop.json" -Raw -Encoding utf8 | ConvertFrom-Json
  Check 'the menu does what is chosen' ($saved.wind -eq $false) ($saved | ConvertTo-Json -Compress)
  Check 'and gives the focus back' ([W]::GetForegroundWindow() -eq $focus) "$([W]::Under(10, 10)) $([W]::GetForegroundWindow()) $focus"
} else { Check 'the menu opens again' $false '' }

# The toolbar's buttons: open the settings, turn always-on-top off.
$focus = [W]::GetForegroundWindow(); Glide $at[0] $at[1]; Start-Sleep 1; $bar = Bar
Check 'the toolbar is there again' ($null -ne $bar) ($bar | ConvertTo-Json -Compress)
if ($bar) {
  $more = OnBar $bar 282 221; Glide $more[0] $more[1]; Start-Sleep -Milliseconds 400; Click; Start-Sleep 1
  $s = Shot '04_settings'; $panel = @(8, 320) | Where-Object { Dark $s (OnBar $bar ($_ + 6) 114) } | Select-Object -First 1
  Check 'its settings button opens the panel' ($null -ne $panel) "$panel"
  if ($null -ne $panel) {
    $toggle = OnBar $bar ($panel + 204) 290; Glide $toggle[0] $toggle[1]; Start-Sleep -Milliseconds 300; Click; Start-Sleep -Milliseconds 600
    [void](Shot '05_not_on_top'); Check 'its switch turns always-on-top off' (-not (Her).top) ''
    Glide $more[0] $more[1]; Click
  }
  Check 'using it did not take the focus' ([W]::GetForegroundWindow() -eq $focus) ''
}

# Another window over her: the pointer there is not on her.
Glide ($screen.Width - 14) 10; Start-Sleep 2
$behind = [W]::FindWindow([NullString]::Value, 'behind'); [void][W]::SetWindowPos($behind, [IntPtr]::Zero, 0, 0, 0, 0, 0x13)
$n = (Clicks).Count
Glide $at[0] $at[1]; Glide ($at[0] - 60) ($at[1] - 40); Glide ($at[0] + 40) $at[1]; $moving = Bar; Glide $at[0] $at[1]; Start-Sleep -Milliseconds 1200; $s = Shot '06_covered'; $c = $s.GetPixel($at[0], $at[1])
Check 'not always on top, another window covers her' ("$($c.R),$($c.G),$($c.B)" -eq '30,140,90') "$($c.R),$($c.G),$($c.B)"
Check 'no toolbar over that window' ($null -eq $moving -and $null -eq (Bar)) ''
Click; Check 'and that window gets the click' (ClicksReach ($n + 1)) ''
Glide ($screen.Width - 14) 10; [void][W]::SetWindowPos($behind, [IntPtr]1, 0, 0, 0, 0, 0x13); Start-Sleep -Milliseconds 500
Glide $at[0] $at[1]; Start-Sleep -Milliseconds 1200
Check 'uncovered, the toolbar appears again' ($null -ne (Bar)) ''
$from = Her; Press 2; Glide ($at[0] - 24) ($at[1] - 16); Start-Sleep -Milliseconds 300; Press 4; Start-Sleep -Milliseconds 600; $to = Her
Check 'uncovered, she can be dragged' ([math]::Abs($to.x - $from.x + 24) -le 2 -and [math]::Abs($to.y - $from.y + 16) -le 2) "$($from.x),$($from.y) -> $($to.x),$($to.y)"
$at = @([int]($to.x + $to.w * 0.5), [int]($to.y + $to.ht * 0.86)); Glide $at[0] $at[1]; Start-Sleep 1

MenuCheck '07_menu' $at

# The click above brought the window behind to the front, over her. Opening the
# app again while it runs brings her up.
[void][W]::SetWindowPos($behind, [IntPtr]::Zero, 0, 0, 0, 0, 0x13); Start-Sleep -Milliseconds 500
$focus = [W]::GetForegroundWindow(); $c = (Shot '08_under').GetPixel($at[0], $at[1]); $under = "$($c.R),$($c.G),$($c.B)"
$second = Open; $took = [Diagnostics.Stopwatch]::StartNew(); [void]$second.WaitForExit(15000); $took.Stop(); Start-Sleep 1; $c = (Shot '08_opened_twice').GetPixel($at[0], $at[1])
Check 'opened a second time, she comes up from under another window' ($under -eq '30,140,90' -and "$($c.R),$($c.G),$($c.B)" -ne '30,140,90') "$under -> $($c.R),$($c.G),$($c.B)"
Check 'and the second copy quits' $second.HasExited "after $($took.ElapsedMilliseconds) ms"
Check 'still not always on top, and without the focus' (-not (Her).top -and [W]::GetForegroundWindow() -eq $focus) ''

# Quitting from the toolbar and opening her again.
[void][W]::SetWindowPos($behind, [IntPtr]1, 0, 0, 0, 0, 0x13); Start-Sleep -Milliseconds 500
QuitButton $run $at
Get-Process 'REM Lab Studio' -ErrorAction SilentlyContinue | Stop-Process -Force
[void][W]::SetWindowPos($behind, [IntPtr]::Zero, 0, 0, 0, 0, 0x13); Start-Sleep 1
[void](Launch); $again = Her; $s = Shot '10_again'
Check 'opened again she is where she was, still not on top' ([math]::Abs($again.x - $to.x) -le 2 -and [math]::Abs($again.y - $to.y) -le 2 -and (RightSize $again.w $again.ht) -and -not $again.top) "$($to.x),$($to.y) -> $($again.x),$($again.y) $($again.w)x$($again.ht)"
$corners = @(@(($again.w - 4), 3), @(($again.w - 4), [int]($again.ht / 2))) | ForEach-Object { $c = $s.GetPixel($again.x + $_[0], [math]::Max(0, $again.y + $_[1])); "$($c.R),$($c.G),$($c.B)" }
$c = $s.GetPixel([int]($again.x + $again.w * 0.5), [int]($again.y + $again.ht * 0.86)); $body = "$($c.R),$($c.G),$($c.B)"
Check 'and see-through again' (@($corners | Where-Object { $_ -ne '30,140,90' }).Count -eq 0 -and $body -ne '30,140,90') "$($corners -join ' ') her: $body"

Get-Process 'REM Lab Studio' -ErrorAction SilentlyContinue | Stop-Process -Force

# A data folder beside the app that cannot be written to: she says so, is there
# for this once, and quits without an error. (The name in character codes:
# Windows PowerShell does not read this file as UTF-8.)
$data = Join-Path (Split-Path $App) "REM Lab Studio $([char]0x6570)$([char]0x636E)"
New-Item -ItemType Directory $data | Out-Null; icacls $data /deny "$($env:USERNAME):(OI)(CI)(WD,AD)" | Out-Null   # no new files or folders
$run = Open; $asks = $null
for ($i = 0; $i -lt 60 -and -not $asks; $i++) { Start-Sleep -Milliseconds 500; $asks = Mine | Select-Object -First 1 }
Start-Sleep 1; [void](Shot '11_not_writable')
Check 'a data folder that cannot be written to: she says so' ($asks.class -eq '#32770') ($asks | ConvertTo-Json -Compress)
# Its only button, by the number Electron gives it.
if ($asks) { [void][W]::PostMessage([IntPtr][long]$asks.h, 0x466, [IntPtr]100, [IntPtr]::Zero) }
for ($i = 0; $i -lt 60 -and -not (Her); $i++) { Start-Sleep -Milliseconds 500 }
Start-Sleep 6; $her = Her; [void](Shot '12_for_once')
Check 'and is there all the same' ($null -ne $her) ($her | ConvertTo-Json -Compress)
if ($her) { QuitButton $run @([int]($her.x + $her.w * 0.5), [int]($her.y + $her.ht * 0.86)) }
[void](Shot '13_quit')
Check 'nothing was written there' (@(Get-ChildItem $data -Force).Count -eq 0) ''
Get-Process 'REM Lab Studio' -ErrorAction SilentlyContinue | Stop-Process -Force
icacls $data /remove:d $env:USERNAME | Out-Null; Remove-Item $data -Recurse -Force

Stop-Process $back.Id -Force -ErrorAction SilentlyContinue
Write-Output "$failed failed"
exit [int]($failed -gt 0)
