# Git workflow

**Why one shared repository?** Three people editing three ZIP copies end up with three different projects and an afternoon of manual copy-paste merging. Git merges changes line by line, shows who changed what, and gives the genuine history the hackathon rules check (repo history must match the event dates).

## Branches
`main` (always working) - `feature/analysis-bhavagna`, `feature/backend-diksha`, `feature/frontend-mehak`.
**Branch protection** (repo Settings > Branches > Add rule for `main`): "Require a pull request before merging" with 1 approval, and "Require status checks to pass" (CI). Keep it simple.

## Daily loop
```powershell
git checkout feature/your-branch
git pull                          # get your own latest
git merge main                    # bring in teammates' merged work
# ... edit, test ...
git add -A; git status            # check: no .env, no videos, no node_modules
git commit -m "Analysis: tune issue threshold on real clips"
git push
```
Open a PR on GitHub and ask one teammate to review. **Merge at 13:00 and 20:00** after the standups, then everyone runs `git merge main` again.

## Shared contract changes
`contracts/` changes (schemas, OpenAPI, coaching JSON keys) affect all three. Make them in a small separate PR, describe the change, and get approval from all three (CODEOWNERS asks automatically). Then update your code.

## Merge conflicts
1. `git merge main` says `CONFLICT (content): Merge conflict in <file>`.
2. Open the file in VS Code. Click **Accept Current**, **Accept Incoming** or **Accept Both**, or edit by hand. Remove every `<<<<<<<`, `=======` and `>>>>>>>` line.
3. Run the tests for that part, then `git add <file>` and `git commit` (no message needed; Git suggests one).
4. Unsure? `git merge --abort` puts everything back the way it was before the merge.

## Recovering from mistakes (without losing work)
| Situation | Command |
|---|---|
| Undo uncommitted changes to ONE file | `git restore path/to/file` |
| Committed to `main` by mistake (not pushed) | `git branch feature/rescue; git reset --hard origin/main; git checkout feature/rescue` |
| Wrong last commit message (not pushed) | `git commit --amend -m "Better message"` |
| Committed a secret | **Rotate the key first** (deactivate it in IAM), then ask the team; removing it from history needs care |
| Want to see what changed | `git log --oneline -10`, `git diff main` |
Never use `git push --force` on `main`. Never rewrite or backdate history.
