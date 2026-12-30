# Sender preflight

For Continue, apply the [resume checks](../../omx-ownership/SKILL.md) to the original run. Never isolate it.

For fresh or next OMX transfers, inspect the destination checkout read-only for **every** authorized stage. Use session diagnostics for the canonical pointer, live owner and output paths. Another root’s live binding (including the sender’s) conflicts when required. Leave initialization and role routing to the receiver. Never use `omx ralplan preflight` for dispatch.

For Ultragoal also inspect `.omx/ultragoal/` despite binding conflicts. If nonempty, resolve the [archive helper](../../omx-ownership/SKILL.md#archive-helper) on that host and run `python3 "$helper"` from the checkout root. Refusal prevents reuse but alone proves no conflict. Only the receiver may archive a verified completed run.

For fresh and next transfers, choose placement in this order.

1. Stop on unclear ownership, unreadable or contradictory evidence, unexplained locks or conflicting placement instructions. For next, still verify acceptance of the predecessor independently.
2. **Automatically isolate without reconfirmation** for a verified binding conflict, an unfinished run occupying required paths, or completed goals missing aggregate evidence. Verify run state against both plan and ledger. For the missing aggregate case, require every planned goal to be complete with a matching `goal_completed` checkpoint and both `aggregateCompletion` and `aggregate_completed` absent. This applies even when the previous owner has exited. Preserve the original run untouched.
3. Stop on any other archive refusal. Otherwise reuse the safe checkout unless directed elsewhere.

## Automatic isolation

1. Verify worktree launch support and authority. Pin the agreed commit (default verified source HEAD). Record explicit required paths and hashes. Stop on uncertainty.
2. Create one [Paseo worktree](../../paseo-handoff/SKILL.md) or use `git worktree add -b <new-branch> <unused-path> <commit>` locally. Verify distinct resolved path, shared Git common directory and exact HEAD.
3. Apply only required binary diffs, staged with `git apply --index` then unstaged with `git apply`. Copy named untracked inputs and ignored plans without staging. Compare both diffs and source/destination hashes. Exclude secrets, locks, workflow state and unrelated edits.
4. Repeat preflight there, checking overrides and symlinks for shared storage. On drift, conflict or failure, stop and report the path. Never retry with another worktree or the source.
