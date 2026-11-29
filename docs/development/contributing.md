# 🤝 Contributing to the AI Event Management System

Thank you for your interest in contributing to the **Smart Event Management Platform** developed under the **Infosys Springboard AI Internship Program (Team B)**.

To maintain code quality, security, and smooth collaboration across our 6-engineer monorepo, please refer to our primary development guides:

1. 📖 **[Contribution Guidelines](contribution-guidelines.md)**: Coding standards for Python and TypeScript/Next.js, shared file coordination matrix, testing requirements, documentation standards, and PR checklist.
2. 🌿 **[Git Workflow](git-workflow.md)**: Feature branch naming standards, commit message conventions (`feat`, `fix`, `docs`, etc.), rebasing onto `main`, and pull request review workflows.
3. 🛠️ **[Local Setup Guide](setup-guide.md)**: Step-by-step instructions for configuring Python virtual environments, Node.js packages, Groq API keys, SQLite databases, and running test suites locally.

---

## Quick Reference Checklist Before Submitting a PR

- [ ] All tests pass: `cd backend && pytest -v` (11 tests pass)
- [ ] Frontend builds cleanly: `cd frontend && npm run build`
- [ ] No secrets or `.env` files are tracked in git
- [ ] Feature branch follows `feature/<module>-<description>`
- [ ] At least one team peer review approval obtained
