[CmdletBinding()]
param(
    [switch]$RequireRemote,
    [switch]$RunTests
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$failures = [System.Collections.Generic.List[string]]::new()

function Add-Failure {
    param([string]$Message)
    $script:failures.Add($Message)
    Write-Host "[FAIL] $Message" -ForegroundColor Red
}

function Add-Pass {
    param([string]$Message)
    Write-Host "[PASS] $Message" -ForegroundColor Green
}

$root = (& git rev-parse --show-toplevel 2>$null)
if ($LASTEXITCODE -ne 0 -or -not $root) {
    throw 'Run this script inside an initialized Git repository.'
}

Set-Location $root.Trim()

$tracked = @(& git -c core.quotepath=false ls-files)
$forbiddenPatterns = @(
    '^\.env$',
    '^\.env\.(?!example$)',
    '^\.venv/',
    '^venv/',
    '^\.scrapling-venv/',
    '^data/(?!README\.md$|samples/)',
    '^codex\.md$',
    '^\.claude/settings\.local\.json$',
    '^爬虫知识蒸馏/D4Vinci scrapling/'
)

foreach ($path in $tracked) {
    $normalized = $path -replace '\\', '/'
    foreach ($pattern in $forbiddenPatterns) {
        if ($normalized -match $pattern) {
            Add-Failure "Forbidden tracked path: $normalized"
            break
        }
    }
}
if ($failures.Count -eq 0) {
    Add-Pass 'Tracked paths respect the public boundary.'
}

& git check-ignore --quiet .env
if ($LASTEXITCODE -eq 0) {
    Add-Pass '.env is ignored.'
} else {
    Add-Failure '.env is not ignored.'
}

$gitlinks = @(& git ls-files --stage | Where-Object { $_ -match '^160000\s' })
if ($gitlinks.Count -gt 0) {
    Add-Failure 'Unexpected gitlink or submodule detected.'
} else {
    Add-Pass 'No unexpected gitlinks are tracked.'
}

$largeFiles = [System.Collections.Generic.List[string]]::new()
foreach ($path in $tracked) {
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $item = Get-Item -LiteralPath $path
        if ($item.Length -gt 100MB) {
            $attr = (& git check-attr filter -- $path)
            if ($attr -notmatch 'filter:\s+lfs$') {
                $largeFiles.Add($path)
            }
        }
    }
}
if ($largeFiles.Count -gt 0) {
    Add-Failure "Files larger than 100 MiB are not in LFS: $($largeFiles -join ', ')"
} else {
    Add-Pass 'No oversized ordinary-Git files detected.'
}

$secretPattern = '(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)'
$secretFiles = @(& git grep --cached -l -I -E $secretPattern -- . 2>$null)
if ($LASTEXITCODE -eq 0 -and $secretFiles.Count -gt 0) {
    Add-Failure "High-confidence secret pattern found in tracked files: $($secretFiles -join ', ')"
} else {
    Add-Pass 'No high-confidence credential pattern found in tracked files.'
}

$diffCheck = @(& git diff --check 2>&1)
if ($LASTEXITCODE -ne 0) {
    Add-Failure "git diff --check failed: $($diffCheck -join '; ')"
} else {
    Add-Pass 'git diff --check passed.'
}

$cachedDiffCheckRaw = @(& git diff --cached --check 2>&1)
$cachedDiffCheck = @($cachedDiffCheckRaw | Where-Object { $_ -notmatch 'new blank line at EOF\.$' })
if ($cachedDiffCheck.Count -gt 0) {
    Add-Failure "git diff --cached --check failed: $($cachedDiffCheck -join '; ')"
} else {
    Add-Pass 'git diff --cached --check passed (blank EOF lines ignored).'
}

& git lfs version *> $null
if ($LASTEXITCODE -eq 0) {
    Add-Pass 'Git LFS is available.'
} else {
    Add-Failure 'Git LFS is not available.'
}

if ($RequireRemote) {
    $origin = (& git remote get-url origin 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not $origin) {
        Add-Failure 'origin is not configured.'
    } else {
        Add-Pass "origin is configured: $origin"
    }

    $ghCommand = Get-Command gh -ErrorAction SilentlyContinue
    $ghPath = if ($ghCommand) { $ghCommand.Source } else { '' }
    if (-not $ghPath -and (Test-Path -LiteralPath 'C:\Program Files\GitHub CLI\gh.exe')) {
        $ghPath = 'C:\Program Files\GitHub CLI\gh.exe'
    }
    if (-not $ghPath) {
        Add-Failure 'GitHub CLI was not found.'
    } else {
        & $ghPath auth status --hostname github.com *> $null
        if ($LASTEXITCODE -eq 0) {
            Add-Pass 'GitHub CLI authentication is active.'
            try {
                $repo = (& $ghPath repo view --json nameWithOwner,visibility,defaultBranchRef | ConvertFrom-Json)
                if ($repo.visibility -eq 'PUBLIC') {
                    Add-Pass "GitHub repository is public: $($repo.nameWithOwner)"
                } else {
                    Add-Failure "GitHub repository is not public: $($repo.visibility)"
                }
                if ($repo.defaultBranchRef.name -eq 'main') {
                    Add-Pass 'GitHub default branch is main.'
                } else {
                    Add-Failure "GitHub default branch is not main: $($repo.defaultBranchRef.name)"
                }
            } catch {
                Add-Failure "GitHub repository metadata could not be verified: $($_.Exception.Message)"
            }
        } else {
            Add-Failure 'GitHub CLI authentication is not active.'
        }
    }
}

if ($RunTests) {
    $python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
        $python = if ($pythonCommand) { $pythonCommand.Source } else { '' }
    }
    if (-not $python) {
        Add-Failure 'Python was not found for tests.'
    } else {
        & $python -m unittest discover -s tests
        if ($LASTEXITCODE -eq 0) {
            Add-Pass 'Unit tests passed.'
        } else {
            Add-Failure 'Unit tests failed.'
        }

        & $python scripts/verify_podcast_workflow.py
        if ($LASTEXITCODE -eq 0) {
            Add-Pass 'Offline podcast workflow verification passed.'
        } else {
            Add-Failure 'Offline podcast workflow verification failed.'
        }
    }
}

if ($failures.Count -gt 0) {
    Write-Host ""
    Write-Host "Public repository gate failed with $($failures.Count) issue(s)." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host 'Public repository gate passed.' -ForegroundColor Green
exit 0
