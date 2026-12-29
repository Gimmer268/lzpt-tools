$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$sdk = if ($env:ANDROID_SDK_ROOT) { $env:ANDROID_SDK_ROOT } elseif ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { throw 'Set ANDROID_SDK_ROOT or ANDROID_HOME' }
$ndk = if ($env:ANDROID_NDK_HOME) { $env:ANDROID_NDK_HOME } else { Join-Path $sdk 'ndk\16.1.4479499' }
$buildTools = Join-Path $sdk 'build-tools\30.0.3'
$androidJar = Join-Path $sdk 'platforms\android-28\android.jar'
$javaHome = if ($env:JAVA_HOME) { $env:JAVA_HOME } else { throw 'Set JAVA_HOME to a JDK 18 installation' }
$java = Join-Path $javaHome 'bin\java.exe'
$javac = Join-Path $javaHome 'bin\javac.exe'
$keytool = Join-Path $javaHome 'bin\keytool.exe'
$env:JAVA_HOME = $javaHome
$env:PATH = (Join-Path $javaHome 'bin') + ';' + $env:PATH

$out = Join-Path $root 'out'
$resolvedRoot = (Resolve-Path $root).Path
$resolvedOut = [System.IO.Path]::GetFullPath($out)
if (-not $resolvedOut.StartsWith($resolvedRoot + [System.IO.Path]::DirectorySeparatorChar)) {
    throw "Refusing to clear output outside uipc probe: $resolvedOut"
}
if (Test-Path -LiteralPath $out) {
    Remove-Item -LiteralPath $out -Recurse -Force
}
New-Item -ItemType Directory -Force -Path (Join-Path $out 'gen'), (Join-Path $out 'classes'), (Join-Path $out 'dex') | Out-Null

Push-Location $root
try {
    $env:NDK_PROJECT_PATH = $root
    $env:NDK_LIBS_OUT = Join-Path $out 'libs'
    $env:NDK_OUT = Join-Path $out 'obj'
    & (Join-Path $ndk 'ndk-build.cmd') -j4
    if ($LASTEXITCODE -ne 0) { throw 'ndk-build failed' }
} finally {
    Pop-Location
}

& (Join-Path $buildTools 'aapt.exe') package -f -m `
    -J (Join-Path $out 'gen') `
    -M (Join-Path $root 'AndroidManifest.xml') `
    -S (Join-Path $root 'res') `
    -I $androidJar
if ($LASTEXITCODE -ne 0) { throw 'aapt resource generation failed' }

$sources = Get-ChildItem -LiteralPath (Join-Path $root 'src') -Recurse -Filter *.java | ForEach-Object { $_.FullName }
$generated = Get-ChildItem -LiteralPath (Join-Path $out 'gen') -Recurse -Filter R.java | ForEach-Object { $_.FullName }
$sourceArgs = @($generated) + @($sources)
& $javac -encoding UTF-8 --release 8 -Xlint:-options -cp $androidJar -d (Join-Path $out 'classes') $sourceArgs
if ($LASTEXITCODE -ne 0) { throw 'javac failed' }

$classes = Get-ChildItem -LiteralPath (Join-Path $out 'classes') -Recurse -Filter *.class | ForEach-Object { $_.FullName }
$classArgs = @($classes)
& $java -cp (Join-Path $buildTools 'lib\d8.jar') com.android.tools.r8.D8 --release --min-api 10 --lib $androidJar --output (Join-Path $out 'dex') $classArgs
if ($LASTEXITCODE -ne 0) { throw 'd8 failed' }

$apklib = Join-Path $out 'apklib'
New-Item -ItemType Directory -Force -Path (Join-Path $apklib 'lib\armeabi') | Out-Null
Copy-Item -LiteralPath (Join-Path $out 'libs\armeabi\liba7r2uipc.so') -Destination (Join-Path $apklib 'lib\armeabi\liba7r2uipc.so')

$unsigned = Join-Path $out 'unaligned.apk'
& (Join-Path $buildTools 'aapt.exe') package -f `
    -M (Join-Path $root 'AndroidManifest.xml') `
    -S (Join-Path $root 'res') `
    -I $androidJar -F $unsigned
if ($LASTEXITCODE -ne 0) { throw 'aapt package failed' }
Push-Location (Join-Path $out 'dex')
try {
    & (Join-Path $buildTools 'aapt.exe') add $unsigned classes.dex
    if ($LASTEXITCODE -ne 0) { throw 'aapt add classes.dex failed' }
} finally { Pop-Location }
Push-Location $apklib
try {
    & (Join-Path $buildTools 'aapt.exe') add $unsigned lib/armeabi/liba7r2uipc.so
    if ($LASTEXITCODE -ne 0) { throw 'aapt add native library failed' }
} finally { Pop-Location }

$aligned = Join-Path $out 'aligned.apk'
& (Join-Path $buildTools 'zipalign.exe') -f 4 $unsigned $aligned
if ($LASTEXITCODE -ne 0) { throw 'zipalign failed' }

$keystore = Join-Path $root 'uipc.keystore'
if (-not (Test-Path -LiteralPath $keystore)) {
    & $keytool -genkeypair -keystore $keystore -alias a7r2uipc `
        -keyalg RSA -keysize 2048 -validity 10000 -storepass android -keypass android `
        -dname "CN=A7R2 UIPC Probe,O=Gimmer268"
    if ($LASTEXITCODE -ne 0) { throw 'key generation failed' }
}

$final = Join-Path $out 'A7R2-UIPC-Probe-v0.7.apk'
& (Join-Path $buildTools 'apksigner.bat') sign `
    --ks $keystore --ks-pass pass:android --key-pass pass:android --min-sdk-version 10 `
    --v1-signing-enabled true --v2-signing-enabled false --v3-signing-enabled false `
    --out $final $aligned
if ($LASTEXITCODE -ne 0) { throw 'signing failed' }
& (Join-Path $buildTools 'apksigner.bat') verify --min-sdk-version 10 --verbose $final
if ($LASTEXITCODE -ne 0) { throw 'signature verification failed' }
$hash = Get-FileHash -LiteralPath $final -Algorithm SHA256
"$($hash.Hash.ToLower())  $(Split-Path -Leaf $final)" | Set-Content -LiteralPath ($final + '.sha256') -Encoding ascii
Write-Output "BUILD OK: $final"
Write-Output "SHA256: $($hash.Hash.ToLower())"
