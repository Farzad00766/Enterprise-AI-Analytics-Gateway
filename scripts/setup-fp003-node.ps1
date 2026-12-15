$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$tools = Join-Path $root '.tools'
$downloads = Join-Path $tools 'downloads'
$target = Join-Path $tools 'node-v26.15.0-verified'
if (Test-Path $target) { throw 'Existing toolchain preserved. Use fp003-node.ps1 versions to verify it.' }
New-Item -ItemType Directory -Force $downloads | Out-Null
$base = 'https://nodejs.org/dist/v26.15.0'
$archive = Join-Path $downloads 'node-v26.15.0-win-x64.zip'
$raw = Join-Path $downloads 'node-v26.15.0-standalone.exe'
$manifest = Join-Path $downloads 'SHASUMS256.txt'
Invoke-WebRequest "$base/SHASUMS256.txt" -OutFile $manifest
Invoke-WebRequest "$base/node-v26.15.0-win-x64.zip" -OutFile $archive
Invoke-WebRequest "$base/win-x64/node.exe" -OutFile $raw
$checks = @(
  @($archive, 'node-v26.15.0-win-x64.zip', '879421a4c4fc4c77a55c8e12ac1e1dadb3c4d4a52292d89d86a853468ba97f53'),
  @($raw, 'win-x64/node.exe', '833569f1bb586ea2e7547383f02b5f1fc3fb70fd9204399c40625603c3794588')
)
foreach ($check in $checks) {
  $line = Get-Content $manifest | Where-Object { $_ -match ('  '+[regex]::Escape($check[1])+'$') }
  if (($line -split '\s+')[0] -ne $check[2] -or (Get-FileHash $check[0] -Algorithm SHA256).Hash.ToLowerInvariant() -ne $check[2]) { throw "Official integrity mismatch: $($check[1])" }
}
$signature = Get-AuthenticodeSignature $raw
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'OpenJS Foundation') { throw 'Official Node Authenticode verification failed' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::OpenRead($archive)
try {
  foreach ($entry in $zip.Entries) {
    if ($entry.FullName -notlike 'node-v26.15.0-win-x64/*' -or $entry.FullName -match '(^|[/\\])\.\.([/\\]|$)') { throw 'Unsafe archive path' }
  }
} finally { $zip.Dispose() }
$extract = Join-Path $tools 'node-v26.15.0-win-x64'
if (Test-Path $extract) { throw 'Existing extraction preserved; inspect before reuse' }
Expand-Archive $archive $tools
New-Item -ItemType Directory $target | Out-Null
# Use the separately manifest-verified official executable. Do not execute the
# differently signed/archive executable or substitute a different Node version.
Get-ChildItem $extract | Where-Object Name -NE 'node.exe' | Copy-Item -Destination $target -Recurse
Copy-Item $raw (Join-Path $target 'node.exe')
& (Join-Path $PSScriptRoot 'fp003-node.ps1') versions
