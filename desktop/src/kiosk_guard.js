'use strict';
const { app } = require('electron');
const { execFile, spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

let _kioskLockActive = false;

function lockStatePath() {
  return path.join(app.getPath('userData'), 'lock_state.json');
}

function setWindowsTaskbarHidden(hidden) {
  if (process.platform !== 'win32') return;
  try {
    const swCmd = hidden ? 0 : 5; // SW_HIDE = 0, SW_SHOW = 5
    const enVal = hidden ? '$false' : '$true';
    const ps = [
      'Add-Type -TypeDefinition \'using System; using System.Runtime.InteropServices; public class ZxTb { [DllImport("user32.dll")] public static extern IntPtr FindWindow(string c, string n); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd); [DllImport("user32.dll")] public static extern bool EnableWindow(IntPtr h, bool en); }\';',
      `$h1=[ZxTb]::FindWindow('Shell_TrayWnd',$null); if($h1 -ne [IntPtr]::Zero){[ZxTb]::EnableWindow($h1,${enVal})|Out-Null; [ZxTb]::ShowWindow($h1,${swCmd})|Out-Null};`,
      `$h2=[ZxTb]::FindWindow('Shell_SecondaryTrayWnd',$null); if($h2 -ne [IntPtr]::Zero){[ZxTb]::EnableWindow($h2,${enVal})|Out-Null; [ZxTb]::ShowWindow($h2,${swCmd})|Out-Null};`
    ].join(' ');
    const child = spawn('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps], {
      detached: true, stdio: 'ignore', windowsHide: true
    });
    child.unref();
  } catch (_) {}
}

function pausePlayingMediaWindows() {
  if (process.platform !== 'win32') return;
  try {
    const ps = [
      'Add-Type -TypeDefinition \'using System; using System.Runtime.InteropServices; public class ZxMedia { [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd); }\';',
      '[ZxMedia]::keybd_event(0xB3,0,0,[UIntPtr]::Zero); [ZxMedia]::keybd_event(0xB3,0,2,[UIntPtr]::Zero);', // VK_MEDIA_PLAY_PAUSE
      '[ZxMedia]::keybd_event(0xB2,0,0,[UIntPtr]::Zero); [ZxMedia]::keybd_event(0xB2,0,2,[UIntPtr]::Zero);', // VK_MEDIA_STOP
      'Get-Process | Where-Object { $_.MainWindowHandle -ne 0 -and $_.ProcessName -match "^(msedge|chrome|firefox|potplayer|vlc|qqlive|qyclient|bilibili|douyin|youku|kugou|cloudmusic)$" } | ForEach-Object { [ZxMedia]::ShowWindow($_.MainWindowHandle, 6) | Out-Null };'
    ].join(' ');
    spawn('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps], { detached: true, stdio: 'ignore', windowsHide: true }).unref();
  } catch (_) {}
}

function turnOffMonitor() {
  if (process.platform !== 'win32') return;
  try {
    const ps = 'Add-Type -TypeDefinition \'using System; using System.Runtime.InteropServices; public class ZxMon { [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l); }\'; [ZxMon]::SendMessage([IntPtr]0xFFFF, 0x0112, [IntPtr]0xF170, [IntPtr]2) | Out-Null;';
    spawn('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps], { detached: true, stdio: 'ignore', windowsHide: true }).unref();
  } catch (_) {}
}

function setLockGuardianState(active) {
  _kioskLockActive = !!active;
  setWindowsTaskbarHidden(_kioskLockActive);
  if (_kioskLockActive) pausePlayingMediaWindows();
  const fp = lockStatePath();
  try {
    if (_kioskLockActive) {
      fs.mkdirSync(path.dirname(fp), { recursive: true });
      fs.writeFileSync(fp, JSON.stringify({ locked: true, pid: process.pid, ts: Date.now() }), { mode: 0o600 });
      if (process.platform === 'win32' && app.isPackaged) {
        const exe = process.execPath.replace(/'/g, "''");
        const stateFile = fp.replace(/'/g, "''");
        const ps = [
          'Add-Type -TypeDefinition \'using System; using System.Text; using System.Runtime.InteropServices; public class ZxG { [DllImport("user32.dll")] public static extern IntPtr FindWindow(string c, string n); [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow(); [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid); [DllImport("user32.dll")] public static extern int GetClassName(IntPtr h, StringBuilder sb, int max); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd); [DllImport("user32.dll")] public static extern bool EnableWindow(IntPtr h, bool en); [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo); }\';',
          `$sf='${stateFile}';$exe='${exe}';`,
          `while(Test-Path $sf){`,
          `  try{$st=Get-Content $sf -Raw|ConvertFrom-Json}catch{break}`,
          `  if(-not $st.locked){break}`,
          `  Stop-Process -Name Taskmgr -Force -ErrorAction SilentlyContinue;`,
          `  $h1=[ZxG]::FindWindow('Shell_TrayWnd',$null); if($h1 -ne [IntPtr]::Zero){[ZxG]::EnableWindow($h1,$false)|Out-Null;[ZxG]::ShowWindow($h1,0)|Out-Null};`,
          `  $h2=[ZxG]::FindWindow('Shell_SecondaryTrayWnd',$null); if($h2 -ne [IntPtr]::Zero){[ZxG]::EnableWindow($h2,$false)|Out-Null;[ZxG]::ShowWindow($h2,0)|Out-Null};`,
          `  $fg=[ZxG]::GetForegroundWindow();`,
          `  if($fg -ne [IntPtr]::Zero){`,
          `    [uint32]$fpid=0; [ZxG]::GetWindowThreadProcessId($fg,[ref]$fpid)|Out-Null;`,
          `    $fproc=Get-Process -Id $fpid -ErrorAction SilentlyContinue;`,
          `    $fpn=if($fproc){$fproc.ProcessName.ToLower()}else{''};`,
          `    $sb=New-Object System.Text.StringBuilder 128; [ZxG]::GetClassName($fg,$sb,128)|Out-Null; $fcls=$sb.ToString();`,
          `    if($fpn -in @('startmenuexperiencehost','shellexperiencehost','searchhost','searchapp','explorer') -or $fcls -in @('MultitaskingViewFrame','Windows.UI.Core.CoreWindow','TaskListThumbnailWnd','LauncherTipWnd')){`,
          `      [ZxG]::ShowWindow($fg,0)|Out-Null;`,
          `      [ZxG]::keybd_event(0x1B,0,0,[UIntPtr]::Zero); [ZxG]::keybd_event(0x1B,0,2,[UIntPtr]::Zero);`,
          `      $lp=Get-Process -Id $st.pid -ErrorAction SilentlyContinue;`,
          `      if($lp -and $lp.MainWindowHandle -ne 0){ [ZxG]::SetForegroundWindow($lp.MainWindowHandle)|Out-Null }`,
          `    }`,
          `  }`,
          `  $alive=Get-Process -Id $st.pid -ErrorAction SilentlyContinue;`,
          `  if(-not $alive){Start-Process -FilePath $exe -ArgumentList '--reenter-lock';break}`,
          `  Start-Sleep -Milliseconds 450`,
          `}`
        ].join(' ');
        const child = spawn('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps], {
          detached: true,
          stdio: 'ignore',
          windowsHide: true
        });
        child.unref();

        // 底层 Win32 全局键盘钩子（WH_KEYBOARD_LL）：在 Windows 系统层拦截 Alt+Tab / Alt+Esc / Alt+F4 / Alt+Space / Win键 / Win+Tab / Win+D / Ctrl+Esc / Ctrl+Shift+Esc / F11 / F12
        const kbPs = [
          'Add-Type -AssemblyName System.Windows.Forms;',
          'Add-Type -TypeDefinition @"',
          'using System; using System.Diagnostics; using System.Runtime.InteropServices;',
          'public class ZxKbHook {',
          '  public delegate IntPtr LowLevelKeyboardProc(int nCode, IntPtr wParam, IntPtr lParam);',
          '  private static LowLevelKeyboardProc _proc = HookCallback;',
          '  private static IntPtr _hookID = IntPtr.Zero;',
          '  [StructLayout(LayoutKind.Sequential)] public struct KBDLLHOOKSTRUCT { public uint vkCode; public uint scanCode; public uint flags; public uint time; public IntPtr dwExtraInfo; }',
          '  [DllImport("user32.dll", SetLastError=true)] private static extern IntPtr SetWindowsHookEx(int idHook, LowLevelKeyboardProc lpfn, IntPtr hMod, uint dwThreadId);',
          '  [DllImport("user32.dll", SetLastError=true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool UnhookWindowsHookEx(IntPtr hhk);',
          '  [DllImport("user32.dll")] private static extern IntPtr CallNextHookEx(IntPtr hhk, int nCode, IntPtr wParam, IntPtr lParam);',
          '  [DllImport("kernel32.dll", CharSet=CharSet.Auto)] private static extern IntPtr GetModuleHandle(string lpModuleName);',
          '  [DllImport("user32.dll")] private static extern short GetAsyncKeyState(int vKey);',
          '  public static void Start() { using (Process cur = Process.GetCurrentProcess()) using (ProcessModule mod = cur.MainModule) { _hookID = SetWindowsHookEx(13, _proc, GetModuleHandle(mod.ModuleName), 0); } }',
          '  public static void Stop() { if (_hookID != IntPtr.Zero) { UnhookWindowsHookEx(_hookID); _hookID = IntPtr.Zero; } }',
          '  private static IntPtr HookCallback(int nCode, IntPtr wParam, IntPtr lParam) {',
          '    if (nCode >= 0) {',
          '      var info = (KBDLLHOOKSTRUCT)Marshal.PtrToStructure(lParam, typeof(KBDLLHOOKSTRUCT));',
          '      uint vk = info.vkCode;',
          '      bool alt = (info.flags & 0x20) != 0 || (GetAsyncKeyState(0x12) & 0x8000) != 0;',
          '      bool ctrl = (GetAsyncKeyState(0x11) & 0x8000) != 0;',
          '      if (vk == 0x5B || vk == 0x5C || vk == 0x5D || vk == 0x7A || vk == 0x7B) return (IntPtr)1;',
          '      if (alt && (vk == 0x09 || vk == 0x1B || vk == 0x73 || vk == 0x20)) return (IntPtr)1;',
          '      if (ctrl && vk == 0x1B) return (IntPtr)1;',
          '    }',
          '    return CallNextHookEx(_hookID, nCode, wParam, lParam);',
          '  }',
          '}',
          '"@;',
          `$sf='${stateFile}';`,
          '[ZxKbHook]::Start();',
          '$tm = New-Object System.Windows.Forms.Timer; $tm.Interval = 500;',
          '$tm.Add_Tick({ if (-not (Test-Path $sf)) { $tm.Stop(); [ZxKbHook]::Stop(); [System.Windows.Forms.Application]::ExitThread(); } });',
          '$tm.Start(); [System.Windows.Forms.Application]::Run();'
        ].join('\n');
        const kbChild = spawn('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-STA', '-Command', kbPs], {
          detached: true,
          stdio: 'ignore',
          windowsHide: true
        });
        kbChild.unref();
      }
    } else if (fs.existsSync(fp)) {
      fs.unlinkSync(fp);
    }
  } catch (_) {}
}

function openTouchKeyboard() {
  if (process.platform !== 'win32') return;
  const tabTip = 'C:\\Program Files\\Common Files\\microsoft shared\\ink\\TabTip.exe';
  try {
    if (fs.existsSync(tabTip)) {
      spawn('cmd.exe', ['/c', 'start', '', tabTip], { detached: true, stdio: 'ignore', windowsHide: true }).unref();
      return;
    }
  } catch (_) {}
  try {
    spawn('osk.exe', [], { detached: true, stdio: 'ignore', windowsHide: true }).unref();
  } catch (_) {}
}

function adjustSystemVolume(action) {
  if (process.platform !== 'win32') return;
  const vkMap = { mute: '0xAD', down: '0xAE', up: '0xAF' };
  const vk = vkMap[action];
  if (!vk) return;
  const repeat = action === 'mute' ? 1 : 3;
  const press = `[ZxVol]::keybd_event(${vk},0,0,[UIntPtr]::Zero);[ZxVol]::keybd_event(${vk},0,2,[UIntPtr]::Zero);`;
  const cmd = `Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class ZxVol { [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo); }'; ${press.repeat(repeat)}`;
  try {
    execFile('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', cmd], { windowsHide: true }, () => {});
  } catch (_) {}
}

module.exports = {
  lockStatePath,
  setWindowsTaskbarHidden,
  pausePlayingMediaWindows,
  turnOffMonitor,
  setLockGuardianState,
  syncLockWatchdogState: setLockGuardianState,
  openTouchKeyboard,
  adjustSystemVolume,
};
