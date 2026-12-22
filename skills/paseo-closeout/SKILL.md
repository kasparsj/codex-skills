---
name: paseo-closeout
description: Preview or close the current Paseo Git worktree workspace and remove its parent from Paseo only if no active workspaces remain. Use for Paseo cleanup, separate from PR merge or branch deletion.
---

# Paseo closeout

Treat a direct `$paseo-closeout` request as authorization for this workflow. Questions, previews and dry runs stay read-only. Respect a request to keep the project.

1. Call Paseo `inspect_workspace` without arguments. Require the current local daemon, matching PASEO_WORKSPACE_ID, worktree isolation and a projectId. Stop on ambiguous identity, local checkout, standalone directory or remote target.
2. Call `list_workspaces` with that projectId, includeBackground true and limit 100. Verify the same server and target. Count every other active workspace, including idle and hidden ones. Use `--last` only if the complete result contains exactly the target (totalCount 1, hasMore false) and parent cleanup is authorized. Otherwise omit it. Stop on failed or inconsistent reads.
3. From the worktree run `python3 <skill-directory>/scripts/closeout.py <projectId> [--last]` using the absolute installed script path. Review its preview and check for valuable ignored files or unfinished work. Stop on risks, warnings or mismatches. Never force, stash, commit, delete branches or manually remove files. For preview requests report the proposed actions and stop.
4. Explain that archiving ends this workspace's agents and terminals and may dispose of its owned worktree. The original project directory stays. As the final action repeat the preview command with `--queue`. Immediately finish the turn with the returned log path and queued status. The helper waits up to 90 seconds for this agent to become idle. A new user message cancels the pending check. Never claim completion from queueing.

The helper rechecks active workspaces before project removal. Paseo has no atomic delete-if-empty command. Avoid concurrent workspace creation during closeout. If the log reports a failure, inspect live state before any retry. Report workspace, worktree and project outcomes separately.
