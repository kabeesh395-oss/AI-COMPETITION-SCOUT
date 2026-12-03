# Agent Collaboration Contract

This repository uses GitHub as the shared handoff point between ChatGPT (coordinator/reviewer) and Antigravity (local repository executor).

## Roles

### ChatGPT — coordinator and reviewer
- Research opportunities, define project work, write scoped tasks, and review evidence.
- Use GitHub Issues as the shared task queue. Every implementation request must include context, exact scope, acceptance criteria, verification commands, and safety boundaries.
- Review Antigravity's issue comments, commit/PR diff, and test evidence before recommending acceptance.
- Never claim local commands ran unless their output is available.

### Antigravity — repository executor
- Read this file and the referenced issue before making changes.
- Inspect the current branch, working tree, and relevant code before editing.
- Work on an isolated feature branch. Preserve user changes and existing data.
- Run the specified tests and report exact commands/results.
- Comment on the GitHub Issue with: branch, changed files, commit SHA, test output, remaining risks, and whether the work is local-only or pushed.
- Do not push, open a PR, merge, deploy, submit competition applications, pay fees, accept legal terms, upload personal data, or contact third parties without fresh explicit user approval.

## Shared task lifecycle

Use these status headings in issue comments:
1. `QUEUED` — task is ready for Antigravity.
2. `IN_PROGRESS` — Antigravity has inspected the task and started.
3. `BLOCKED` — a credential, user decision, dependency, or missing evidence is required.
4. `READY_FOR_REVIEW` — implementation is committed locally or on a branch, with test evidence and diff summary.
5. `ACCEPTED` — coordinator reviewed the evidence and the user accepted the result.

Do not mark a task complete merely because code was generated. Completion requires reproducible verification.

## Security and approval boundaries

- Never place access tokens, passwords, API keys, private keys, or personal documents in issues, comments, source files, logs, or chat.
- Authentication must use the official browser OAuth/device flow or a secure credential manager.
- Use least-privilege repository permissions.
- Do not disable tests, safety checks, or branch protections to make a task pass.
- Do not modify STUDY-MATE, Career Hub, BENXAUTOMATION, or any other repository from this task unless a separate task explicitly authorizes it.
- If an action has external, legal, financial, privacy, or irreversible consequences, stop and request explicit approval.

## Operating limitation

This contract provides a shared GitHub handoff protocol; it does not create a direct live connection or remote-control API between ChatGPT and Antigravity. Antigravity must be running and able to access this repository to execute queued work. ChatGPT can coordinate through GitHub Issues and review committed evidence, but cannot see Antigravity's local terminal unless its output is shared through the repository or conversation.
