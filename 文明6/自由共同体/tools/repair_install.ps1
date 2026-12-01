$ErrorActionPreference = 'Stop'
$sourcePath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\FreeCommunity_V2_1'))
$modsRoot = [System.IO.Path]::GetFullPath((Join-Path ([Environment]::GetFolderPath('MyDocuments')) "My Games\Sid Meier's Civilization VI\Mods"))
$targetPath = [System.IO.Path]::GetFullPath((Join-Path $modsRoot 'FreeCommunity_V2_1'))
$backupRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'backup_before_fix'))
$backupPath = Join-Path $backupRoot ('installed_folder_' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
if ([System.IO.Path]::GetDirectoryName($targetPath) -ne $modsRoot) { throw 'Target must be the explicitly named FreeCommunity Mods directory.' }
if (-not $backupPath.StartsWith($backupRoot + '\', [System.StringComparison]::OrdinalIgnoreCase)) { throw 'Backup path is outside the workspace backup directory.' }
if (-not (Test-Path -LiteralPath (Join-Path $sourcePath 'FreeCommunity.modinfo'))) { throw 'Source manifest missing.' }
if (Test-Path -LiteralPath $backupPath) { throw 'Backup destination already exists.' }
if (Test-Path -LiteralPath $targetPath) {
    $targetItem = Get-Item -LiteralPath $targetPath
    if (($targetItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Target must not be a link or junction.' }
    $manifests = @(Get-ChildItem -LiteralPath $targetPath -File -Recurse -Filter '*.modinfo')
    if ($manifests.Count -eq 0) { throw 'Expected existing FreeCommunity installation.' }
    foreach ($file in $manifests) {
        [xml]$manifest = Get-Content -LiteralPath $file.FullName -Raw
        if ($manifest.Mod.id -ne 'fe482d2e-e38b-50cc-9644-1e009b0ba021') { throw 'Folder contains a different mod. Stopped without moving files.' }
    }
    New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
    # Both absolute endpoints were checked above. Preserve all old files,
    # including user edits and duplicate nested installation, outside Mods.
    Move-Item -LiteralPath $targetPath -Destination $backupPath
    Write-Output ('Preserved old installation: ' + $backupPath)
}
Copy-Item -LiteralPath $sourcePath -Destination $targetPath -Recurse
$sourceFiles = @(Get-ChildItem -LiteralPath $sourcePath -File -Recurse)
$installedFiles = @(Get-ChildItem -LiteralPath $targetPath -File -Recurse)
if ($sourceFiles.Count -ne $installedFiles.Count) { throw 'Installed file count differs.' }
foreach ($file in $sourceFiles) {
    $relative = $file.FullName.Substring($sourcePath.Length).TrimStart('\')
    $installedFile = Join-Path $targetPath $relative
    if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $installedFile -Algorithm SHA256).Hash) { throw 'Installed checksum verification failed.' }
}
if (@(Get-ChildItem -LiteralPath $targetPath -Recurse -File -Filter '*.modinfo').Count -ne 1) { throw 'Duplicate mod manifests remain.' }
Write-Output ('Installed and verified ' + $sourceFiles.Count + ' files; exactly one mod manifest.')
Write-Output $targetPath
