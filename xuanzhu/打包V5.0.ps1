# -*- coding: utf-8 -*-
# 很玄很灵的小挂件（xuanzhu）V1.0 · GitHub Releases 一键发布包脚本
# 默认只生成「发布包」到项目文件夹的上一级（E:\Ai相关\很玄很灵的小挂件_发布\V1.0），
# 不会覆盖正在使用的 E:\Ai相关\很玄很灵的小挂件\很玄很灵的小挂件.exe，也不会改配置，也不会关闭正在运行的程序。
#
# 用法（PowerShell 7 / pwsh）：
#   pwsh -NoProfile -ExecutionPolicy Bypass -File xuanzhu\打包V5.0.ps1
#   pwsh -NoProfile -ExecutionPolicy Bypass -File xuanzhu\打包V5.0.ps1 -Repo "你的GitHub用户名/仓库名"
# 可选参数：
#   -Repo      GitHub 用户名/仓库名（默认 Fiy414/xuanzhu，会写进 update.json）
#   -OutRoot   发布包根目录（默认：项目文件夹上一级\很玄很灵的小挂件_发布）
#   -Version   版本号（默认自动读取 xuanzhu.py 里的 VERSION）
#   -Notes     本次更新说明（不填则从 版本记录.md 对应版本段落提取）
#
# 生成文件：
#   xuanzhu-V版本-win64.exe（Release 附件用 ASCII 名称，避免 GitHub 规范化中文文件名）、
#   update.json、SHA256.txt、更新说明.md、使用说明.md、版本记录.md、GitHub发布步骤.md

[CmdletBinding()]
param(
    [string]$Repo = "Fiy414/xuanzhu",
    [string]$OutRoot = "",
    [string]$Version = "",
    [string]$Notes = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = "C:\Users\FengF\AppData\Local\Programs\Python\Python311\python.exe"
$assets = Join-Path $root "xuanzhu\assets"
$srcPy = Join-Path $root "xuanzhu\xuanzhu.py"

if (-not (Test-Path -LiteralPath $srcPy)) { throw "找不到源码：$srcPy" }
if (-not (Test-Path -LiteralPath $assets)) { throw "找不到 assets 目录：$assets" }

$srcText = Get-Content -LiteralPath $srcPy -Raw -Encoding UTF8
if (-not $Version) {
    $m = [regex]::Match($srcText, '(?m)^VERSION\s*=\s*"([^"]+)"')
    if ($m.Success) { $Version = $m.Groups[1].Value } else { throw "无法从 xuanzhu.py 读取 VERSION" }
}
$assetName = "xuanzhu-V$Version-win64.exe"
if (-not $Repo) { $Repo = "Fiy414/xuanzhu" }

if ($Repo) {
    if ($Repo -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$') {
        throw "Repo 格式应为「GitHub 用户名/仓库名」，例如 yourname/xuanzhu"
    }
}

if (-not $OutRoot) { $OutRoot = Join-Path (Split-Path -Parent $root) "很玄很灵的小挂件_发布" }
$releaseDir = Join-Path $OutRoot ("V" + $Version)
New-Item -ItemType Directory -Path $releaseDir -Force | Out-Null

$tmpRoot = Join-Path $env:TEMP ("xuanzhuRelease_" + [guid]::NewGuid().ToString("N"))
$tmpDist = Join-Path $tmpRoot "dist"
$tmpWork = Join-Path $tmpRoot "work"
$tmpSpec = Join-Path $tmpRoot "spec"
New-Item -ItemType Directory -Path $tmpRoot, $tmpDist, $tmpWork, $tmpSpec -Force | Out-Null

try {
    # 1) 收集 PyInstaller 需要打包的 assets
    $dataFiles = @("icon.png", "icon.ico", "guanyu_cutout.webp", "sfx_guanyu_show.wav",
        "ritual_hands.png", "ritual_censer.png", "sfx_incense_ritual.wav",
        "sfx_lot_shake.wav", "sfx_lot_pick.wav", "sfx_lot_reveal.wav",
        "LICENSE.txt", "NOTICE.txt")
    foreach ($i in 1..10) {
        $dataFiles += (Get-ChildItem -LiteralPath $assets -Filter ("guanyu_{0:00}_*.webp" -f $i) | Select-Object -First 1).Name
    }
    foreach ($i in 1..10) {
        $dataFiles += (Get-ChildItem -LiteralPath $assets -Filter ("sfx_guanyu_{0:00}_*.wav" -f $i) | Select-Object -First 1).Name
    }
    # 01《金龙破云》用 anim01_frames 逐帧 WebP；anim_01_jinlong.png 是旧回退图，不再打进包里（省 3.4MB）
    foreach ($i in 2..10) {
        $dataFiles += (Get-ChildItem -LiteralPath $assets -Filter ("anim_{0:00}_*.png" -f $i) | Select-Object -First 1).Name
    }
    foreach ($i in 1..10) {
        $dataFiles += ("guanyu_wall_{0:00}.jpg" -f $i)
    }
    $dataFiles = $dataFiles | Where-Object { $_ -and (Test-Path -LiteralPath (Join-Path $assets $_)) }

    $argsList = @(
        "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
        "--name", "很玄很灵的小挂件", "--icon", (Join-Path $assets "icon.ico"),
        "--hidden-import", "pystray._win32", "--collect-submodules", "pystray",
        "--exclude-module", "numpy"
    )
    foreach ($f in $dataFiles) {
        $argsList += "--add-data"
        $argsList += ("{0};assets" -f (Join-Path $assets $f))
    }
    $anim01Frames = Join-Path $assets "anim01_frames"
    if (Test-Path -LiteralPath $anim01Frames) {
        $argsList += "--add-data"
        $argsList += ("{0};assets\anim01_frames" -f $anim01Frames)
    }
    $argsList += @(
        "--distpath", $tmpDist,
        "--workpath", (Join-Path $tmpWork "pyi"),
        "--specpath", $tmpSpec,
        $srcPy
    )
    & $py @argsList
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败，退出码 $LASTEXITCODE" }

    $builtExe = Join-Path $tmpDist "很玄很灵的小挂件.exe"
    if (-not (Test-Path -LiteralPath $builtExe)) { throw "PyInstaller 未生成 exe：$builtExe" }

    # 2) 复制 exe 到发布目录（只写发布目录，不碰项目根目录里正在用的 exe）
    $outExe = Join-Path $releaseDir $assetName
    Copy-Item -LiteralPath $builtExe -Destination $outExe -Force
    $exeItem = Get-Item -LiteralPath $outExe
    $sha = (Get-FileHash -LiteralPath $outExe -Algorithm SHA256).Hash.ToLowerInvariant()

    # 3) 更新说明：优先用 -Notes；否则从 版本记录.md 提取当前版本段落
    if (-not $Notes) {
        $changelog = Join-Path $root "版本记录.md"
        if (Test-Path -LiteralPath $changelog) {
            $lines = Get-Content -LiteralPath $changelog -Encoding UTF8
            $collect = $false
            $buf = New-Object System.Collections.Generic.List[string]
            foreach ($line in $lines) {
                if ($line -match ('^##\s+V' + [regex]::Escape($Version) + '(\s|（|\()')) {
                    $collect = $true
                    continue
                }
                if ($collect) {
                    if ($line -match '^##\s+') { break }
                    $buf.Add($line)
                }
            }
            $Notes = (($buf -join "`n").Trim())
        }
    }
    if (-not $Notes) { $Notes = "很玄很灵的小挂件 V$Version 更新" }
    $notesPath = Join-Path $releaseDir "更新说明.md"
    Set-Content -LiteralPath $notesPath -Encoding UTF8 -Value @("# 很玄很灵的小挂件 V$Version 更新说明", "", $Notes)

    # 4) update.json（程序启动检查更新时读取它；sha256 下载后强制校验）
    $escapedAsset = [uri]::EscapeDataString($assetName)
    $downloadUrl = ""
    if ($Repo) { $downloadUrl = "https://github.com/$Repo/releases/latest/download/$escapedAsset" }
    $manifest = [ordered]@{
        version      = $Version
        url          = $downloadUrl
        asset        = $assetName
        sha256       = $sha
        size         = $exeItem.Length
        notes        = $Notes
        published_at = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    }
    $manifestPath = Join-Path $releaseDir "update.json"
    $manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $manifestPath -Encoding UTF8

    # 5) 人类可读的 SHA256 校验文件
    Set-Content -LiteralPath (Join-Path $releaseDir "SHA256.txt") -Encoding UTF8 -Value @(
        "SHA256($assetName) = $sha",
        "SizeBytes = $($exeItem.Length)",
        "Version = V$Version",
        "GeneratedAt = $((Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))"
    )

    # 6) 附带说明文档 + GitHub 上传步骤
    foreach ($doc in @("使用说明.md", "版本记录.md", "README.md", "LICENSE", "NOTICE")) {
        $p = Join-Path $root $doc
        if (Test-Path -LiteralPath $p) { Copy-Item -LiteralPath $p -Destination (Join-Path $releaseDir $doc) -Force }
    }
    $previewDir = Join-Path $root "效果图"
    if (Test-Path -LiteralPath $previewDir) {
        $destPreview = Join-Path $releaseDir "效果图"
        New-Item -ItemType Directory -Path $destPreview -Force | Out-Null
        # 瘦身：只带 README 实际展示的当前版本与上一正式版效果图，旧迭代/待确认素材不进发布包
        foreach ($sub in @("V2.0", "V$Version")) {
            $srcSub = Join-Path $previewDir $sub
            if (Test-Path -LiteralPath $srcSub) {
                Copy-Item -LiteralPath $srcSub -Destination (Join-Path $destPreview $sub) -Recurse -Force
            }
        }
    }
    $repoHint = if ($Repo) { $Repo } else { "你的GitHub用户名/仓库名" }
    $steps = @"
# 上传到 GitHub Releases 的步骤（V$Version）

发布包目录：``$releaseDir``
里面已经准备好：``$assetName``、``update.json``、``SHA256.txt``、``更新说明.md``、``使用说明.md``、``版本记录.md``、``README.md``、``LICENSE``、``NOTICE`` 与 ``效果图`` 文件夹。

## 一、创建仓库（只需一次）
1. 登录 GitHub，右上角 + → **New repository**。
2. Repository name 填 ``xuanzhu``；Visibility 选 **Public**（公开仓库免费）。
3. 勾选 **Add a README file**（可选），点 **Create repository**。
4. 程序里「设置 → 关于」的「GitHub 更新仓库」已默认填好 ``$repoHint``，点「检查更新」即可；改成自己的仓库时同步改这里或重新打包传 ``-Repo``。

## 二、上传源码（第一次或以后有改动时）
把项目里的源码和素材推到仓库根目录，**不要上传 ``很玄很灵的小挂件.exe``、``xuanzhu\build``、``xuanzhu\dist`` 和本发布目录**。
常用方式：
- 网页方式：仓库页 → **Add file → Upload files**，把 ``xuanzhu\xuanzhu.py``、``xuanzhu\打包V5.0.ps1``、``xuanzhu\assets``、``霸气关公``、``使用说明.md``、``版本记录.md``、``LICENSE`` 等拖进去（注意单个文件不能超过 100MB）。
- 命令行方式（在项目文件夹打开 PowerShell）：
  ``git init``
  ``git add .``
  ``git commit -m "release V$Version"``
  ``git branch -M main``
  ``git remote add origin https://github.com/<用户名>/<仓库名>.git``
  ``git push -u origin main``
  （建议先在项目根目录加一个 ``.gitignore``，排除 ``很玄很灵的小挂件.exe``、``xuanzhu/build/``、``xuanzhu/dist/``、``悬浮挂件_发布/``）

## 三、上传 Release 发布包（更新检查会读它）
1. 打开仓库右侧 **Releases → Create a new release**。
2. **Choose a tag**：填 ``v$Version``，选择 **Create new tag on publish**。
3. Release title：填 ``很玄很灵的小挂件 V$Version``。
4. Release notes：把 ``更新说明.md`` 里内容粘进去（或自己写）。
5. **Attach binaries**：把发布包目录里的 ``$assetName``、``update.json``、``SHA256.txt``、``更新说明.md`` 等文件拖进去（Release 附件名用 ASCII，避免 GitHub 把中文名改坏）。
6. 点 **Publish release**。

发布后，最新版本固定下载地址：
- ``https://github.com/$repoHint/releases/latest/download/update.json``
- ``https://github.com/$repoHint/releases/latest/download/$escapedAsset``

程序里点「检查更新」会读取 ``update.json``，发现版本更高就提示；确认一次后自动下载、校验 SHA256、替换 exe 并重新打开，无需再确认。

> 默认仓库为 ``Fiy414/xuanzhu``；如果发布到其他仓库，重新打包时传 ``-Repo "GitHub用户名/仓库名"`` 即可写进 ``update.json``。
"@
    Set-Content -LiteralPath (Join-Path $releaseDir "GitHub发布步骤.md") -Encoding UTF8 -Value $steps

    Write-Host ""
    Write-Host "========== GitHub Releases 发布包已生成 ==========" -ForegroundColor Green
    Write-Host "发布目录：$releaseDir"
    Write-Host "版本：V$Version    SHA256：$sha"
    Get-ChildItem -LiteralPath $releaseDir -File | Select-Object Name, @{n = "MB"; e = { [math]::Round($_.Length / 1MB, 2) } } | Format-Table -AutoSize
    Write-Host "注意：未修改项目根目录的 很玄很灵的小挂件.exe、未修改配置、未关闭正在运行的程序。" -ForegroundColor Yellow
}
finally {
    try { Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue } catch {}
}
