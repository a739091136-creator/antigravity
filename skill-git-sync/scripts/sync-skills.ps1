param(
    [ValidateSet('sync', 'pull', 'push', 'status', 'check-secrets')]
    [string]$Mode = 'sync',
    [string]$RepoPath = (Join-Path $env:USERPROFILE '.gemini\config\skills'),
    [string]$Message = '',
    [int]$TimeoutSec = 15,
    [switch]$DryRun,
    [switch]$Quiet,
    [switch]$JsonOutput
)

$ErrorActionPreference = 'Stop'
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
if ($JsonOutput) {
    try { [Console]::OutputEncoding = $utf8NoBom } catch {}
}

function Format-ProcessArg {
    param([string]$Arg)
    if ($null -eq $Arg -or $Arg.Length -eq 0) { return '""' }
    if ($Arg -notmatch '[\s"]') { return $Arg }
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append('"')
    $backslashes = 0
    foreach ($ch in $Arg.ToCharArray()) {
        if ($ch -eq '\') {
            $backslashes++
        } elseif ($ch -eq '"') {
            [void]$sb.Append('\', ($backslashes * 2) + 1)
            [void]$sb.Append('"')
            $backslashes = 0
        } else {
            if ($backslashes -gt 0) {
                [void]$sb.Append('\', $backslashes)
                $backslashes = 0
            }
            [void]$sb.Append($ch)
        }
    }
    if ($backslashes -gt 0) {
        [void]$sb.Append('\', $backslashes * 2)
    }
    [void]$sb.Append('"')
    return $sb.ToString()
}

function Invoke-GitCommand {
    param(
        [string]$RepoPath,
        [string[]]$Arguments,
        [int]$TimeoutSec = 15
    )

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = 'git'
    $psi.WorkingDirectory = $RepoPath
    $psi.Arguments = (($Arguments | ForEach-Object { Format-ProcessArg $_ }) -join ' ')
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = $utf8NoBom
    $psi.StandardErrorEncoding = $utf8NoBom
    $psi.EnvironmentVariables['GIT_TERMINAL_PROMPT'] = '0'
    $psi.EnvironmentVariables['GCM_INTERACTIVE'] = 'never'
    $psi.EnvironmentVariables['LC_ALL'] = 'C.UTF-8'

    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    try {
        [void]$proc.Start()
        $stdoutTask = $proc.StandardOutput.ReadToEndAsync()
        $stderrTask = $proc.StandardError.ReadToEndAsync()
        $timeoutMs = [Math]::Max(1000, $TimeoutSec * 1000)
        $exited = $proc.WaitForExit($timeoutMs)
        if (-not $exited) {
            try { $proc.Kill() } catch {}
            return [pscustomobject]@{
                ExitCode = -1
                StdOut   = ''
                StdErr   = "git command timed out after ${TimeoutSec}s"
                TimedOut = $true
            }
        }
        [void]$stdoutTask.Wait(2000)
        [void]$stderrTask.Wait(2000)
        $out = if ($stdoutTask.IsCompleted) { $stdoutTask.Result } else { '' }
        $err = if ($stderrTask.IsCompleted) { $stderrTask.Result } else { '' }
        return [pscustomobject]@{
            ExitCode = $proc.ExitCode
            StdOut   = $out
            StdErr   = $err
            TimedOut = $false
        }
    } finally {
        $proc.Dispose()
    }
}

function Parse-PorcelainPaths {
    param([string[]]$StatusLines)
    $paths = New-Object System.Collections.Generic.List[string]
    foreach ($line in $StatusLines) {
        if ([string]::IsNullOrWhiteSpace($line) -or $line.Length -lt 4) { continue }
        $raw = $line.Substring(3).Trim()
        if ($raw -match ' -> ') {
            $parts = $raw -split ' -> ', 2
            $raw = $parts[1].Trim()
        }
        if ($raw.StartsWith('"') -and $raw.EndsWith('"') -and $raw.Length -ge 2) {
            $raw = $raw.Substring(1, $raw.Length - 2)
        }
        if (-not [string]::IsNullOrWhiteSpace($raw)) {
            [void]$paths.Add($raw)
        }
    }
    return $paths.ToArray()
}

function Get-AutoCommitMessage {
    param([string[]]$StatusLines)
    $paths = Parse-PorcelainPaths -StatusLines $StatusLines
    $targets = New-Object System.Collections.Generic.List[string]
    foreach ($p in $paths) {
        $norm = $p -replace '\\', '/'
        $top = ($norm -split '/')[0]
        if (-not [string]::IsNullOrWhiteSpace($top) -and -not $targets.Contains($top)) {
            [void]$targets.Add($top)
        }
    }
    if ($targets.Count -eq 0) {
        return 'chore(skills): auto-sync skills'
    }
    if ($targets.Count -le 5) {
        return ('chore(skills): auto-sync ' + ($targets -join ', '))
    }
    $firstThree = ($targets | Select-Object -First 3) -join ', '
    $more = $targets.Count - 3
    return "chore(skills): auto-sync $firstThree and $more more"
}

function Get-SecretRules {
    # Patterns assembled at runtime so this script never self-matches during scanning.
    $ghPrefix = 'gh' + 'p_'
    $ghFinePrefix = 'github_' + 'pat_'
    $ghOAuthPrefix = 'gh' + 'o_'
    $awsPrefix = 'AK' + 'IA'
    $skPrefix = 's' + 'k-'
    $aizaPrefix = 'AI' + 'za'
    $pemStart = '-----BEG' + 'IN '
    $jwtHead = 'ey' + 'J'
    $bearerWord = 'Bea' + 'rer'

    return @(
        @{ name = 'github-pat';       pattern = "(?:$ghPrefix|$ghFinePrefix|$ghOAuthPrefix)[A-Za-z0-9_]{20,}" },
        @{ name = 'aws-access-key';   pattern = "\b${awsPrefix}[0-9A-Z]{16}\b" },
        @{ name = 'api-key';          pattern = "(?:(?<![A-Za-z0-9_-])${skPrefix}[A-Za-z0-9_-]{20,}|${aizaPrefix}[0-9A-Za-z_-]{35})" },
        @{ name = 'private-key-pem';  pattern = "${pemStart}[A-Z0-9 ]*PRIVATE KEY-----" },
        @{ name = 'jwt-token';        pattern = "${jwtHead}[A-Za-z0-9_-]{15,}\.${jwtHead}[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}" },
        @{ name = 'yonsuite-session'; pattern = "(yht_access_token|yht_token|JSESSIONID)\s*[=:]\s*[`"']?[A-Za-z0-9._-]{24,}" },
        @{ name = 'bearer-token';     pattern = "Authorization\s*:\s*${bearerWord}\s+[A-Za-z0-9._-]{20,}" }
    )
}

function Test-RepoSecrets {
    param(
        [string]$RepoPath,
        [string[]]$RelativePaths
    )
    $skipExts = @('.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.bmp', '.xlsx', '.xls', '.pdf', '.zip', '.tar', '.gz', '.7z', '.pyc', '.exe', '.dll', '.bin', '.woff', '.woff2', '.ttf')
    $maxBytes = 2 * 1024 * 1024
    $rules = Get-SecretRules
    $hits = New-Object System.Collections.Generic.List[object]

    foreach ($rel in $RelativePaths) {
        if ([string]::IsNullOrWhiteSpace($rel)) { continue }
        $norm = $rel -replace '\\', '/'
        if ($norm.StartsWith('.git/') -or $norm -eq '.git') { continue }

        $full = Join-Path $RepoPath ($norm -replace '/', '\')
        if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { continue }

        $ext = [System.IO.Path]::GetExtension($full).ToLowerInvariant()
        if ($skipExts -contains $ext) { continue }

        $fi = Get-Item -LiteralPath $full -ErrorAction SilentlyContinue
        if (-not $fi -or $fi.Length -eq 0 -or $fi.Length -gt $maxBytes) { continue }

        $content = $null
        try {
            $content = [System.IO.File]::ReadAllText($full, $utf8NoBom)
        } catch {
            continue
        }
        if ([string]::IsNullOrEmpty($content)) { continue }

        foreach ($rule in $rules) {
            if ([regex]::IsMatch($content, $rule.pattern)) {
                [void]$hits.Add([pscustomobject]@{
                    file = $norm
                    rule = $rule.name
                })
            }
        }
    }
    return $hits.ToArray()
}

function Get-StatusLines {
    param([string]$RepoPath, [int]$TimeoutSec)
    $res = Invoke-GitCommand -RepoPath $RepoPath -Arguments @('status', '--porcelain', '-uall') -TimeoutSec $TimeoutSec
    if ($res.ExitCode -ne 0) {
        throw "git status failed: $($res.StdErr.Trim())"
    }
    $lines = @($res.StdOut -split "`r?`n" | Where-Object { $_.Length -gt 0 })
    return $lines
}

function Get-AheadBehind {
    param([string]$RepoPath, [int]$TimeoutSec)
    $res = Invoke-GitCommand -RepoPath $RepoPath -Arguments @('rev-list', '--left-right', '--count', '@{u}...HEAD') -TimeoutSec $TimeoutSec
    if ($res.ExitCode -ne 0) {
        return [pscustomobject]@{ hasUpstream = $false; behind = 0; ahead = 0 }
    }
    $parts = ($res.StdOut.Trim() -split '\s+')
    if ($parts.Count -ge 2) {
        return [pscustomobject]@{
            hasUpstream = $true
            behind      = [int]$parts[0]
            ahead       = [int]$parts[1]
        }
    }
    return [pscustomobject]@{ hasUpstream = $false; behind = 0; ahead = 0 }
}

function Test-RebaseInProgress {
    param([string]$RepoPath)
    $mergeDir = Join-Path $RepoPath '.git\rebase-merge'
    $applyDir = Join-Path $RepoPath '.git\rebase-apply'
    return ((Test-Path -LiteralPath $mergeDir) -or (Test-Path -LiteralPath $applyDir))
}

function Emit-Result {
    param(
        [string]$Status,
        [int]$ExitCode,
        [string]$Detail = '',
        [string]$Branch = '',
        [string[]]$ChangedFiles = @(),
        [int]$Ahead = 0,
        [int]$Behind = 0,
        [object[]]$SecretHits = @(),
        [string]$CommitMessage = ''
    )
    if ($JsonOutput) {
        $obj = [ordered]@{
            mode          = $Mode
            status        = $Status
            exitCode      = $ExitCode
            branch        = $Branch
            changedFiles  = @($ChangedFiles)
            ahead         = $Ahead
            behind        = $Behind
            secretHits    = @($SecretHits)
            commitMessage = $CommitMessage
            detail        = $Detail
        }
        [Console]::Out.WriteLine(($obj | ConvertTo-Json -Compress -Depth 5))
    } elseif (-not $Quiet) {
        $summary = "[$Mode] $Status"
        if ($Branch) { $summary += " ($Branch)" }
        if ($Detail) { $summary += ": $Detail" }
        Write-Output $summary
        if ($SecretHits.Count -gt 0) {
            foreach ($h in $SecretHits) {
                Write-Output "  SECRET [$($h.rule)] $($h.file)"
            }
        }
    }
    exit $ExitCode
}

# --- Main ---
if (-not (Test-Path -LiteralPath $RepoPath) -or -not (Test-Path -LiteralPath (Join-Path $RepoPath '.git'))) {
    Emit-Result -Status 'error' -ExitCode 1 -Detail "Not a git repository: $RepoPath"
}

$branch = ''
try {
    $brRes = Invoke-GitCommand -RepoPath $RepoPath -Arguments @('rev-parse', '--abbrev-ref', 'HEAD') -TimeoutSec ([Math]::Min($TimeoutSec, 5))
    if ($brRes.ExitCode -eq 0) { $branch = $brRes.StdOut.Trim() }

    $statusLines = @(Get-StatusLines -RepoPath $RepoPath -TimeoutSec ([Math]::Min($TimeoutSec, 10)))
    $changedPaths = @(Parse-PorcelainPaths -StatusLines $statusLines)
    $ab = Get-AheadBehind -RepoPath $RepoPath -TimeoutSec ([Math]::Min($TimeoutSec, 5))

    switch ($Mode) {
        'status' {
            $hits = @()
            if ($changedPaths.Count -gt 0) {
                $hits = @(Test-RepoSecrets -RepoPath $RepoPath -RelativePaths $changedPaths)
            }
            $state = if ($changedPaths.Count -eq 0 -and $ab.ahead -eq 0 -and $ab.behind -eq 0) { 'clean' } else { 'dirty_or_diverged' }
            $detail = "changed=$($changedPaths.Count), ahead=$($ab.ahead), behind=$($ab.behind), secrets=$($hits.Count)"
            Emit-Result -Status $state -ExitCode 0 -Branch $branch -ChangedFiles $changedPaths -Ahead $ab.ahead -Behind $ab.behind -SecretHits $hits -Detail $detail
        }

        'check-secrets' {
            $scanPaths = $changedPaths
            if ($scanPaths.Count -eq 0) {
                $lsRes = Invoke-GitCommand -RepoPath $RepoPath -Arguments @('ls-files') -TimeoutSec 10
                if ($lsRes.ExitCode -eq 0) {
                    $scanPaths = @($lsRes.StdOut -split "`r?`n" | Where-Object { $_.Length -gt 0 })
                }
            }
            $hits = @(Test-RepoSecrets -RepoPath $RepoPath -RelativePaths $scanPaths)
            if ($hits.Count -gt 0) {
                Emit-Result -Status 'secret_detected' -ExitCode 2 -Branch $branch -ChangedFiles $changedPaths -Ahead $ab.ahead -Behind $ab.behind -SecretHits $hits -Detail "Detected $($hits.Count) potential secret(s)"
            }
            Emit-Result -Status 'ok' -ExitCode 0 -Branch $branch -ChangedFiles $changedPaths -Ahead $ab.ahead -Behind $ab.behind -SecretHits @() -Detail "Scanned $($scanPaths.Count) file(s), no secrets detected"
        }

        'pull' {
            if ($DryRun) {
                Emit-Result -Status 'dry_run' -ExitCode 0 -Branch $branch -ChangedFiles $changedPaths -Ahead $ab.ahead -Behind $ab.behind -Detail 'Would run git pull --rebase'
            }
            $pullArgs = @('pull', '--rebase')
            if ($changedPaths.Count -gt 0) {
                $pullArgs += '--autostash'
            }
            $pullRes = Invoke-GitCommand -RepoPath $RepoPath -Arguments $pullArgs -TimeoutSec $TimeoutSec
            if ($pullRes.ExitCode -ne 0) {
                if (Test-RebaseInProgress -RepoPath $RepoPath) {
                    [void](Invoke-GitCommand -RepoPath $RepoPath -Arguments @('rebase', '--abort') -TimeoutSec 10)
                    Emit-Result -Status 'conflict' -ExitCode 3 -Branch $branch -ChangedFiles $changedPaths -Ahead $ab.ahead -Behind $ab.behind -Detail 'Rebase conflict detected and aborted'
                }
                $errMsg = ($pullRes.StdErr + ' ' + $pullRes.StdOut).Trim()
                if ($errMsg -match '(?i)conflict|could not apply|failed to merge') {
                    Emit-Result -Status 'conflict' -ExitCode 3 -Branch $branch -ChangedFiles $changedPaths -Ahead $ab.ahead -Behind $ab.behind -Detail $errMsg
                }
                Emit-Result -Status 'pull_failed' -ExitCode 4 -Branch $branch -ChangedFiles $changedPaths -Ahead $ab.ahead -Behind $ab.behind -Detail $errMsg
            }
            $abAfter = Get-AheadBehind -RepoPath $RepoPath -TimeoutSec ([Math]::Min($TimeoutSec, 5))
            Emit-Result -Status 'pulled' -ExitCode 0 -Branch $branch -ChangedFiles $changedPaths -Ahead $abAfter.ahead -Behind $abAfter.behind -Detail ($pullRes.StdOut.Trim())
        }

        { $_ -in @('sync', 'push') } {
            if ($changedPaths.Count -eq 0 -and $ab.ahead -eq 0) {
                Emit-Result -Status 'clean' -ExitCode 0 -Branch $branch -ChangedFiles @() -Ahead 0 -Behind $ab.behind -Detail 'Nothing to commit or push'
            }

            $hits = @()
            if ($changedPaths.Count -gt 0) {
                $hits = @(Test-RepoSecrets -RepoPath $RepoPath -RelativePaths $changedPaths)
                if ($hits.Count -gt 0) {
                    Emit-Result -Status 'secret_detected' -ExitCode 2 -Branch $branch -ChangedFiles $changedPaths -Ahead $ab.ahead -Behind $ab.behind -SecretHits $hits -Detail "Blocked commit/push: detected $($hits.Count) potential secret(s)"
                }
            }

            $commitMsg = if (-not [string]::IsNullOrWhiteSpace($Message)) {
                $Message.Trim()
            } else {
                Get-AutoCommitMessage -StatusLines $statusLines
            }

            if ($DryRun) {
                $detail = if ($changedPaths.Count -gt 0) {
                    "Would commit $($changedPaths.Count) file(s) with message '$commitMsg' and push"
                } else {
                    "Would push $($ab.ahead) ahead commit(s)"
                }
                Emit-Result -Status 'dry_run' -ExitCode 0 -Branch $branch -ChangedFiles $changedPaths -Ahead $ab.ahead -Behind $ab.behind -CommitMessage $commitMsg -Detail $detail
            }

            if ($changedPaths.Count -gt 0) {
                $addRes = Invoke-GitCommand -RepoPath $RepoPath -Arguments @('add', '-A') -TimeoutSec 10
                if ($addRes.ExitCode -ne 0) {
                    Emit-Result -Status 'error' -ExitCode 1 -Branch $branch -ChangedFiles $changedPaths -Detail "git add failed: $($addRes.StdErr.Trim())"
                }
                $commitRes = Invoke-GitCommand -RepoPath $RepoPath -Arguments @('commit', '-m', $commitMsg) -TimeoutSec 15
                if ($commitRes.ExitCode -ne 0) {
                    $cErr = ($commitRes.StdErr + ' ' + $commitRes.StdOut).Trim()
                    if ($cErr -match '(?i)nothing to commit') {
                        # Continue to pull/push check
                    } else {
                        Emit-Result -Status 'error' -ExitCode 1 -Branch $branch -ChangedFiles $changedPaths -Detail "git commit failed: $cErr"
                    }
                }
            }

            if ($Mode -eq 'sync') {
                $pullRes = Invoke-GitCommand -RepoPath $RepoPath -Arguments @('pull', '--rebase') -TimeoutSec $TimeoutSec
                if ($pullRes.ExitCode -ne 0) {
                    if (Test-RebaseInProgress -RepoPath $RepoPath) {
                        [void](Invoke-GitCommand -RepoPath $RepoPath -Arguments @('rebase', '--abort') -TimeoutSec 10)
                        Emit-Result -Status 'conflict' -ExitCode 3 -Branch $branch -ChangedFiles $changedPaths -CommitMessage $commitMsg -Detail 'Rebase conflict detected and aborted'
                    }
                    $errMsg = ($pullRes.StdErr + ' ' + $pullRes.StdOut).Trim()
                    if ($errMsg -match '(?i)conflict|could not apply|failed to merge') {
                        Emit-Result -Status 'conflict' -ExitCode 3 -Branch $branch -ChangedFiles $changedPaths -CommitMessage $commitMsg -Detail $errMsg
                    }
                    Emit-Result -Status 'push_failed' -ExitCode 4 -Branch $branch -ChangedFiles $changedPaths -CommitMessage $commitMsg -Detail "pull --rebase failed (local commit preserved): $errMsg"
                }
            }

            $abNow = Get-AheadBehind -RepoPath $RepoPath -TimeoutSec ([Math]::Min($TimeoutSec, 5))
            if ($abNow.ahead -gt 0 -or -not $abNow.hasUpstream) {
                $pushRes = Invoke-GitCommand -RepoPath $RepoPath -Arguments @('push') -TimeoutSec $TimeoutSec
                if ($pushRes.ExitCode -ne 0) {
                    $pErr = ($pushRes.StdErr + ' ' + $pushRes.StdOut).Trim()
                    Emit-Result -Status 'push_failed' -ExitCode 4 -Branch $branch -ChangedFiles $changedPaths -Ahead $abNow.ahead -Behind $abNow.behind -CommitMessage $commitMsg -Detail "git push failed (local commit preserved): $pErr"
                }
            }

            Emit-Result -Status 'synced' -ExitCode 0 -Branch $branch -ChangedFiles $changedPaths -Ahead 0 -Behind 0 -CommitMessage $commitMsg -Detail 'Synced with remote'
        }
    }
} catch {
    Emit-Result -Status 'error' -ExitCode 1 -Branch $branch -Detail $_.Exception.Message
}
