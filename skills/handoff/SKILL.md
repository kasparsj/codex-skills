---
name: handoff
description: Hand off agreed implementation, review, investigation, or planning in Codex or Paseo. Choose between continuing here, supervised delegation, and starting a fresh conversation or agent.
license: MIT
---

# Handoff

## Choose the path

Use the latest user direction to identify the agreed next task. Preserve the scope of a review, investigation, or plan. Invoking `$handoff` alone requests path selection. Honor an explicitly requested path, host, or isolation mode. A fresh agent starts with a standalone brief.

Choose the destination and carry forward the workflow for the agreed task. When the user follows a recommendation for one named workflow with `$handoff`, use that workflow unless the user changes direction. If continuing here, load and follow its instructions through the agreed stop condition. If transferring, include the workflow name, scope, and stop condition in the brief and instruct the destination to load and follow it. If the workflow is unavailable, report the blocker before using a fallback and state what actually ran.

| Path | Choose when | Completion |
| --- | --- | --- |
| Continue here | Current context is useful and transfer would mainly add overhead. | Complete and verify the agreed task here. |
| Fresh subagent | A bounded task benefits from fresh context while this chat retains supervision and verification. | Review and verify the subagent's result here. |
| Fresh handoff | The next phase benefits from a new Codex chat or Paseo agent that receives the work and its follow-up. | Confirm dispatch and report that task execution remains pending. |

Check the dispatch tools before announcing the path. When the user leaves the destination open, prefer the current host's supported route. Use Paseo for a fresh handoff when its agent tools are available and Codex desktop chat tools are absent. Use either supported subagent route for supervised delegation. Honor an explicit new-chat request with a separate conversation, and verify that the chosen route can provide any requested independence. If no available route meets the request, return the ready-to-use brief and explain the blocker.

Unrelated history, abandoned approaches, or conflicting assumptions favor fresh context. State the chosen path and one short reason, then execute it without a confirmation round. If continuing here, perform and verify the authorized task directly and skip the transfer steps.

## Prepare the transfer

The current chat is the default source. Use an optional focus from the invocation to narrow the task. If the user identifies another conversation, retrieve its relevant evidence through the host's read tools. Use `read_thread` when available for Codex, or `get_agent_activity` for a verified Paseo agent and host. If the source cannot be read, report the blocker and identify the missing decisions. Ask one focused question only when the source or next action is materially ambiguous.

Prepare a standalone brief with the objective, deliverable, relevant decisions and constraints, remaining work, acceptance criteria, and verification steps. Distinguish confirmed results from hypotheses. Include only context needed for the task, and have the destination verify mutable state before relying on it. A source chat link is optional provenance.

For repository tasks, inspect the applicable instructions and Git state. Include the working directory, branch or detached HEAD, starting commit, relevant staged, unstaged, and untracked work, files to preserve, and ownership boundaries. Include exact verification commands when known. A delegated implementation must be bounded enough to complete without major unresolved product or architecture decisions; resolve those here first or hand off planning explicitly.

## Fresh subagent

1. **Dispatch.** For native Codex delegation, use the subagent tool with `fork_turns: "none"` and an installed role suited to the task (`executor` for implementation). For Paseo delegation, use the agent launch steps below. Pass the brief as the initial task. Tell the agent which checkout it shares or owns and which files it owns. Ask it to report `DONE`, `NEEDS_CONTEXT`, or `BLOCKED`, with findings or changed files, checks, and remaining issues.
2. **Supervise.** Keep assigned files free of concurrent parent edits. Supply context to the same agent using Codex `send_message` while it is running and `followup_task` after its turn ends, or Paseo `send_agent_prompt`. In Paseo, report that verification is pending and resume supervision when the completion notification arrives. If it remains blocked, review partial work and report outstanding criteria.
3. **Verify here.** Assess the result against the brief and acceptance criteria. For changes, compare the diff with the starting state, check that existing edits were preserved, and rerun key checks. For read-only work, check the supporting evidence and scope. Resume the same agent with actionable findings within scope, then verify again. Report criteria met and remaining gaps.

## Codex desktop chat

1. **Create.** Use the Codex desktop `create_thread` tool with the brief as its initial prompt and a short title. For project work, use `list_projects` to select the source project and host, or the explicitly requested destination. Default to the existing local checkout and verify it matches any branch, worktree, or uncommitted edits the brief depends on. Use a newly created chat and leave the source chat open for reference.
2. **Confirm dispatch.** Report the new chat's title and link or creation indicator. Use a compact status check to confirm receipt if available. The destination owns execution; distinguish successful handoff from completion of its task.

## Paseo agent

Only when the receiving agent will run `$ralplan` or `$ultragoal`, specify whether the run is new or resumed, include relevant evidence paths, and add the following to the brief. Leave the variable literal for the receiving shell.

> Check the workspace’s OMX session before writing. Preserve live bindings and existing workflow evidence. For a resume, verify the original session and evidence before continuing. For a new run with no established OMX binding, if OMX classifies the workspace pointer as `stale-dead` and your own `CODEX_THREAD_ID` is nonempty, prefix each relevant OMX command with `OMX_SESSION_ID="$CODEX_THREAD_ID"`. Try the requested runtime this way before considering fallback reviews. Never copy the sender’s ID or rewrite `session.json`. If bindings conflict or resume evidence is missing, report the blocker without starting a replacement run.

1. **Resolve placement.** Use `list_hosts` and `list_workspaces` when needed to identify the destination. Default to the current workspace if it matches the required checkout. Reuse a matching workspace or call `create_workspace` with `isolation: "local"` to adopt an existing checkout, or `isolation: "worktree"` when worktree isolation is requested. For a branch-off worktree, specify the verified base ref. Before launch, verify the agent can access any uncommitted inputs the brief depends on. Use the destination's verified `serverId`, paths, and `workspaceId` for remote work.
2. **Choose the launch settings.** Read `list_profiles`. In a Paseo chat, use `PASEO_AGENT_ID` and the source host with `get_agent_status` to read the live `snapshot.provider`, `snapshot.model` and `snapshot.currentModeId`. Apply these rules in order.
   - Honor a model explicitly requested by the user, including one selected through a named profile. An explicit model overrides the profile's model.
   - Otherwise inherit the verified source provider and model. Only use an automatically selected profile if its provider and model match the source and its notes fit the task. If none matches, launch with the source provider and model directly. Never change models just to match a profile's notes.
   - When there is no Paseo source, use the known source model if supported. If the source model is unknown, choose a fitting profile and disclose the selection. Use `list_providers`, `list_models` and `inspect_provider` as needed. If a required model is unavailable, report the blocker and return the brief without silently substituting another model.
   - Use a mode requested by the user or set through a named profile first. For the same provider, prefer the source's live mode over an automatically selected profile's mode. For other launches, use a supported mode from the destination provider or profile. Mode IDs are provider-specific.
3. **Launch.** Call `create_agent` with a short title, `provider/model`, the brief as `initialPrompt`, and the workspace and host when needed. Pass the chosen mode explicitly as `settings.modeId` alongside supported profile settings such as `settings.features`. Verify provider, model and mode availability on the destination for remote launches. If the live mode is unavailable and the user supplied no mode override, omit `settings.modeId` for a same-provider call scoped to the source agent so Paseo can inherit it. If the destination cannot preserve the required mode, stop and report the blocker. Default `notifyOnFinish` to `true` for supervised work and `false` for a dispatch-only handoff.
4. **Confirm dispatch.** Use `get_agent_status` on the returned agent ID and destination host to compare the launched provider, model and mode with the intended settings. Report the agent and workspace identifiers or link, the actual model and mode, and any mismatch or missing verification. Agent-scoped creation produces a child even in another workspace. If the user wants to detach it, that action is available in the Paseo UI. A fresh handoff ends at confirmed dispatch, while supervised delegation continues through verification.

If dispatch cannot be confirmed, report the blocker and return the standalone brief. Reconcile an ambiguous creation result before retrying.
