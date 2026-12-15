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
      backgroundColor: '#e8f4fd',
      webPreferences: { contextIsolation: true, nodeIntegration: false }
    });
    updateShieldWin.setAlwaysOnTop(true, 'screen-saver');
    const verTxt = targetVer ? ('V' + String(targetVer).replace(/[^0-9a-zA-Z._-]/g, '')) : '';
    const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      html,body{margin:0;height:100%;display:flex;align-items:center;justify-content:center;background:linear-gradient(145deg,#e0f2fe 0%,#ecfdf5 52%,#fef9c3 100%);color:#0f172a;font-family:"PingFang SC","Microsoft YaHei",sans-serif;user-select:none;text-align:center}
      .card{max-width:560px;width:90%;padding:44px 42px;border-radius:34px;background:rgba(255,255,255,.92);border:2px solid #fff;box-shadow:0 28px 64px rgba(14,165,233,.22)}
      .mascot{font-size:66px;line-height:1.1;margin-bottom:10px;display:inline-block;animation:fl 2.2s ease-in-out infinite}
      @keyframes fl{0%,100%{transform:translateY(0)}50%{transform:translateY(-9px)}}
      .bar{height:12px;border-radius:999px;background:#e2e8f0;overflow:hidden;margin:20px auto 14px;max-width:380px}
      .bar-in{height:100%;width:45%;border-radius:999px;background:linear-gradient(90deg,#38bdf8,#6366f1,#f59e0b);animation:mv 1.4s ease-in-out infinite}
      @keyframes mv{0%{transform:translateX(-110%)}100%{transform:translateX(260%)}}
    </style></head><body><div class="card"><div class="mascot">🚀🐾</div><h2 style="margin:0 0 10px;font-size:26px;font-weight:900;color:#1e3a8a">知序 AI 正在升级新本领 ${verTxt}</h2><p style="margin:0;font-size:15px;color:#475569;line-height:1.85;font-weight:600">新魔法正在安全安装中，升级完成后会自动回到学习页面<br>趁现在伸个懒腰、远眺窗外 10 秒保护眼睛吧！</p><div class="bar"><div class="bar-in"></div></div><div style="font-size:12.5px;color:#0284c7;font-weight:800">★ 全屏护眼更新守护中 · 请稍候片刻 ★</div></div></body></html>`;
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
      '$f.BackColor = [System.Drawing.Color]::FromArgb(232, 244, 253)',
      '$f.Add_FormClosing({ param($s,$e) if (-not $script:allowClose) { $e.Cancel = $true } })',
      '$card = New-Object System.Windows.Forms.Panel',
      '$card.Width = 700; $card.Height = 340; $card.BackColor = [System.Drawing.Color]::White',
      '$accent = New-Object System.Windows.Forms.Panel',
      '$accent.Dock = "Top"; $accent.Height = 10; $accent.BackColor = [System.Drawing.Color]::FromArgb(56, 189, 248)',
      '$card.Controls.Add($accent)',
      '$title = New-Object System.Windows.Forms.Label',
      '$title.Width = 660; $title.Height = 56; $title.Left = 20; $title.Top = 42; $title.TextAlign = "MiddleCenter"',
      '$title.ForeColor = [System.Drawing.Color]::FromArgb(30, 58, 138)',
      '$title.Font = New-Object System.Drawing.Font("Microsoft YaHei", 22, [System.Drawing.FontStyle]::Bold)',
      '$title.Text = "知序 AI 正在升级新本领 " + $(if($ver){"V"+$ver}else{""})',
      '$card.Controls.Add($title)',
      '$sub = New-Object System.Windows.Forms.Label',
      '$sub.Width = 640; $sub.Height = 96; $sub.Left = 30; $sub.Top = 108; $sub.TextAlign = "MiddleCenter"',
      '$sub.ForeColor = [System.Drawing.Color]::FromArgb(71, 85, 105)',
      '$sub.Font = New-Object System.Drawing.Font("Microsoft YaHei", 13.5, [System.Drawing.FontStyle]::Regular)',
      '$sub.Text = "新功能正在安全安装中，升级完成后会自动回到学习页面`r`n趁现在伸个懒腰、远眺窗外 10 秒保护眼睛吧！"',
      '$card.Controls.Add($sub)',
      '$pb = New-Object System.Windows.Forms.ProgressBar',
      '$pb.Style = "Marquee"; $pb.MarqueeAnimationSpeed = 28; $pb.Width = 440; $pb.Height = 18; $pb.Left = 130; $pb.Top = 224',
      '$card.Controls.Add($pb)',
      '$tip = New-Object System.Windows.Forms.Label',
      '$tip.Width = 640; $tip.Height = 36; $tip.Left = 30; $tip.Top = 266; $tip.TextAlign = "MiddleCenter"',
      '$tip.ForeColor = [System.Drawing.Color]::FromArgb(2, 132, 199)',
      '$tip.Font = New-Object System.Drawing.Font("Microsoft YaHei", 11.5, [System.Drawing.FontStyle]::Bold)',
      '$tip.Text = "★ 全屏护眼更新守护中 · 安装完成自动恢复，请稍候片刻 ★"',
      '$card.Controls.Add($tip)',
      '$f.Controls.Add($card)',
      '$f.Add_Layout({ $card.Left = [Math]::Max(0, ($f.ClientSize.Width - $card.Width) / 2); $card.Top = [Math]::Max(0, ($f.ClientSize.Height - $card.Height) / 2) })',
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
    // 使用 Windows GUI 子系统 wscript.exe（窗口模式 0）彻底杜绝任何黑框 CMD 窗口闪烁！
    const vbsLines = [
      'Set sh = CreateObject("WScript.Shell")',
      `sh.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -STA -File """ & "${psFile.replace(/"/g, '""')}" & """", 0, False`
    ];
    const vbsFile = path.join(os.tmpdir(), 'zhixu_upd_launch.vbs');
    fs.writeFileSync(vbsFile, vbsLines.join('\r\n'), 'utf8');
    const shield = spawn('wscript.exe', ['//Nologo', vbsFile], {
      detached: true, stdio: 'ignore', windowsHide: true
    });
    shield.unref();
  } catch (_) {}
}

module.exports = { showImmediateUpdateShieldWin, launchUpdateProtectionShield };
