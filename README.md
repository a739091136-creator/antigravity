# Antigravity Custom Skills

Personal global skills repository for Google Antigravity (`~/.gemini/config/skills/`).

> **Note**: Keep this repository **private** — skills may reference internal tenant conventions, entity schemas, or workflow configurations.

## Included Skills

| Skill | Purpose |
| :--- | :--- |
| `kk-studio-agent` | Koikatu / KKS CharaStudio conversational AI creation, 13,653-asset FTS5 search, KKUTS/Hoyo NPR 5-layer visual engine & hot-reload C#/MCP development |
| `skill-git-sync` | Git sync helper for `~/.gemini/config/skills` with secret scanning, safe rebase & `skill-autosync` guide |
| `yonbuilder-app-builder` | YonBuilder custom app modeling, Excel import/export, semantic models & scripts |
| `yonbuilder-backend-script` | YonBuilder backend `api脚本` (`AbstractAPIHandler`), cross-domain `YonQL` & `cb.rest.invokeFunction` |
| `yonbuilder-frontend-script` | YonBuilder MDF document frontend scripts (`viewModel`), diagnostics & preview verification |
| `yonsuite-cdp-capture` | Automatic Chrome CDP JSON packet capture (`*.yonyoucloud.com` or `--all-domains`), iframe support & Excel export |
| `yonsuite-dashboard-builder` | YonSuite analytics dashboards (`report-21`), SQL semantic models & row-level permissions |
| `yonsuite-guide` | YonSuite navigation, expense control, travel reimbursement, budget, procurement & troubleshooting guide |
| `yonsuite-metadata-reference` | Cross-tenant YonSuite/BIP standard physical table schemas, SQL templates & per-tenant diff profiles |
| `yonsuite-report-builder` | YonSuite free reports (`report-51`), filter bindings, formulas & formatting |
| `yonsuite-workflow-approver` | YonSuite workflow dynamic approvers via mapping entities, feature fields & `#AROUND_PROCESS` |
| `yonsuite-workflow-script` | YonSuite workflow `脚本环节` (`AbstractTrigger`), process variables & `YonQL` approver routing |

## Sync Across Machines

- **First-time setup on another machine** (clone directly into `~/.gemini/config/skills`):
  - Windows PowerShell: `git clone <PRIVATE_REPO_URL> "$env:USERPROFILE\.gemini\config\skills"`
  - macOS / Linux: `git clone <PRIVATE_REPO_URL> ~/.gemini/config/skills`
- **Pull latest updates**: `git -C ~/.gemini/config/skills pull --rebase`
- **Push local changes**: `git -C ~/.gemini/config/skills add -A && git -C ~/.gemini/config/skills commit -m "update skills" && git -C ~/.gemini/config/skills push`
- **Automated sync & secret check (Windows)**: Use `skill-git-sync/scripts/sync-skills.ps1` (`-Mode sync|pull|status|check-secrets`). Locally, this pairs with the `~/.gemini/config/plugins/skill-autosync/` plugin (always-on distillation rule + `SessionStart` pull / `Stop` push hooks).
