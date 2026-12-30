---
name: paseo-handoff
description: Hand off an agreed task to another Paseo agent with verified workspace and project ownership.
user-invocable: true
---

# Paseo handoff

For direct `$paseo-handoff`, fix the destination to Paseo and run [Workflow intent and Prepare the transfer](../handoff/SKILL.md) once. When routed from `$handoff`, start here with the prepared brief and placement decision. Read the adjacent [Paseo skill](../paseo/SKILL.md). Stop before creation if required instructions are unavailable. Reuse placement already verified during isolation. Use the same destination `serverId` throughout.

## Paseo workspace placement

Resolve paths and IDs on the destination host. Never use a local ID for another daemon.

1. **Check placement.** For automatic isolation, use the occupied checkout only to identify the project and base. An existing source workspace does not satisfy isolation. Otherwise inspect the current or original workspace as required by “Workflow intent”. Search `list_workspaces` by checkout, including background workspaces. Compare resolved paths exactly, since a path filter can include descendants. Check for an existing match across projects before creating anything. Stop on ambiguous matches or incomplete results.
2. **Resolve the Git owner.** For Git checkouts, identify the main checkout from the first entry of `git -C <checkout> worktree list --porcelain`. Match its resolved path to exactly one project in `paseo project ls --json` on that daemon. Confirm the checkout and project share the same resolved `git rev-parse --path-format=absolute --git-common-dir`. Use that project's `projectId`. A linked worktree can be registered as its own project, so neither the current workspace's ID nor a matching project name proves ownership. Stop on missing or conflicting ownership. If registering a new repository is authorized, register its main checkout first and verify it before adding worktrees.
3. **Create only when needed.** For authorized Git worktree creation, call `create_workspace` with `projectId`, `isolation: "worktree"`, the main checkout path and verified base ref. For an existing main checkout or prepared linked worktree without a workspace, pass the same `projectId`, `isolation: "local"` and the exact checkout path. Omitting the ID can create a duplicate project. Never retry without the ID. For an existing non-Git directory use local isolation without a Git project ID.
4. **Verify before launch.** Call `inspect_workspace` with the selected `workspaceId` on the intended server, including for reuse. Check server, workspace ID, resolved checkout, isolation and expected branch or revision. For Git also require the canonical `projectId` and matching Git common directory. A prepared linked worktree must report `worktree` after adoption. For automatic isolation, return the inspected workspace ID to steps 3–4 of [Automatic isolation](../handoff/references/omx.md#automatic-isolation) before launch. Verify required dirty inputs. On mismatch, report expected and actual IDs and paths and stop before `create_agent`. Leave registrations intact.

## Paseo agent

Finalize the brief with the inspected destination and verified inputs. For Continue, prefer `send_agent_prompt` to the verified original agent on that host. Check its workspace and confirm receipt. Never substitute another agent for a thread-bound run. For new agents:

1. **Choose the launch settings.** Read `list_profiles`. In a Paseo chat, use `PASEO_AGENT_ID` and the source host with `get_agent_status` to read the live `snapshot.provider`, `snapshot.model` and `snapshot.currentModeId`. Apply these rules in order.
   - Honor a model explicitly requested by the user, including one selected through a named profile. An explicit model overrides the profile's model.
   - Otherwise inherit the verified source provider and model. Only use an automatically selected profile if its provider and model match the source and its notes fit the task. If none matches, launch with the source provider and model directly. Never change models just to match a profile's notes.
   - When there is no Paseo source, use the known source model if supported. If the source model is unknown, choose a fitting profile and disclose the selection. Use `list_providers`, `list_models` and `inspect_provider` as needed. If a required model is unavailable, report the blocker and return the brief without silently substituting another model.
   - Use a mode requested by the user or set through a named profile first. For the same provider, prefer the source's live mode over an automatically selected profile's mode. For other launches, use a supported mode from the destination provider or profile. Mode IDs are provider-specific.
2. **Launch.** Call `create_agent` with a short `[Handoff]` title, `provider/model`, the brief as `initialPrompt`, and the selected `workspaceId`. Always pass the verified workspace ID to avoid implicit placement. Pass the chosen mode explicitly as `settings.modeId` alongside supported profile settings such as `settings.features`. Verify provider, model and mode availability on the destination for remote launches. If the live mode is unavailable and the user supplied no mode override, omit `settings.modeId` for a same-provider call scoped to the source agent so Paseo can inherit it. If the destination cannot preserve the required mode, stop and report the blocker. For independent transfers use `detached: true` when supported and `subscribe: false`. For supervision stay attached and subscribe.
3. **Confirm dispatch.** Use `get_agent_status` on the returned agent ID and destination host to compare the launched workspace, provider, model and mode with the intended settings. Report the agent and workspace identifiers or link, the actual model and mode, and any mismatch or missing verification. Compare `snapshot.labels["paseo.parent-agent-id"]` with the intended parent or verify its absence for detached agents. A fresh handoff ends at confirmed dispatch, while supervised delegation follows [Supervise](../handoff/SKILL.md#supervise).

If dispatch cannot be confirmed, report the blocker and return the standalone brief. Reconcile an ambiguous creation result before retrying.
