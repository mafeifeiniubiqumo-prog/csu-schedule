# 一键发布到 GitHub（建仓库 + 推代码 + 建 Release + 上传 APK）
#
#   $env:GH_TOKEN="ghp_xxx"
#   powershell -ExecutionPolicy Bypass -File scripts\publish_github.ps1 -Owner 你的用户名 -Repo csu-schedule
#
# Token 需要 repo 权限（经典 PAT 勾 repo；fine-grained PAT 勾 Contents + Administration 写权限）。
# 可选：-Tag v1.1 -Apk release\zn-csu-debug.apk -Private
param(
  [Parameter(Mandatory = $true)][string]$Owner,
  [string]$Repo = "csu-schedule",
  [string]$Token = $env:GH_TOKEN,
  [string]$Tag = "v1.1",
  [string]$Apk = "release\zn-csu-debug.apk",
  [string]$Notes = "docs\release-notes-v1.1.md",
  [switch]$Private,
  [switch]$SkipRepoCreate
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Info($m) { Write-Host "[*] $m" -ForegroundColor Cyan }
function Ok($m) { Write-Host "[✓] $m" -ForegroundColor Green }
function Fail($m) { Write-Host "[✗] $m" -ForegroundColor Red; exit 1 }

if (-not $Token) { Fail "缺少 Token：先 `$env:GH_TOKEN=`"ghp_xxx`" 或传 -Token" }

$git = "C:\Program Files\Git\bin\git.exe"
if (-not (Test-Path $git)) { $git = "git" }

$headers = @{
  Authorization          = "Bearer $Token"
  Accept                 = "application/vnd.github+json"
  "X-GitHub-Api-Version" = "2022-11-28"
  "User-Agent"           = "zonenan-publish"
}

# ---------- 1. 检查 token ----------
Info "校验 Token…"
try {
  $me = Invoke-RestMethod -Uri "https://api.github.com/user" -Headers $headers -Method Get
  Ok "登录为 $($me.login)"
} catch { Fail "Token 无效：$($_.Exception.Message)" }

# ---------- 2. 建仓库 ----------
if (-not $SkipRepoCreate) {
  Info "检查仓库 $Owner/$Repo …"
  $exists = $true
  try { Invoke-RestMethod -Uri "https://api.github.com/repos/$Owner/$Repo" -Headers $headers -Method Get | Out-Null }
  catch { $exists = $false }

  if ($exists) {
    Ok "仓库已存在，跳过创建"
  } else {
    $body = @{
      name        = $Repo
      description = "中南大学课表 App：服务器模式 + 本机模式，WebView 同源抓取，无第三方外联"
      private     = [bool]$Private
      has_issues  = $true
      has_wiki    = $false
    } | ConvertTo-Json
    Invoke-RestMethod -Uri "https://api.github.com/user/repos" -Headers $headers -Method Post `
      -Body $body -ContentType "application/json" | Out-Null
    Ok "仓库已创建（$(if ($Private) {'私有'} else {'公开'})）"
  }
}

# ---------- 3. 提交 ----------
if (-not (Test-Path ".git")) { & $git init -b main | Out-Null }
& $git add -A
$pending = (& $git status --porcelain | Measure-Object).Count
if ($pending -gt 0) {
  & $git -c core.autocrlf=false commit -q -m "chore: 发布前同步"
  Ok "已提交 $pending 个变更"
} else {
  Ok "没有待提交变更"
}

# ---------- 4. 推送 ----------
Info "推送到 $Owner/$Repo …"
$clean = "https://github.com/$Owner/$Repo.git"
$auth = "https://x-access-token:$Token@github.com/$Owner/$Repo.git"
$remotes = & $git remote 2>$null
if ($remotes -contains "origin") { & $git remote remove origin 2>&1 | Out-Null }
& $git remote add origin $auth
& $git -c core.autocrlf=false push -u origin main --quiet
if ($LASTEXITCODE -ne 0) { & $git remote set-url origin $clean 2>&1 | Out-Null; Fail "推送失败" }
& $git remote set-url origin $clean          # 别把 token 留在配置里
Ok "代码已推送，remote 已改回无 token 地址"

# ---------- 5. Release + APK ----------
if (-not (Test-Path $Apk)) { Fail "找不到 APK: $Apk" }
$apkItem = Get-Item $Apk
Info "创建 Release $Tag 并上传 $($apkItem.Name)（$([math]::Round($apkItem.Length/1MB,2)) MB）…"

$releaseBody = if (Test-Path $Notes) { Get-Content $Notes -Raw } else { "Release $Tag" }
$rel = @{
  tag_name         = $Tag
  target_commitish = "main"
  name             = "中南课表 $Tag"
  body             = $releaseBody
  draft            = $false
  prerelease       = $false
} | ConvertTo-Json -Depth 3

$existing = $null
try { $existing = Invoke-RestMethod -Uri "https://api.github.com/repos/$Owner/$Repo/releases/tags/$Tag" -Headers $headers } catch {}

if ($existing) {
  Ok "Release $Tag 已存在，复用（id $($existing.id)）"
  $release = $existing
} else {
  $release = Invoke-RestMethod -Uri "https://api.github.com/repos/$Owner/$Repo/releases" `
    -Headers $headers -Method Post -Body $releaseBody -ContentType "application/json" 2>$null
  if (-not $release) {
    $release = Invoke-RestMethod -Uri "https://api.github.com/repos/$Owner/$Repo/releases" `
      -Headers $headers -Method Post -Body $rel -ContentType "application/json"
  }
  Ok "Release 已创建：$($release.html_url)"
}

$uploadUrl = ($release.upload_url -replace "\{.*\}$", "") + "?name=" + [uri]::EscapeDataString($apkItem.Name)
$upHeaders = @{
  Authorization = "Bearer $Token"
  "User-Agent"  = "zonenan-publish"
  Accept        = "application/vnd.github+json"
}
try {
  $asset = Invoke-RestMethod -Uri $uploadUrl -Headers $upHeaders -Method Post `
    -ContentType "application/vnd.android.package-archive" -InFile $apkItem.FullName
  Ok "APK 已上传：$($asset.browser_download_url)"
} catch {
  Fail "上传 APK 失败：$($_.Exception.Message)"
}

Write-Host ""
Write-Host "完成：" -ForegroundColor Green
Write-Host "  仓库   https://github.com/$Owner/$Repo"
Write-Host "  Release https://github.com/$Owner/$Repo/releases/tag/$Tag"
