# Git Workflow & Collaboration Guide

This document defines the team Git workflow, branch naming policies, commit message conventions, pull request (PR) lifecycle, and code review standards for the **AI Event Management System** repository.

With 6 team members collaborating across distinct functional domains (Frontend, Backend, Agentic AI, RAG, Database, and Authentication), following this workflow is critical to prevent merge conflicts, preserve a clean git history, and protect the stability of the `main` branch.

---

## 1. Core Principles & Main Branch Protection

> [!CAUTION]
> **Strict Rule: NEVER commit directly to `main`!**
> The `main` branch represents the single source of truth for the project. Every change to `main` must come through a Pull Request that has been reviewed, tested, and approved.

### Branch Protection Rules
- **Direct pushes are forbidden**: Branch protection blocks `git push origin main`.
- **Pull Request required**: All code changes must be submitted via a feature branch PR.
- **Code Review required**: Every PR must receive at least **1 approval** from another team member (preferably the module owner or technical lead).
- **Automated / Local checks passing**: Tests (`pytest -v` in `backend/`) and linter checks (`npm run lint` in `frontend/`) must pass prior to merge.

---

## 2. Branch Naming Conventions

All team members must follow structured branch prefixes aligned with their assigned subsystem:

| Subsystem / Team | Branch Format | Example Branch Name | Description |
| :--- | :--- | :--- | :--- |
| **Frontend** | `feature/frontend-<topic>` | `feature/frontend-events-dashboard` | UI pages, layout changes, React components |
| **Backend Core** | `feature/backend-<topic>` | `feature/backend-cors-and-health` | FastAPI endpoints, middleware, routing |
| **Agentic AI** | `feature/agentic-<topic>` | `feature/agentic-intent-classification` | LangGraph nodes, prompts, state management |
| **RAG** | `feature/rag-<topic>` | `feature/rag-hybrid-retrieval` | ChromaDB vector store, document chunking |
| **Database** | `feature/database-<topic>` | `feature/database-seed-expansion` | Database models, Alembic migrations, seed data |
| **Authentication** | `feature/auth-<topic>` | `feature/auth-jwt-middleware` | User registration, login flow, token verification |
| **Bugfixes (All)** | `fix/<subsystem>-<topic>` | `fix/db-transaction-lock` | Urgent bugfixes addressing regressions |
| **Documentation** | `docs/<topic>` | `docs/api-documentation` | Markdown files in `docs/` or root documentation |

### Rules for Branch Names
1. Use all lowercase alphanumeric characters and hyphens (`-`).
2. Do not use underscores (`_`), uppercase letters, or special characters.
3. Be concise but descriptive: `feature/frontend-events-filter` is good; `feature/stuff` is forbidden.

---

## 3. Creating and Working on a Feature Branch

Follow this exact sequence when starting new work:

### Step 1: Ensure your local `main` is current
Always branch off the latest commit on `origin/main`:

```bash
git checkout main
git pull origin main
```

### Step 2: Create and switch to your feature branch
Use the appropriate naming prefix:

```bash
# Example: Creating a frontend events UI branch
git checkout -b feature/frontend-events-page
```

### Step 3: Implement changes and stage them
Develop your feature. Verify file status frequently:

```bash
git status
```

> [!WARNING]
> Before staging files, confirm that you are **NOT** adding any generated files or secrets (e.g., `backend/.env`, `backend/data/*.db`, `backend/logs/*.log`, `frontend/node_modules/`, or `frontend/.next/`).

Stage only intentional files:

```bash
git add backend/tools/event_tools.py backend/tests/test_tools.py
```

---

## 4. Commit Message Standard (Conventional Commits)

We enforce the **Conventional Commits** standard. Commit messages must be structured as follows:

```text
type(scope): description

[optional body providing technical context]

[optional footer(s), e.g., Closes #12]
```

### Allowed Types
- `feat`: A new user-facing or agent capability (e.g., adding a new LangGraph node or UI component).
- `fix`: A bug fix (e.g., fixing a booking conflict bug or input validation error).
- `test`: Adding or correcting tests (e.g., Pytest cases in `backend/tests/`).
- `docs`: Documentation-only changes (e.g., markdown files in `docs/`).
- `refactor`: Code change that neither fixes a bug nor adds a feature.
- `style`: Formatting, whitespace, or linting adjustments with zero logic change.
- `chore`: Updating dependencies, build configuration, or ignore lists.

### Allowed Scopes
Scopes must accurately reflect the affected monorepo subsystem:
- `frontend`: Code within `frontend/`
- `backend`: Core FastAPI app within `backend/api/`
- `agent`: LangGraph logic within `backend/agent/`
- `rag`: Vector database & retrieval within `backend/rag/`
- `db`: Database models, helpers, and schemas within `backend/database/`
- `auth`: Authentication and authorization logic
- `tools`: LangChain tool implementations in `backend/tools/`
- `observability`: Logging and tracing in `backend/observability/`
- `docs`: Repository documentation

### Examples of Good Commit Messages
```bash
git commit -m "feat(tools): add conflict checking for venue reservations"
git commit -m "fix(db): add missing index on registrations user_id"
git commit -m "test(agent): add test coverage for fallback intent classifier"
git commit -m "docs(development): create comprehensive setup and git guides"
git commit -m "feat(frontend): implement venue listing cards with capacity badges"
```

### ❌ What to Avoid
- `git commit -m "fixed stuff"` (no type, no scope, vague)
- `git commit -m "WIP"` (never commit unfinished work with non-descriptive messages)
- `git commit -m "changes to backend and frontend"` (keep commits modular and atomic)

---

## 5. Syncing Your Branch with Main

As other team members merge their PRs, your feature branch can fall behind `main`. To avoid messy merge commits and minimize conflict headaches, **rebase** your branch onto updated `main`:

```bash
# 1. Fetch latest changes from GitHub
git fetch origin

# 2. Rebase your current feature branch onto origin/main
git rebase origin/main
```

> [!TIP]
> **Why Rebase?**
> Rebasing replays your commits one by one on top of the newest `origin/main` commit. This produces a linear, understandable commit history and makes resolving conflicts much easier.

If you encounter conflicts during rebase:
1. Open the conflicted files and resolve the conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).
2. Stage the resolved files: `git add <resolved-file>`.
3. Continue the rebase: `git rebase --continue`.
4. *Do NOT run `git commit` during a rebase.*
5. If something goes wrong, you can safely abort anytime: `git rebase --abort`.

---

## 6. Pushing and Creating a Pull Request (PR)

### Step 1: Push your branch to GitHub

```bash
git push -u origin feature/your-feature-name
```

*(If you rebased a branch that was already pushed to remote, use `git push --force-with-lease origin feature/your-feature-name` to safely update your remote feature branch).*

### Step 2: Open a Pull Request on GitHub
1. Navigate to the repository on GitHub.
2. Click **"Compare & pull request"**.
3. Set the base branch to `main` and the compare branch to your feature branch.
4. Fill out the PR template:

```markdown
## Summary
Brief description of changes introduced by this pull request.

## Subsystem
- [ ] Frontend
- [ ] Backend Core
- [ ] Agentic AI (LangGraph)
- [ ] RAG (ChromaDB)
- [ ] Database (PostgreSQL)
- [ ] Authentication

## Changes Made
- Added ...
- Updated ...

## Testing Done
- [ ] Ran `uv run pytest` in `backend/` (All tests pass)
- [ ] Ran `npm run lint` in `frontend/` (No lint errors)
- [ ] Verified manually via Swagger / browser

## Shared Files Impacted
List any shared files modified (e.g., `db.py`, `nodes.py`, `chat.py`, `SiteHeader.tsx`).
```

---

## 7. Code Review Expectations

Code review is a collaborative quality safeguard, not a critique of the author:

### For the PR Author
- Keep PRs focused: A PR should address **one feature or fix**. Avoid 1,000-line omnibus PRs.
- Self-review first: Review your own diff on GitHub before requesting review from others.
- Respond to feedback politely and promptly.

### For the Reviewer
- Check for functionality: Does the code fulfill its stated purpose without regressions?
- Check for error handling: Are database connections properly closed? Are LLM tool failures handled gracefully?
- Check for secrets: Verify no API keys, tokens, or local credentials are committed.
- Turnaround time: Aim to review open PRs within **24 hours**.

---

## 8. Merging Strategy: Squash and Merge

When a PR is approved and all checks pass, we use **"Squash and merge"** on GitHub.

```mermaid
gitGraph
   commit id: "Init main"
   branch feature/agentic-tools
   checkout feature/agentic-tools
   commit id: "add event tool"
   commit id: "add venue tool"
   commit id: "fix edge case"
   checkout main
   merge feature/agentic-tools id: "feat(tools): add event and venue management tools (#14)"
   branch feature/frontend-dashboard
   checkout feature/frontend-dashboard
   commit id: "add layout"
   commit id: "style cards"
   checkout main
   merge feature/frontend-dashboard id: "feat(frontend): implement dashboard layout (#15)"
```

### Why Squash and Merge?
- Consolidates multiple iterative/fixup commits from the feature branch into a single clean commit on `main`.
- Maintains a clean, linear git log where every commit on `main` is a working, deployable milestone.
- Links the GitHub PR number directly in the squashed commit message (e.g., `feat(agent): register RAG tool (#18)`).

---

## 9. Handling Merge Conflicts Safely

Merge conflicts occur when two team members edit overlapping lines in the same file (e.g., adding tools to `backend/agent/nodes.py` or links to `frontend/src/components/site/SiteHeader.tsx`).

### Safe Conflict Resolution Procedure
1. Make sure your local working directory is clean: `git status`.
2. Fetch and start rebase:
   ```bash
   git fetch origin
   git rebase origin/main
   ```
3. Git will pause on the conflicting commit and indicate the conflicted files.
4. Open each file in VS Code. Use VS Code's inline merge conflict editor:
   - **Accept Current Change**: Keeps your branch's version.
   - **Accept Incoming Change**: Keeps the version from `origin/main`.
   - **Accept Both**: Retains both lines (typical when two people added new imports or list items).
5. Ensure formatting is intact and no duplicate keys or syntax errors exist.
6. Run tests to verify the resolution didn't break functionality:
   ```bash
   cd backend && pytest -v
   ```
7. Mark resolved and continue:
   ```bash
   git add <resolved-files>
   git rebase --continue
   ```

---

## 10. Non-Negotiable Safety Rules

> [!CAUTION]
> Violating these rules disrupts other team members and can corrupt repository history:

1. **NEVER force-push to `main`**: `git push --force origin main` is prohibited under all circumstances.
2. **NEVER delete another teammate's remote branch**: Only delete your own feature branch after its PR is merged.
3. **NEVER commit secrets or credentials**:
   - Never commit `.env` files. Keep your `GROQ_API_KEY` strictly inside `backend/.env`.
   - If you accidentally commit a secret, notify the team immediately and revoke the key on Groq Cloud Console.
4. **NEVER commit runtime or binary artifacts**:
   - Never commit database files such as `backend/data/*.db`.
   - Never commit `backend/data/chroma_db/` (Chroma vector files).
   - Never commit `backend/logs/*.log`.
   - Never commit `frontend/node_modules/` or `frontend/.next/`.
   - Keep `.gitignore` updated if new temporary files are introduced.
