# Paksh: for any coding agent

1. Read `C:\paksh_project\paksh-coordination\OPERATIONS.md`: roles, what is running, rules against collisions, open assignments.
2. Read `CLAUDE.md`: the product, the invariants, the parts that break easily, the commands. It applies to every agent, not only Claude.

**Roles (owner's decision, 26 December 2026).** Claude Code is the only implementer. Codex is the independent reviewer and stays read-only. The owner, Ambuj Ank Pathak, decides on product, editorial policy, money and deployment.

**Without the owner's explicit word, never:** commit, merge or push to `main` (the update cycle's own `_site` commits are the only standing exception), change the live database, the schedule or a Windows task, delete files, branches, worktrees or backups, spend money, change files of the frozen Option B test. Never open or print key files.

**The lock `.pipeline.lock` covers only its own folder.** It proves nothing about other worktrees; see `CLAUDE.md`.

Facts are kept in one place. If a document and the code disagree, trust the code and report the document.
