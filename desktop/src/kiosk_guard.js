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
    const os = require('os');
    const swCmd = hidden ? 0 : 5; // SW_HIDE = 0, SW_SHOW = 5
    const enVal = hidden ? '$false' : '$true';
    const swpFlags = hidden ? '0x0080 -bor 0x0010 -bor 0x0001 -bor 0x0002' : '0x0040 -bor 0x0001 -bor 0x0002';
    const tbScriptPath = path.join(os.tmpdir(), hidden ? 'zhixu_tb_hide.ps1' : 'zhixu_tb_show.ps1');
    const psLines = [
      'Add-Type -TypeDefinition @"',
      'using System; using System.Runtime.InteropServices;',
      'public class ZxTb {',
      '  [DllImport("user32.dll")] public static extern IntPtr FindWindow(string c, string n);',
      '  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);',
      '  [DllImport("user32.dll")] public static extern bool EnableWindow(IntPtr h, bool en);',
      '  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr hAfter, int x, int y, int cx, int cy, uint flags);',
      '}',
      '"@',
      'foreach ($cls in @("Shell_TrayWnd","Shell_SecondaryTrayWnd","NotifyIconOverflowWindow","Shell_InputSwitchTopLevelWindow")) {',
      '  $h = [ZxTb]::FindWindow($cls, $null)',
      '  if ($h -ne [IntPtr]::Zero) {',
      `    [ZxTb]::EnableWindow($h, ${enVal}) | Out-Null`,
      `    [ZxTb]::ShowWindow($h, ${swCmd}) | Out-Null`,
      `    [ZxTb]::SetWindowPos($h, [IntPtr](${hidden ? 1 : -1}), 0, 0, 0, 0, (${swpFlags})) | Out-Null`,
      '  }',
      '}'
    ].join('\r\n');
    fs.writeFileSync(tbScriptPath, psLines, 'utf8');
    const child = spawn('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', tbScriptPath], {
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
    const os = require('os');
    const monPsPath = path.join(os.tmpdir(), 'zhixu_mon_off.ps1');
    const code = [
      'Add-Type -TypeDefinition @"',
      'using System; using System.Runtime.InteropServices;',
      'public class ZxMon {',
      '  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);',
      '}',
      '"@',
      '[ZxMon]::SendMessage([IntPtr]0xFFFF, 0x0112, [IntPtr]0xF170, [IntPtr]2) | Out-Null'
    ].join('\r\n');
    fs.writeFileSync(monPsPath, code, 'utf8');
    spawn('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', monPsPath], {
      detached: true, stdio: 'ignore', windowsHide: true
    }).unref();
  } catch (_) {}
}

function setUserSwitchLogoffBlocked(blocked) {
  if (process.platform !== 'win32') return;
  try {
    const os = require('os');
    const val = blocked ? 1 : 0;
    const polPsPath = path.join(os.tmpdir(), blocked ? 'zhixu_pol_block.ps1' : 'zhixu_pol_restore.ps1');
    const code = [
      'Add-Type -TypeDefinition @"',
      'using System; using System.Runtime.InteropServices;',
      'public class ZxPolNotify {',
      '  [DllImport("user32.dll", SetLastError=true, CharSet=CharSet.Auto)]',
      '  public static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint Msg, UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out UIntPtr lpdwResult);',
      '}',
      '"@',
      '$exp = "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer"',
      '$sys = "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\System"',
      '$lmSys = "HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\System"',
      'if (-not (Test-Path $exp)) { New-Item -Path $exp -Force | Out-Null }',
      'if (-not (Test-Path $sys)) { New-Item -Path $sys -Force | Out-Null }',
      `Set-ItemProperty -Path $exp -Name "NoLogoff" -Type DWord -Value ${val} -Force -ErrorAction SilentlyContinue`,
      `Set-ItemProperty -Path $exp -Name "StartMenuLogOff" -Type DWord -Value ${val} -Force -ErrorAction SilentlyContinue`,
      `Set-ItemProperty -Path $exp -Name "HideFastUserSwitching" -Type DWord -Value ${val} -Force -ErrorAction SilentlyContinue`,
      `Set-ItemProperty -Path $sys -Name "DisableLockWorkstation" -Type DWord -Value ${val} -Force -ErrorAction SilentlyContinue`,
      `Set-ItemProperty -Path $sys -Name "DisableChangePassword" -Type DWord -Value ${val} -Force -ErrorAction SilentlyContinue`,
      `try { if (Test-Path $lmSys) { Set-ItemProperty -Path $lmSys -Name "HideFastUserSwitching" -Type DWord -Value ${val} -Force -ErrorAction SilentlyContinue } } catch {}`,
      '[UIntPtr]$res = [UIntPtr]::Zero',
      '[ZxPolNotify]::SendMessageTimeout([IntPtr]0xFFFF, 0x001A, [UIntPtr]::Zero, "Policy", 2, 1500, [ref]$res) | Out-Null'
    ].join('\r\n');
    fs.writeFileSync(polPsPath, code, 'utf8');
    spawn('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', polPsPath], {
      detached: true, stdio: 'ignore', windowsHide: true
    }).unref();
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
        const os = require('os');
        const exe = process.execPath.replace(/'/g, "''");
        const stateFile = fp.replace(/'/g, "''");
        const guardScriptPath = path.join(os.tmpdir(), 'zhixu_kiosk_guard.ps1');
        const kbScriptPath = path.join(os.tmpdir(), 'zhixu_kb_hook.ps1');

        // 1. 任务栏隐藏 + 置顶防切窗守护脚本（写入独立 .ps1 通过 -File 执行，彻底杜绝 -Command 引号转义崩溃！）
        const guardPs = [
          'Add-Type -TypeDefinition @"',
          'using System; using System.Text; using System.Runtime.InteropServices;',
          'public class ZxG {',
          '  [DllImport("user32.dll")] public static extern IntPtr FindWindow(string c, string n);',
          '  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();',
          '  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);',
          '  [DllImport("user32.dll")] public static extern int GetClassName(IntPtr h, StringBuilder sb, int max);',
          '  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);',
          '  [DllImport("user32.dll")] public static extern bool EnableWindow(IntPtr h, bool en);',
          '  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);',
          '  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr hAfter, int x, int y, int cx, int cy, uint flags);',
          '  [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);',
          '}',
          '"@',
          `$sf='${stateFile}'`,
          `$exe='${exe}'`,
          'while (Test-Path $sf) {',
          '  try { $st = Get-Content $sf -Raw | ConvertFrom-Json } catch { break }',
          '  if (-not $st.locked) { break }',
          '  Stop-Process -Name Taskmgr -Force -ErrorAction SilentlyContinue',
          '  foreach ($cls in @("Shell_TrayWnd","Shell_SecondaryTrayWnd","NotifyIconOverflowWindow","Shell_InputSwitchTopLevelWindow")) {',
          '    $h = [ZxG]::FindWindow($cls, $null)',
          '    if ($h -ne [IntPtr]::Zero) { [ZxG]::EnableWindow($h, $false) | Out-Null; [ZxG]::ShowWindow($h, 0) | Out-Null; [ZxG]::SetWindowPos($h, [IntPtr]1, 0, 0, 0, 0, (0x0080 -bor 0x0010 -bor 0x0001 -bor 0x0002)) | Out-Null }',
          '  }',
          '  $fg = [ZxG]::GetForegroundWindow()',
          '  if ($fg -ne [IntPtr]::Zero) {',
          '    [uint32]$fpid = 0; [ZxG]::GetWindowThreadProcessId($fg, [ref]$fpid) | Out-Null',
          '    if ($fpid -ne [uint32]$st.pid) {',
          '      $fproc = Get-Process -Id $fpid -ErrorAction SilentlyContinue',
          '      $fpn = if ($fproc) { $fproc.ProcessName.ToLower() } else { "" }',
          '      $sb = New-Object System.Text.StringBuilder 128; [ZxG]::GetClassName($fg, $sb, 128) | Out-Null; $fcls = $sb.ToString()',
          '      if ($fpn -in @("startmenuexperiencehost","shellexperiencehost","searchhost","searchapp","explorer") -or $fcls -in @("MultitaskingViewFrame","Windows.UI.Core.CoreWindow","TaskListThumbnailWnd","LauncherTipWnd","XamlExplorerHostIslandWindow")) {',
          '        [ZxG]::ShowWindow($fg, 0) | Out-Null',
          '        [ZxG]::keybd_event(0x1B,0,0,[UIntPtr]::Zero); [ZxG]::keybd_event(0x1B,0,2,[UIntPtr]::Zero)',
          '      }',
          '      $lp = Get-Process -Id $st.pid -ErrorAction SilentlyContinue',
          '      if ($lp -and $lp.MainWindowHandle -ne 0) {',
          '        [ZxG]::SetWindowPos($lp.MainWindowHandle, [IntPtr](-1), 0, 0, 0, 0, 0x0001 -bor 0x0002 -bor 0x0040) | Out-Null',
          '        [ZxG]::SetForegroundWindow($lp.MainWindowHandle) | Out-Null',
          '      }',
          '    }',
          '  }',
          '  $alive = Get-Process -Id $st.pid -ErrorAction SilentlyContinue',
          '  if (-not $alive) { Start-Process -FilePath $exe -ArgumentList "--reenter-lock"; break }',
          '  Start-Sleep -Milliseconds 250',
          '}'
        ].join('\r\n');
        fs.writeFileSync(guardScriptPath, guardPs, 'utf8');
        const child = spawn('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', guardScriptPath], {
          detached: true, stdio: 'ignore', windowsHide: true
        });
        child.unref();

        // 2. 底层 Win32 全局键盘钩子（WH_KEYBOARD_LL）：通过独立 -File .ps1 运行，真正在内核层拦截 Alt+Tab / Alt+Esc / Alt+F4 / Win键 / Ctrl+Esc / F11 / F12！
        const kbPs = [
          'Add-Type -AssemblyName System.Windows.Forms',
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
          '      bool alt = (info.flags & 0x20) != 0 || (GetAsyncKeyState(0x12) & 0x8000) != 0 || (GetAsyncKeyState(0xA4) & 0x8000) != 0 || (GetAsyncKeyState(0xA5) & 0x8000) != 0;',
          '      bool ctrl = (GetAsyncKeyState(0x11) & 0x8000) != 0 || (GetAsyncKeyState(0xA2) & 0x8000) != 0 || (GetAsyncKeyState(0xA3) & 0x8000) != 0;',
          '      if (vk == 0x5B || vk == 0x5C || vk == 0x5D || vk == 0x7A || vk == 0x7B) return (IntPtr)1;',
          '      if (alt && (vk == 0x09 || vk == 0x1B || vk == 0x73 || vk == 0x20)) return (IntPtr)1;',
          '      if (ctrl && vk == 0x1B) return (IntPtr)1;',
          '    }',
          '    return CallNextHookEx(_hookID, nCode, wParam, lParam);',
          '  }',
          '}',
          '"@',
          `$sf='${stateFile}'`,
          '[ZxKbHook]::Start()',
          '$tm = New-Object System.Windows.Forms.Timer; $tm.Interval = 400',
          '$tm.Add_Tick({ if (-not (Test-Path $sf)) { $tm.Stop(); [ZxKbHook]::Stop(); [System.Windows.Forms.Application]::ExitThread() } })',
          '$tm.Start(); [System.Windows.Forms.Application]::Run()'
        ].join('\r\n');
        fs.writeFileSync(kbScriptPath, kbPs, 'utf8');
        const kbChild = spawn('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-STA', '-File', kbScriptPath], {
          detached: true, stdio: 'ignore', windowsHide: true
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

let _volScriptWritten = false;
function _ensureCoreAudioPs() {
  const os = require('os');
  const p = path.join(os.tmpdir(), 'zhixu_core_vol.ps1');
  if (_volScriptWritten && fs.existsSync(p)) return p;
  const code = [
    'param([double]$Level = -1, [int]$Mute = -1)',
    'Add-Type -TypeDefinition @"',
    'using System; using System.Runtime.InteropServices;',
    '[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]',
    'interface IAudioEndpointVolume {',
    '  int _0(); int _1(); int _2(); int _3();',
    '  int SetMasterVolumeLevelScalar(float fLevel, Guid pguidEventContext);',
    '  int _5(); int GetMasterVolumeLevelScalar(out float pfLevel);',
    '  int _7(); int _8(); int _9(); int _10();',
    '  int SetMute([MarshalAs(UnmanagedType.Bool)] bool bMute, Guid pguidEventContext);',
    '  int GetMute(out bool pbMute);',
    '}',
    '[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]',
    'interface IMMDevice { int Activate(ref Guid iid, int dwClsCtx, IntPtr pActivationParams, [MarshalAs(UnmanagedType.IUnknown)] out object ppInterface); }',
    '[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]',
    'interface IMMDeviceEnumerator { int _0(); int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice ppDevice); }',
    '[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator {}',
    'public class ZxCoreVol {',
    '  public static void Apply(double lvl, int mute) {',
    '    var en = (IMMDeviceEnumerator)(new MMDeviceEnumerator());',
    '    IMMDevice dev; en.GetDefaultAudioEndpoint(0, 1, out dev);',
    '    Guid iid = typeof(IAudioEndpointVolume).GUID; object o; dev.Activate(ref iid, 23, IntPtr.Zero, out o);',
    '    var ep = (IAudioEndpointVolume)o;',
    '    if (lvl >= 0 && lvl <= 1) ep.SetMasterVolumeLevelScalar((float)lvl, Guid.Empty);',
    '    if (mute == 0 || mute == 1) ep.SetMute(mute == 1, Guid.Empty);',
    '  }',
    '}',
    '"@',
    '[ZxCoreVol]::Apply($Level, $Mute)'
  ].join('\r\n');
  fs.writeFileSync(p, code, 'utf8');
  _volScriptWritten = true;
  return p;
}

function setSystemVolumeExact(percent, muted) {
  if (process.platform !== 'win32') return;
  try {
    const psFile = _ensureCoreAudioPs();
    const args = ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', psFile];
    if (typeof percent === 'number' && Number.isFinite(percent)) {
      const scalar = Math.max(0, Math.min(1, percent / 100)).toFixed(2);
      args.push('-Level', scalar);
    }
    if (typeof muted === 'boolean') {
      args.push('-Mute', muted ? '1' : '0');
    }
    execFile('powershell.exe', args, { windowsHide: true }, () => {});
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
  setUserSwitchLogoffBlocked,
  setLockGuardianState,
  syncLockWatchdogState: setLockGuardianState,
  openTouchKeyboard,
  adjustSystemVolume,
  setSystemVolumeExact,
};
