---
name: paseo-closeout
description: Preview or close the current Paseo Git worktree workspace and remove its parent from Paseo only if no active workspaces remain. Use for Paseo cleanup, separate from PR merge or branch deletion.
---

# Paseo closeout

Treat a direct `$paseo-closeout` request as authorization for this workflow. Questions, previews and dry runs stay read-only. Respect a request to keep the project.

1. Call Paseo `inspect_workspace` without arguments. Require the current local daemon, matching PASEO_WORKSPACE_ID, worktree isolation and a projectId. Stop on ambiguous identity, local checkout, standalone directory or remote target.
2. Call `list_workspaces` with that projectId, includeBackground true and limit 100. Verify the same server and target. Count every other active workspace, including idle and hidden ones. Use `--last` only if the complete result contains exactly the target (totalCount 1, hasMore false) and parent cleanup is authorized. Otherwise omit it. Stop on failed or inconsistent reads.
3. From the worktree run `python3 <skill-directory>/scripts/closeout.py <projectId> [--last]` using the absolute installed script path. Review its preview and check for valuable ignored files or unfinished work. Stop other writers before closeout. Stop on risks, warnings or mismatches. Never force, stash, commit, delete branches or manually remove files. For preview requests report the proposed actions and stop.
4. Explain that archiving ends this workspace's agents and terminals and may dispose of its owned worktree. The original project directory stays. As the final action repeat the preview command with `--queue`. Immediately finish the turn with the returned log path, queued status and backup location if applicable. The helper waits up to 90 seconds for this agent to become idle. A new user message cancels the pending check. Never claim completion from queueing.

The helper rechecks active workspaces before project removal. Paseo has no atomic delete-if-empty command. Avoid concurrent workspace creation during closeout. If the log reports a failure, inspect live state before any retry. Report workspace, worktree and project outcomes separately.

## Misregistered worktrees

If the helper reports that a worktree is its own project root, stop. Compare the first entry of `git worktree list --porcelain` with `paseo project ls --json` on the same daemon. Report the workspace ID, registered project ID and path, and the main checkout and its project ID if uniquely identified. Never substitute another project ID, reassign a workspace or queue cleanup to bypass the mismatch. Registration repair is a separate task.

## Explicit workspace preview

When the user requests a read-only preview of another local worktree, use the explicit target in Paseo's workspace inspection and verify the host, project, worktree path and complete sibling list. Then run `python3 <skill-directory>/scripts/closeout.py <projectId> --preview-workspace <workspaceId> [--last]` from outside the target. The helper resolves the target from the local daemon and verifies its Git checkout. This path is preview-only and rejects `--queue`. Queued closeout continues to require the verified calling agent in its own worktree. Never spoof caller identity.

## OMX preservation

Preview checks the root `.omx-state-locks.identity.json` against its directory and probes the native mutexes without changing files. Active leases, unknown entries, identity mismatches and unrelated Git changes block closeout. Never bypass these checks or manually remove the locks.

On Darwin APFS, version 2 markers record a persistent volume UUID, directory inode and nanosecond birth time. The helper reads these from a pinned directory and validates the volume's persistent object ID capability. Live descriptors and device/inode checks still protect against changes during closeout. Legacy device/inode markers on Darwin require an exact live match and both the marker and directory must have been born after the current boot. An older or mismatched marker lacks independent persistent volume evidence and blocks closeout. Never infer continuity from timestamps or inode alone, or rewrite an ambiguous marker. Linux retains existing device/inode validation.

After idle, the worker copies the entire root `.omx/` (including ignored evidence) to a private directory under `~/.paseo/closeout-backups/` and verifies file hashes. Links are preserved as links. Check separately for valuable external link targets and other ignored data. The log gives the exact backup path. Backups can contain sensitive state and are retained locally.

When validated untracked locks would block Git, the worker holds the mutexes and moves their namespace and marker into the backup for archival. It requires a clean Git status before calling Paseo. The worker rechecks caller activity after final validation, immediately before archive. If the original pinned worktree remains, it restores the locks unless the paths were recreated. A changed root or restoration conflict preserves the remaining locks in the backup. On failure check the log and backup before retrying.
