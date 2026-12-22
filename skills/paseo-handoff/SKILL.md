---
name: paseo-handoff
description: Hand off an agreed task to another Paseo agent with verified workspace and project ownership.
user-invocable: true
---

# Paseo handoff

Use Paseo as the destination. Read the adjacent [handoff skill](../handoff/SKILL.md) and the [Paseo skill](../paseo/SKILL.md). Apply “Workflow intent”, “OMX ownership” and “Progress reporting” from handoff. Preserve the requested mode, scope, profile, host, isolation and stop condition. If the shared placement instructions are unavailable, stop before creating a workspace or agent.

1. Follow “Prepare the transfer” in handoff. Include failed approaches, what ruled them out and the next action. Give a fresh agent enough context to work independently.
2. Follow “Paseo workspace placement” in handoff before launch. Honor “Sender preflight” placement. Automatically isolate verified fresh or next conflicts unless explicit placement forbids it. Keep Continue in its original workspace. For authorized Git worktree creation or adoption, pass the verified canonical `projectId` and check the returned workspace with `inspect_workspace` before dispatch.
3. Follow “Paseo agent” in handoff for profile selection, launch and confirmation. Read `list_profiles` and the profile notes before selecting settings. Pass the verified `workspaceId` and use a short `[Handoff]` title. Verify the actual parent relationship using the Paseo skill and report it accurately.

For a fresh transfer, return the agent and workspace after confirming dispatch. Execution remains pending. For supervised work, follow the shared supervision and verification steps.
