# 下载 Gradle 发行包并校验（网络差时反复续传）
#   pwsh -File scripts\get_gradle.ps1
# 产物：C:\Android\gradle-9.8.2-bin.zip
# 之后：$env:GRADLE_ZIP="C:\Android\gradle-9.8.2-bin.zip"; scripts\build_apk.ps1
param(
  [string]$Version = "9.8.2",
  [string]$OutDir = "C:\Android"
)

$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force $OutDir | Out-Null
$file = Join-Path $OutDir "gradle-$Version-bin.zip"

$mirrors = @(
  "https://downloads.gradle.org/distributions/gradle-$Version-bin.zip",
  "https://services.gradle.org/distributions/gradle-$Version-bin.zip",
  "https://repo.huaweicloud.com/gradle/gradle-$Version-bin.zip",
  "https://mirrors.cloud.tencent.com/gradle/gradle-$Version-bin.zip"
)

function Test-Zip($path) {
  if (-not (Test-Path $path)) { return $false }
  try {
    Add-Type -AssemblyName System.IO.Compression.FileSystem -ErrorAction Stop
    $zip = [System.IO.Compression.ZipFile]::OpenRead($path)
    $ok = $zip.Entries.Count -gt 100
    $zip.Dispose()
    return $ok
  } catch {
    return $false
  }
}

function Size-MB($path) {
  if (Test-Path $path) { return [math]::Round((Get-Item $path).Length / 1MB, 1) }
  return 0
}

if (Test-Zip $file) {
  Write-Host "[OK] 已有可用的 Gradle: $file"
  exit 0
}

for ($round = 1; $round -le 6; $round++) {
  foreach ($m in $mirrors) {
    $mb = Size-MB $file
    Write-Host "[$round] $m  (已有 $mb MB)"
    $args = @("-L", "--ssl-no-revoke", "--retry", "3", "--retry-delay", "2",
              "--retry-all-errors", "-C", "-", "-m", "900", "-o", $file, $m)
    & curl.exe @args 2>&1 | Select-Object -Last 1 | Out-Null
    if (Test-Zip $file) {
      Write-Host "[OK] 下载完成并校验通过: $file ($(Size-MB $file) MB)"
      exit 0
    }
  }
  Start-Sleep -Seconds 5
}

Write-Host "[FAIL] 六轮都没能下完，当前 $(Size-MB $file) MB"
Write-Host "       换个网络，或让 Android Studio 打开 app/android 让它自己下载。"
exit 1
