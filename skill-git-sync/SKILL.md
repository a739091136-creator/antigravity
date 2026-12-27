---
name: skill-git-sync
description: >-
  Synchronize the global Antigravity skills repository (~/.gemini/config/skills)
  with its Git remote using secret scanning, safe rebase, and structured exit
  codes. Use when the user asks to pull, push, sync, check status, scan for
  secrets, resolve rebase conflicts in skills, or bootstrap automatic skill
  syncing (skill-autosync plugin) on another machine.
---

# Skill Git Sync

Safely sync `~/.gemini/config/skills` with Git using [sync-skills.ps1](./scripts/sync-skills.ps1).

## Quick Commands (Windows PowerShell)

```powershell
$script = "$env:USERPROFILE\.gemini\config\skills\skill-git-sync\scripts\sync-skills.ps1"

# Full sync: secret check -> commit -> pull --rebase -> push
powershell -NoProfile -ExecutionPolicy Bypass -File $script -Mode sync

# Sync with a descriptive commit message
powershell -NoProfile -ExecutionPolicy Bypass -File $script -Mode sync -Message "feat(yonsuite): add SQL tip"

# Dry run (inspect what would be committed/pushed without changing Git state)
powershell -NoProfile -ExecutionPolicy Bypass -File $script -Mode sync -DryRun

# Pull latest changes from remote (uses --autostash when dirty)
powershell -NoProfile -ExecutionPolicy Bypass -File $script -Mode pull

# Check branch, dirty files, ahead/behind counts, and secret hits on dirty files
powershell -NoProfile -ExecutionPolicy Bypass -File $script -Mode status

# Scan changed files (or all tracked files when clean) for leaked secrets
powershell -NoProfile -ExecutionPolicy Bypass -File $script -Mode check-secrets
```

Add `-JsonOutput` for machine-readable output or `-Quiet` to suppress human text.

## Exit Codes

| Code | Status | Meaning |
| :--- | :--- | :--- |
| `0` | `clean` / `synced` / `pulled` / `dry_run` / `ok` | Completed successfully |
| `1` | `error` | Invalid repo path or unexpected Git error |
| `2` | `secret_detected` | High-confidence secret/token found; commit & push blocked |
| `3` | `conflict` | Rebase conflict detected; `git rebase --abort` already ran |
| `4` | `pull_failed` / `push_failed` | Network/timeout/auth failure (local commits are preserved) |

## Resolving Rebase Conflicts (Exit Code `3`)

`sync-skills.ps1` automatically aborts failed rebases so the repo stays clean. To resolve:

```powershell
$repo = "$env:USERPROFILE\.gemini\config\skills"
git -C $repo fetch origin
git -C $repo log --oneline -5 HEAD..origin/main
git -C $repo log --oneline -5 origin/main..HEAD
git -C $repo rebase origin/main
# Fix conflicts, then:
git -C $repo add -A
git -C $repo rebase --continue
# Re-run sync script
powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\skill-git-sync\scripts\sync-skills.ps1" -Mode sync
```

## Pairing with Local Plugin `skill-autosync`

Automatic distillation and Git syncing are driven by the local global plugin `~/.gemini/config/plugins/skill-autosync/`:

- `rules/AGENTS.md` — always-on rule telling the agent when and how to distill reusable task learnings into skills.
- `hooks.json` — `SessionStart` pulls latest skills (`-Mode pull`), `Stop` auto-commits/scans/pushes dirty changes (`-Mode sync`).
- `sync.log` — timestamped hook execution log inside the plugin directory.

Manage (enable/disable) it in Antigravity Customizations / Plugins UI (`customization://skill-autosync`). On a new machine, clone the private `skills` repository into `~/.gemini/config/skills` and recreate (or copy) `~/.gemini/config/plugins/skill-autosync/`.
