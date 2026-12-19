param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$SpaceUrl
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$stagePath = Join-Path ([System.IO.Path]::GetTempPath()) (
    "paris2024-space-" + [guid]::NewGuid().ToString("N")
)

$runtimeFiles = @(
    "app.py",
    "data.py",
    "filters.py",
    "README.md",
    "requirements.txt",
    "tabs\__init__.py",
    "tabs\tab1_overview.py",
    "tabs\tab2_global.py",
    "tabs\tab3_athletes.py",
    "tabs\tab4_arena.py",
    "tabs\tab5_ai.py",
    "ml\__init__.py",
    "ml\predict.py",
    "inference\__init__.py",
    "inference\config.py",
    "inference\wandb_logger.py",
    "models\sport_model.joblib"
)

$dataFiles = @(
    "athletes.csv",
    "events.csv",
    "medallists.csv",
    "medals.csv",
    "medals_total.csv",
    "nocs.csv",
    "noc_continent.csv",
    "schedules.csv",
    "venue_coords.csv",
    "venues.csv"
)

try {
    git lfs version
    if ($LASTEXITCODE -ne 0) {
        throw "Git LFS is required. Install Git LFS, run 'git lfs install', and retry."
    }
    git xet --version
    if ($LASTEXITCODE -ne 0) {
        throw "Git Xet is required for the model artifact. Install it with 'winget install git-xet', restart the terminal, then run 'git xet install'."
    }

    git clone $SpaceUrl $stagePath
    if ($LASTEXITCODE -ne 0) {
        throw "Could not clone the Space repository."
    }

    $head = git -C $stagePath rev-parse --verify HEAD 2>$null
    if ($LASTEXITCODE -eq 0) {
        git -C $stagePath checkout -B main $head
    }
    else {
        git -C $stagePath symbolic-ref HEAD refs/heads/main
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Could not prepare the Space main branch."
    }

    $remotes = @(git -C $stagePath remote)
    if ($remotes -contains "origin") {
        git -C $stagePath remote remove origin
        if ($LASTEXITCODE -ne 0) {
            throw "Could not remove the temporary clone's origin remote."
        }
    }
    git -C $stagePath remote add space $SpaceUrl
    if ($LASTEXITCODE -ne 0) {
        throw "Could not add the Space remote."
    }

    Get-ChildItem -LiteralPath $stagePath -Force |
        Where-Object {
            $_.Name -ne ".git" -and $_.Name -ne ".gitattributes"
        } |
        Remove-Item -Recurse -Force

    git -C $stagePath lfs track models/sport_model.joblib
    if ($LASTEXITCODE -ne 0) {
        throw "Could not configure Xet-compatible tracking for the model artifact."
    }

    $filesToCopy = @($runtimeFiles)
    foreach ($dataFile in $dataFiles) {
        $filesToCopy += Join-Path "data" $dataFile
    }

    foreach ($relativePath in $filesToCopy) {
        $sourcePath = Join-Path $repoRoot $relativePath
        if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) {
            throw "Required deployment file is missing: $relativePath"
        }

        $destinationPath = Join-Path $stagePath $relativePath
        $destinationDirectory = Split-Path -Parent $destinationPath
        New-Item -ItemType Directory -Force -Path $destinationDirectory |
            Out-Null
        Copy-Item -LiteralPath $sourcePath -Destination $destinationPath
    }

    git -C $stagePath add --all
    if ($LASTEXITCODE -ne 0) {
        throw "Could not stage deployment files."
    }

    git -C $stagePath diff --cached --quiet
    $diffExitCode = $LASTEXITCODE
    if ($diffExitCode -eq 1) {
        git -C $stagePath commit -m "Deploy Paris 2024 analytics Space"
        if ($LASTEXITCODE -ne 0) {
            throw "Could not commit the staged Space snapshot."
        }
    }
    elseif ($diffExitCode -ne 0) {
        throw "Could not inspect staged Space changes."
    }

    $lfsFiles = @(git -C $stagePath lfs ls-files --name-only)
    if (
        $LASTEXITCODE -ne 0 -or
        $lfsFiles -notcontains "models/sport_model.joblib"
    ) {
        throw "The model artifact is not tracked by Git LFS; refusing to push a raw binary."
    }

    git -C $stagePath push --set-upstream space main
    if ($LASTEXITCODE -ne 0) {
        throw "Could not push to the Space. Check the URL, credentials, and remote branch."
    }
}
finally {
    if (Test-Path -LiteralPath $stagePath) {
        Remove-Item -LiteralPath $stagePath -Recurse -Force
    }
}
