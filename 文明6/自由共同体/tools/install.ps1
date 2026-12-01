$ErrorActionPreference = 'Stop'
$sourcePath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\FreeCommunity_V2_1'))
$modsRoot = [System.IO.Path]::GetFullPath((Join-Path ([Environment]::GetFolderPath('MyDocuments')) "My Games\Sid Meier's Civilization VI\Mods"))
$targetPath = [System.IO.Path]::GetFullPath((Join-Path $modsRoot 'FreeCommunity_V2_1'))
if (-not (Test-Path -LiteralPath (Join-Path $sourcePath 'FreeCommunity.modinfo'))) { throw 'Source manifest missing.' }
if ([System.IO.Path]::GetDirectoryName($targetPath) -ne $modsRoot) { throw 'Installation destination is outside the Mods directory.' }
if (Test-Path -LiteralPath $targetPath) {
    $sourceFiles = @(Get-ChildItem -LiteralPath $sourcePath -File -Recurse)
    $targetFiles = @(Get-ChildItem -LiteralPath $targetPath -File -Recurse)
    if ($sourceFiles.Count -ne $targetFiles.Count) { throw 'Existing destination has different contents. No files overwritten.' }
    foreach ($file in $sourceFiles) {
        $relative = $file.FullName.Substring($sourcePath.Length).TrimStart('\')
        $installedFile = Join-Path $targetPath $relative
        if (-not (Test-Path -LiteralPath $installedFile)) { throw 'Existing destination has different contents. No files overwritten.' }
        if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $installedFile -Algorithm SHA256).Hash) { throw 'Existing destination has edited files. No files overwritten.' }
    }
    Write-Output 'Already installed; every file matches.'
} else {
    New-Item -ItemType Directory -Path $modsRoot -Force | Out-Null
    Copy-Item -LiteralPath $sourcePath -Destination $targetPath -Recurse
    foreach ($file in Get-ChildItem -LiteralPath $sourcePath -File -Recurse) {
        $relative = $file.FullName.Substring($sourcePath.Length).TrimStart('\')
        if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath (Join-Path $targetPath $relative) -Algorithm SHA256).Hash) { throw 'Installed file verification failed.' }
    }
    Write-Output 'Installed and verified all files.'
}
Write-Output $targetPath
