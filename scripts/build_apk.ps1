# 一键出包：cap sync + gradlew assembleDebug
#   powershell -ExecutionPolicy Bypass -File scripts\build_apk.ps1
#
# 需要：
#   * JDK（Android Studio 自带的 jbr 也行）
#   * Android SDK（platform 36 + build-tools 36.0.0）
#   * Gradle 发行包：优先用 wrapper 缓存，其次用 $env:GRADLE_ZIP 指向的本地 zip
param(
  [string]$GradleZip = $env:GRADLE_ZIP,
  [string]$SdkDir = $(if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { "C:\Android\sdk" }),
  [switch]$Release
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$app = Join-Path $root "app"
$android = Join-Path $app "android"

function Info($m) { Write-Host "[*] $m" -ForegroundColor Cyan }
function Ok($m) { Write-Host "[✓] $m" -ForegroundColor Green }
function Fail($m) { Write-Host "[✗] $m" -ForegroundColor Red; exit 1 }

# ---------- 工具链 ----------
if (-not $env:JAVA_HOME) {
  $jbr = "C:\Program Files\Android\Android Studio\jbr"
  if (Test-Path $jbr) { $env:JAVA_HOME = $jbr }
}
if (-not (Test-Path $env:JAVA_HOME)) { Fail "找不到 JDK，请设置 JAVA_HOME" }
$env:ANDROID_HOME = $SdkDir
$env:ANDROID_SDK_ROOT = $SdkDir
if (-not (Test-Path $SdkDir)) { Fail "找不到 Android SDK: $SdkDir" }
Ok "JAVA_HOME = $env:JAVA_HOME"
Ok "ANDROID_HOME = $SdkDir"

if (-not (Get-ChildItem "$SdkDir\platforms" -Directory -ErrorAction SilentlyContinue)) {
  Fail "SDK 里没有 platform，先跑：sdkmanager `"platforms;android-36`" `"build-tools;36.0.0`""
}

# ---------- 本地 Gradle 发行包（网络差时用） ----------
$propsFile = Join-Path $android "gradle\wrapper\gradle-wrapper.properties"
$props = Get-Content $propsFile -Raw
if ($GradleZip) {
  if (-not (Test-Path $GradleZip)) { Fail "GRADLE_ZIP 不存在: $GradleZip" }
  $uri = "file:///" + ($GradleZip -replace '\\', '/')
  $props = [regex]::Replace($props, "distributionUrl=.*", "distributionUrl=$uri")
  Set-Content $propsFile $props -Encoding utf8
  Ok "使用本地 Gradle: $GradleZip"
} else {
  Info "使用 wrapper 里的默认 Gradle（首次会联网下载，慢的话设 `$env:GRADLE_ZIP）"
}

# ---------- web 产物 + 同步 ----------
Push-Location $app
$nodeBin = "C:\Program Files\nodejs"
if (Test-Path $nodeBin) { $env:PATH = "$nodeBin;$env:PATH" }
Info "构建 web 产物…"
& node "node_modules\vite\bin\vite.js" build | Out-Null
if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "vite build 失败" }
Info "cap sync android…"
& node "node_modules\@capacitor\cli\bin\capacitor" sync android | Out-Null
Pop-Location
Ok "web 产物已同步"

# ---------- 编译 ----------
$task = if ($Release) { "assembleRelease" } else { "assembleDebug" }
Info "gradlew $task（首次会比较久）"
Push-Location $android
& ".\gradlew.bat" $task --no-daemon
$code = $LASTEXITCODE
Pop-Location

if ($code -ne 0) { Fail "gradle 构建失败，看上面的报错" }

$apk = if ($Release) {
  Join-Path $android "app\build\outputs\apk\release\app-release.apk"
} else {
  Join-Path $android "app\build\outputs\apk\debug\app-debug.apk"
}
if (-not (Test-Path $apk)) { Fail "构建成功但找不到产物: $apk" }

$size = (Get-Item $apk).Length / 1MB
Ok ("APK: {0}  ({1:N1} MB)" -f $apk, $size)
Write-Host ""
Write-Host "装到手机：" -NoNewline
Write-Host "  adb install -r `"$apk`"" -ForegroundColor Yellow
