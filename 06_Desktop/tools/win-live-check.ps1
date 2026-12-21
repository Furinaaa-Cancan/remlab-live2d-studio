# Uses the installed Windows app the way a person does, with the real pointer
# and pictures of the real screen. The self-check cannot see these: whether she
# is see-through on the desktop, the toolbar on hover, clicks reaching the
# window behind her, dragging, the menu closing, and focus staying where it was.
#
#   powershell -File tools\win-live-check.ps1 -App "…\REM Lab Studio.exe" -Out folder
#
# Takes the pointer for about a minute; only for a test machine. Exits with 1
# when something is not as it should be.
param([string]$App, [string]$Out)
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
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int x, int y, uint d, UIntPtr e);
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
function Check($name, $ok, $detail) { if (-not $ok) { $script:failed++ }; Write-Output ("{0}  {1}  {2}" -f $(if ($ok) { 'ok    ' } else { 'FAILED' }), $name, $detail) }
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
function Glide($x, $y) { $p = [Windows.Forms.Cursor]::Position; 1..12 | ForEach-Object { [void][W]::SetCursorPos([int]($p.X + ($x - $p.X) * $_ / 12), [int]($p.Y + ($y - $p.Y) * $_ / 12)); Start-Sleep -Milliseconds 25 } }
function Press($f) { [W]::mouse_event($f, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 120 }

# A plain window of one colour that fills the screen: what is behind her.
$back = Start-Process powershell -PassThru -ArgumentList '-NoProfile', '-Command', @"
Add-Type -AssemblyName System.Windows.Forms; `$f = New-Object Windows.Forms.Form; `$f.Text = 'behind'; `$f.FormBorderStyle = 'None'; `$f.WindowState = 'Maximized'
`$f.BackColor = [Drawing.Color]::FromArgb(30, 140, 90); `$f.Add_MouseDown({ Add-Content '$Out\clicks.txt' ('{0},{1}' -f `$_.X, `$_.Y) }); [void]`$f.ShowDialog()
"@
Start-Sleep 4
$focus = [W]::GetForegroundWindow()
$run = Start-Process $App -PassThru
for ($i = 0; $i -lt 60 -and -not (Her); $i++) { Start-Sleep -Milliseconds 500 }
Start-Sleep 6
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
[void](Shot '02_hover'); $bar = Bar
Check 'the toolbar appears when the pointer is on her' ($null -ne $bar) ($bar | ConvertTo-Json -Compress)
Glide $empty[0] $empty[1]; Start-Sleep 2
Check 'and goes away again' ($null -eq (Bar)) ''
Press 2; Press 4; Start-Sleep -Milliseconds 500
$clicks = @(Get-Content "$Out\clicks.txt" -ErrorAction SilentlyContinue)
Check 'a click on the empty part reaches the window behind' ($clicks.Count -eq 1) ($clicks -join ' ')

$focus = [W]::GetForegroundWindow(); $from = Her
Glide $skirt[0] $skirt[1]; Start-Sleep -Milliseconds 400; Press 2; Glide ($skirt[0] - 160) ($skirt[1] - 90); Start-Sleep -Milliseconds 300; Press 4; Start-Sleep -Milliseconds 600
$to = Her; [void](Shot '03_dragged')
Check 'dragging moves her by as much as the pointer' ([math]::Abs($to.x - $from.x + 160) -le 2 -and [math]::Abs($to.y - $from.y + 90) -le 2 -and $to.w -eq $from.w -and $to.ht -eq $from.ht) "$($from.x),$($from.y) -> $($to.x),$($to.y) size $($to.w)x$($to.ht)"
Check 'dragging her did not take the focus' ([W]::GetForegroundWindow() -eq $focus) ''

$before = @(Mine).Count
Press 8; Press 16; Start-Sleep 1; [void](Shot '04_menu'); $with = @(Mine | Where-Object { $_.h -ne $to.h -and [math]::Abs($_.w / $_.ht - 564 / 440) -ge 0.01 })
Check 'right click opens the menu' ($with.Count -ge 1) ($with | ConvertTo-Json -Compress)
Glide 40 40; Press 2; Press 4; Start-Sleep 2; [void](Shot '05_menu_closed')
$left = @(Mine | Where-Object { $_.h -ne $to.h })
Check 'a click elsewhere closes it' ($left.Count -eq 0) ($left | ConvertTo-Json -Compress)

Get-Process 'REM Lab Studio' -ErrorAction SilentlyContinue | Stop-Process -Force
Stop-Process $back.Id -Force -ErrorAction SilentlyContinue
Write-Output "$failed failed"
exit [int]($failed -gt 0)
