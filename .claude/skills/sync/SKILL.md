---
name: sync
description: Keep the harness repo in step with GitHub. Checks for incoming commits (asks before pulling) and local changes (asks before committing and pushing). Git only; it never crawls a website or touches client knowledge (that is /scan). Use for "sync", "pull", "commit and push", "is the repo up to date".
argument-hint: "[--auto] [--approve <id>]"
---

# /sync

Git only. Website re-crawls, client inputs, competitor watch and Search Console data live in `/scan <client>`.

**Safety first: client work only ever goes to a private repo.** Before any push, run `gh repo view --json visibility,nameWithOwner`
for the push remote (or check its URL if `gh` is missing). If it is public, or it is the public harness repo this copy was cloned
from, do not push: explain why, and offer `/setup` step 9 (rename it to `upstream`, create a private repo of their own).

**Harness updates:** if an `upstream` remote exists (the public harness), also run `git fetch --quiet upstream` and report how many
new harness commits are available. Pull them only on a yes: `git pull --ff-only upstream main` (or `git merge upstream/main` when
the operator has local commits and agrees to a merge).

## 1. Check
1. `git fetch --quiet`, then `git status -sb` and `git rev-list --left-right --count HEAD...@{u}`.
2. Report in plain words: commits behind origin, commits ahead (local, not pushed), and uncommitted changes.
   If everything is level and clean, say "Up to date" and stop.

## 2. Pull (when behind)
Show the incoming commits (`git log --oneline HEAD..@{u}`) in plain words, then ask "Pull N new commits now? (Recommended)" / "Not now".
On yes: `git pull --ff-only`. If it cannot fast-forward, stop and explain; never merge or rebase without a second explicit yes.
If uncommitted local changes would be overwritten, say which files and ask whether to commit them first.

## 3. Commit and push (when there are local changes or unpushed commits)
1. `git status --porcelain`. Group the changes so the operator can choose:
   - **Infra**: skills, scripts, templates, references, `CLAUDE.md`.
   - **Per client** (`clients/<slug>/`): knowledge (config, profile, rules, facts, synced pages) and output (drafts, evals, deliverables).
     Show each client as its own group; never fold one client's changes into another's commit.
   - **Deletions**: list them separately and in full. Deleted deliverables, drafts or versions are never committed without an explicit yes
     for those files (previous versions and deliverables are kept by default).
2. Show `git diff --stat` per group and a proposed commit message per group, then ask (multi-select) which groups to commit, with
   "Commit + push (Recommended)", "Commit only" and "Not now".
3. Commit each chosen group separately with its own message, then `git push` if asked. Unpushed commits already on the branch go up
   with the push; say so.
4. Never commit `.env`, keys, credential JSON, `.harness/` or client `input/` (.gitignore covers them; double-check `git status`).

## 4. `--auto`
Do not pull, commit or push. Create approvals instead:
`python infra/scripts/approval.py create --skill sync --title "Pull 3 new commits" --explain "..." --action "git pull --ff-only" --resume "/sync --approve {id}"`
and the same for each commit/push group (include the file list and message in `--explain`).

## 5. `--approve <id>`
`python infra/scripts/approval.py show <id>`, run exactly its action, then `approval.py resolve <id> done`.

## 6. Summary
A short table: pulled commits, commits made (hash + message), pushed yes/no, changes left uncommitted and why.
