# Paksh: for any coding agent

1. Read `C:\paksh_project\paksh-coordination\OPERATIONS.md`: roles, what is running, rules against collisions, open assignments.
2. Read `CLAUDE.md`: the product, the invariants, the parts that break easily, the commands. It applies to every agent, not only Claude.

**Roles (owner's decision, 26 December 2026).** Claude implements. Codex reviews and stays read-only unless the owner says otherwise. The owner decides on product, editorial policy, money and deployment.

**Never:** commit to `main` (the next update cycle publishes it), run a pipeline script in the production folder while a cycle runs, open key files, change files of the frozen Option B test, delete branches, worktrees or backups.

Facts are kept in one place. If a document and the code disagree, trust the code and report the document.
