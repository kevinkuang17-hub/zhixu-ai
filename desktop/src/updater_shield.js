'use strict';
const { BrowserWindow } = require('electron');
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

let updateShieldWin = null;
function showImmediateUpdateShieldWin(targetVer, setWindowsTaskbarHidden) {
  try {
    if (updateShieldWin && !updateShieldWin.isDestroyed()) return;
    if (typeof setWindowsTaskbarHidden === 'function') setWindowsTaskbarHidden(true);
    updateShieldWin = new BrowserWindow({
      fullscreen: true, kiosk: true, alwaysOnTop: true, frame: false,
      closable: false, minimizable: false, maximizable: false, skipTaskbar: true,
      backgroundColor: '#0f172a',
      webPreferences: { contextIsolation: true, nodeIntegration: false }
    });
    updateShieldWin.setAlwaysOnTop(true, 'screen-saver');
    const verTxt = targetVer ? ('V' + String(targetVer).replace(/[^0-9a-zA-Z._-]/g, '')) : '';
    const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      html,body{margin:0;height:100%;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle at 30% 20%,#1e3a8a,#0f172a 70%);color:#fff;font-family:"Microsoft YaHei",sans-serif;user-select:none;text-align:center}
      .card{max-width:560px;padding:42px 48px;border-radius:30px;background:rgba(15,23,42,.72);border:2px solid rgba(56,189,248,.45);box-shadow:0 28px 70px rgba(0,0,0,.5)}
      .spin{width:54px;height:54px;border:5px solid rgba(56,189,248,.25);border-top-color:#38bdf8;border-radius:50%;margin:0 auto 20px;animation:sp 1s linear infinite}
      @keyframes sp{to{transform:rotate(360deg)}}
    </style></head><body><div class="card"><div class="spin"></div><h2 style="margin:0 0 12px;font-size:26px">🛡 知序 AI 正在安全升级 ${verTxt}</h2><p style="margin:0;font-size:15px;color:#cbd5e1;line-height:1.8">全屏更新保护屏已开启，升级期间禁止操作桌面与其它程序<br>安装完成后将自动重启软件并恢复原状态，请稍候…</p></div></body></html>`;
    updateShieldWin.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html));
  } catch (_) {}
}

function launchUpdateProtectionShield(targetVer, installerPath, wasLocked) {
  if (process.platform !== 'win32') return;
  try {
    const exePath = process.execPath.replace(/'/g, "''");
    const instEsc = String(installerPath || '').replace(/'/g, "''");
    const verEsc = String(targetVer || '').replace(/[^0-9a-zA-Z._-]/g, '');
    const launchArg = wasLocked ? '--reenter-lock' : '';
    const restoreTaskbarAfter = wasLocked ? '$false' : '$true';
    const psLines = [
      'Add-Type -AssemblyName System.Windows.Forms,System.Drawing',
      'Add-Type -TypeDefinition @"',
      'using System;',
      'using System.Runtime.InteropServices;',
      'public class ZxUpdSh {',
      '  [DllImport("user32.dll")] public static extern IntPtr FindWindow(string c, string n);',
      '  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);',
      '  [DllImport("user32.dll")] public static extern bool EnableWindow(IntPtr h, bool en);',
      '}',
      '"@',
      `$exe = '${exePath}'`,
      `$inst = '${instEsc}'`,
      `$ver = '${verEsc}'`,
      `$larg = '${launchArg}'`,
      `$restoreTb = ${restoreTaskbarAfter}`,
      '$f = New-Object System.Windows.Forms.Form',
      '$f.FormBorderStyle = "None"; $f.WindowState = "Maximized"; $f.TopMost = $true; $f.ShowInTaskbar = $false; $f.ControlBox = $false',
      '$f.BackColor = [System.Drawing.Color]::FromArgb(15, 23, 42)',
      '$f.Add_FormClosing({ param($s,$e) if (-not $script:allowClose) { $e.Cancel = $true } })',
      '$lbl = New-Object System.Windows.Forms.Label',
      '$lbl.Dock = "Fill"; $lbl.TextAlign = "MiddleCenter"; $lbl.ForeColor = [System.Drawing.Color]::White',
      '$lbl.Font = New-Object System.Drawing.Font("Microsoft YaHei", 22, [System.Drawing.FontStyle]::Bold)',
      '$lbl.Text = "知序 AI 正在安全升级中 " + $(if($ver){"V"+$ver}else{""}) + "`r`n`r`n🛡 全屏更新保护屏守护中 · 禁止操作桌面与其它程序`r`n升级完成后将自动重启程序并恢复原状态，请稍候…"',
      '$f.Controls.Add($lbl)',
      '$script:allowClose = $false; $script:phase = 0; $script:startTs = Get-Date; $script:lastLaunchTs = 0; $script:newAliveSince = 0; $script:instProc = $null',
      '$tm = New-Object System.Windows.Forms.Timer; $tm.Interval = 500',
      '$tm.Add_Tick({',
      '  $f.TopMost = $true; $f.Activate()',
      '  Stop-Process -Name Taskmgr -Force -ErrorAction SilentlyContinue',
      '  $h1 = [ZxUpdSh]::FindWindow("Shell_TrayWnd", $null)',
      '  if ($h1 -ne [IntPtr]::Zero) { [ZxUpdSh]::EnableWindow($h1, $false) | Out-Null; [ZxUpdSh]::ShowWindow($h1, 0) | Out-Null }',
      '  $elapsed = ((Get-Date) - $script:startTs).TotalSeconds',
      '  $appProcs = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "*知序*" -or $_.ProcessName -like "zhixu-ai*" })',
      '  # 阶段 0：等待旧版主程序完全退出（超 4 秒强清残留子进程，杜绝文件占用导致覆盖失败）',
      '  if ($script:phase -eq 0) {',
      '    if ($elapsed -ge 4 -and $appProcs.Count -gt 0) {',
      '      $appProcs | Stop-Process -Force -ErrorAction SilentlyContinue',
      '    }',
      '    if ($appProcs.Count -eq 0 -or $elapsed -ge 6) {',
      '      if ($inst -and (Test-Path $inst)) {',
      '        $instDir = Split-Path -Parent $exe',
      '        $nsisArg = if ($instDir -and (Test-Path $instDir)) { "/S /D=$instDir" } else { "/S" }',
      '        $script:instProc = Start-Process -FilePath $inst -ArgumentList $nsisArg -PassThru',
      '      }',
      '      $script:phase = 1; $script:p1Ts = $elapsed',
      '    }',
      '    return',
      '  }',
      '  # 阶段 1：等待静默安装包执行完毕',
      '  if ($script:phase -eq 1) {',
      '    $nsisRunning = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "*ZhixuAI-Setup*" -or $_.ProcessName -like "*ZhixuAI-AutoUpdate*" -or $_.ProcessName -like "*un_*" })',
      '    $instDone = ($script:instProc -ne $null -and $script:instProc.HasExited) -or ($script:instProc -eq $null -and $nsisRunning.Count -eq 0 -and ($elapsed - $script:p1Ts) -ge 8)',
      '    if ($instDone -or ($elapsed - $script:p1Ts) -ge 50) {',
      '      $script:phase = 2; $script:p2Ts = $elapsed',
      '    }',
      '    return',
      '  }',
      '  # 阶段 2：强制自动重启新版程序（必须确认是更新后新拉起的进程）再关闭保护屏',
      '  $newProcs = @($appProcs | Where-Object { try { $_.StartTime -gt $script:startTs } catch { $true } })',
      '  if ($newProcs.Count -eq 0 -and (($elapsed - $script:lastLaunchTs) -ge 2.5)) {',
      '    $script:lastLaunchTs = $elapsed',
      '    $cands = @($exe, (Join-Path $env:LOCALAPPDATA "Programs\\zhixu-ai-desktop\\知序 AI 电脑学习助手.exe"), "C:\\Program Files\\知序 AI 电脑学习助手\\知序 AI 电脑学习助手.exe")',
      '    foreach ($c in $cands) {',
      '      if ($c -and (Test-Path $c)) {',
      '        if ($larg) { Start-Process -FilePath $c -ArgumentList $larg } else { Start-Process -FilePath $c }',
      '        break',
      '      }',
      '    }',
      '  } elseif ($newProcs.Count -gt 0) {',
      '    if ($script:newAliveSince -eq 0) { $script:newAliveSince = $elapsed }',
      '    if (($elapsed - $script:newAliveSince) -ge 2.5) {',
      '      if ($restoreTb -and $h1 -ne [IntPtr]::Zero) { [ZxUpdSh]::EnableWindow($h1, $true) | Out-Null; [ZxUpdSh]::ShowWindow($h1, 5) | Out-Null }',
      '      $script:allowClose = $true; $tm.Stop(); $f.Close()',
      '    }',
      '  }',
      '  if ($elapsed -ge 95) {',
      '    if ($restoreTb -and $h1 -ne [IntPtr]::Zero) { [ZxUpdSh]::EnableWindow($h1, $true) | Out-Null; [ZxUpdSh]::ShowWindow($h1, 5) | Out-Null }',
      '    $script:allowClose = $true; $tm.Stop(); $f.Close()',
      '  }',
      '})',
      '$tm.Start(); [System.Windows.Forms.Application]::Run($f)'
    ];
    const psFile = path.join(os.tmpdir(), 'zhixu_upd_shield.ps1');
    fs.writeFileSync(psFile, '\uFEFF' + psLines.join('\r\n'), 'utf8');
    const shield = spawn('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-STA', '-File', psFile], {
      detached: true, stdio: 'ignore', windowsHide: true
    });
    shield.unref();

    // 零依赖纯 CMD 兜底升级器：即使本机杀软或组策略拦截 PowerShell，12 秒后若未见安装进程仍自动完成静默安装与重启！
    if (installerPath && fs.existsSync(installerPath)) {
      const exeName = path.basename(process.execPath);
      const instDir = path.dirname(process.execPath);
      const cmdLines = [
        '@echo off',
        'chcp 65001 >nul',
        'ping 127.0.0.1 -n 14 >nul',
        `tasklist /FI "IMAGENAME eq ZhixuAI-AutoUpdate*" 2>nul | find /I "ZhixuAI" >nul && exit /b 0`,
        `tasklist /FI "IMAGENAME eq ${exeName}" 2>nul | find /I "${exeName}" >nul && exit /b 0`,
        `taskkill /F /IM "${exeName}" >nul 2>&1`,
        `start /wait "" "${installerPath}" /S /D=${instDir}`,
        `ping 127.0.0.1 -n 3 >nul`,
        `if exist "${process.execPath}" start "" "${process.execPath}" ${launchArg}`,
        'exit /b 0'
      ];
      const cmdFile = path.join(os.tmpdir(), 'zhixu_upd_backup.cmd');
      fs.writeFileSync(cmdFile, cmdLines.join('\r\n'), 'utf8');
      const backup = spawn('cmd.exe', ['/c', cmdFile], { detached: true, stdio: 'ignore', windowsHide: true });
      backup.unref();
    }
  } catch (_) {}
}

module.exports = { showImmediateUpdateShieldWin, launchUpdateProtectionShield };
