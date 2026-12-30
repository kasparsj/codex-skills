---
name: handoff
description: Hand off agreed implementation, review, investigation, or planning in Codex or Paseo. Choose between continuing here, supervised delegation, and starting a fresh conversation or agent.
license: MIT
---

# Handoff

## Workflow intent

Apply to both `$handoff` and `$paseo-handoff`. Parse a leading mode separately from the task, destination, profile and isolation. A new chat can carry a continuation. A new phase may run here. Respect explicit placement.

| Mode | Meaning |
| --- | --- |
| `fresh` | Start independent work in a fresh conversation or agent by default. Prior results are context only. Use a new run for any authorized workflow. |
| `continue` | Resume unfinished work. Prefer the verified original thread when available. Require the original checkpoint for a durable run. Never recreate it on failure. |
| `next` or `next phase` | Verify the accepted predecessor and begin only the authorized next stage. Link prior evidence and keep it intact. Use a distinct run if execution requires one. |

Reuse the current workspace by default. For fresh and next transfers, automatically isolate a verified OMX write conflict as described in “Sender preflight”. Explicit placement takes precedence. Continue always uses the original workspace and verified run. Never move a continuation to escape a conflict.

For both handoff commands, run “Sender preflight” during “Prepare the transfer” before choosing a workspace or dispatching. For Paseo, apply “Paseo workspace placement” to the selected route. Carry the verified workspace ID through launch without repeating creation.

Without a mode, infer intent from the agreed task. Keep numbered selections such as `1-5` as scope. Ask only if a material choice remains. For ordinary work without OMX, verify the actual work and inputs without requiring OMX artifacts.

For transfers, include the mode, workflow, authority and exclusions, stop condition, checkout and dirty inputs, remaining goals, blockers, next action, acceptance checks and verified artifacts with revision or hashes where available. For durable work add source host, workspace, agent, thread, OMX session, run, native goal and latest checkpoint and ledger references as applicable. Mark missing evidence explicitly. Treat source IDs as provenance only. Include the relevant ownership and reporting instructions verbatim for a receiver without access to this file. Require the receiver to recheck evidence before acting. A dispatch receipt proves delivery only.

## OMX ownership

**Ralplan role routing.** Check routing in the thread doing the work, independently of write ownership. When native `agent_type` routing is available, use installed OMX roles. Run `omx ralplan preflight --json` only when the native surface reports `role_routing_unavailable` **and** the workflow attempts adapted Ralplan roles, role-intent or consensus as defined by the installed Ralplan skill. On `unsupported_documented_leader_proof`, stop before using that adapted authority. Never simulate roles with prompt labels. The diagnostic alone cannot block native planning or Ultragoal bootstrap. Routing never grants write access.

Use existing native hooks and supported read-only session diagnostics. Verify workspace, current thread, canonical binding, owner and intended artifact paths before writes and again after a change of thread or owner. Reuse a verified same-thread binding. A different root thread needs its own proven scope. Respect child and fork lineage. Never infer authority from a shared checkout, inherited selector or brief. Never rewrite `session.json`.

For Continue, verify original identity, checkout and inputs, workflow state, latest checkpoint and remaining goals against durable evidence. For Ultragoal compare `.omx/ultragoal/brief.md`, `goals.json`, `ledger.jsonl` and a fresh native goal snapshot where applicable. Require supported resume authority and exclusive write ownership. If the goal is bound to another thread, return to that thread when authorized and supported or report the blocker. Missing, inconsistent or changed evidence blocks continuation. Never start a replacement run.

For new runs, check the requirements of every authorized stage in the receiving thread before the first write. For Ralplan followed by Ultragoal in that thread, verify Ultragoal readiness before planning and again before bootstrap. If blocked, stop before starting the chain. Planning-only requests need only Ralplan readiness. Preserve approved plans when execution is blocked.

- **Ralplan** — With an absent pointer, verify the receiving root thread owns an unused scope and has its own nonempty `CODEX_THREAD_ID`. Use `--session "$CODEX_THREAD_ID"` on Ralplan commands that support it. This selects a scope without creating a native binding.
- **Ultragoal bootstrap** — Require a verified live native binding for this thread and workspace. Neither explicit Ralplan selection nor an environment selector establishes it. If the pointer is absent or stale, report that native OMX session initialization and ownership verification are required. Never create the pointer manually or fall back to shared state.
- **Stale pointer recovery** — Only when OMX explicitly reports `stale-dead`, the receiving root thread has a verified nonempty `CODEX_THREAD_ID` and no binding exists, use `OMX_SESSION_ID="$CODEX_THREAD_ID"` per command where the writer supports this recovery. Exclude Ultragoal bootstrap, resumes, conflicting selectors and indeterminate owners. Keep selector expressions literal in briefs. Never copy a sender’s binding or export a selector globally.

For a **new Ultragoal run only**, an empty artifact directory or an absent one is ready after the ownership checks above. A completed aggregate run can also be reused as follows.

1. Before planning, run `python3 ~/.agents/skills/handoff/scripts/archive_completed.py` from the receiving checkout. This read-only check prints a digest for a completed run. Keep it with the checkout and binding evidence. Check for active or resumable workflows, competing writers and conflicting native goals separately. A digest alone grants no authority.
2. Only immediately before authorized bootstrap, reverify the same live binding, exclusive ownership, unchanged inputs and fresh native goal state. Run `python3 ~/.agents/skills/handoff/scripts/archive_completed.py --archive "$digest"` with the original digest. It locks the run, verifies copies of the three files in a unique sibling directory under `.omx/`, then clears only the verified originals. Report the archive link and digest.
3. Recheck ownership and empty output paths before ordinary bootstrap. Stop on any failure, drift, incomplete evidence, existing lock or concurrent writer. Preserve any copies and report their locations. Never force overwrite, clear a native goal, or archive for Continue, planning alone or an unauthorized execution stage.

Never write to shared state or recreate a missing resume session. Fail closed on ambiguous or changing ownership. Even with separate sessions, block writes to shared or occupied workflow artifacts unless isolation is proven. Preserve predecessor evidence and live writers. Report the exact conflict and what would establish safe ownership.

## Progress reporting

On Paseo, the Ultragoal leader reports through existing Progress tools. Use `progress_show` first. Identify the worktree and run using a short verified session and run reference in the subtitle. Reuse the matching active panel. Start one only when there is no competing active run. If ownership is unclear, leave the panel untouched and report the gap in chat.

- At goal activation, match a ticket by stable run and goal ID before adding one. Recheck after interruptions or uncertain replies. Update that ticket on phase changes and use the ticker for current activity.
- Mark blockers as blocked with the concrete reason. On recovery reconcile against the verified ledger and resume the same ticket. Link verified evidence through activity or deliverables once, without private payloads.
- Mark done only after the corresponding checkpoint. Finish only after the final gate and confirmed completion of the whole panel’s work. For a shared parent job update only the assigned ticket.
- Progress is visibility only. Missing tools or failed reporting must not change workflow state, trigger duplicate execution or substitute for verification.

## Choose the path

Use the latest user direction to identify the agreed next task. Preserve the scope of a review, investigation, or plan. Invoking `$handoff` alone requests path selection. Honor an explicitly requested path, host, or isolation mode. A fresh agent starts with a standalone brief.

Choose the destination and carry forward the workflow for the agreed task. When the user follows a recommendation for one named workflow with `$handoff`, use that workflow unless the user changes direction. If continuing here, load and follow its instructions through the agreed stop condition. If transferring, include the workflow name, scope, and stop condition in the brief and instruct the destination to load and follow it. If the workflow is unavailable, report the blocker before using a fallback and state what actually ran.

| Path | Choose when | Completion |
| --- | --- | --- |
| Continue here | Current context is useful and transfer would mainly add overhead. | Complete and verify the agreed task here. |
| Fresh subagent | A bounded task benefits from fresh context while this chat retains supervision and verification. | Review and verify the subagent's result here. |
| Fresh handoff | The next phase benefits from a new Codex chat or Paseo agent that receives the work and its follow-up. | Confirm dispatch and report that task execution remains pending. |

Check the dispatch tools before announcing the path. When the user leaves the destination open, prefer the current host's supported route. Use Paseo for a fresh handoff when its agent tools are available and Codex desktop chat tools are absent. Use either supported subagent route for supervised delegation. Honor an explicit new-chat request with a separate conversation, and verify that the chosen route can provide any requested independence. If no available route meets the request, return the ready-to-use brief and explain the blocker.

Unrelated history, abandoned approaches, or conflicting assumptions favor fresh context. State the chosen path and one short reason, then execute it without a confirmation round. If continuing here, apply the selected intent and ownership checks, then perform and verify the authorized task directly and skip the transfer steps.

## Prepare the transfer

The current chat is the default source. Use an optional focus from the invocation to narrow the task. If the user identifies another conversation, retrieve its relevant evidence through the host's read tools. Use `read_thread` when available for Codex, or `get_agent_activity` for a verified Paseo agent and host. If the source cannot be read, report the blocker and identify the missing decisions. Ask one focused question only when the source or next action is materially ambiguous.

Prepare a standalone brief with the objective, deliverable, relevant decisions and constraints, remaining work, acceptance criteria, and verification steps. Distinguish confirmed results from hypotheses. Include only context needed for the task, and have the destination verify mutable state before relying on it. A source chat link is optional provenance.

Identify the source of each stop condition in the brief. Preserve explicit user constraints and applicable workflow requirements. Keep sender diagnostics separate from instructions. Never turn a sender assumption or incidental failure into a receiver requirement. Tell the receiver to check inherited workflow conditions against the rules and capabilities in its own thread, retain user constraints, and correct misapplied diagnostics without asking for renewed approval.

For repository tasks, inspect the applicable instructions and Git state. Include the working directory, branch or detached HEAD, starting commit, relevant staged, unstaged, and untracked work, files to preserve, and ownership boundaries. Include exact verification commands when known. A delegated implementation must be bounded enough to complete without major unresolved product or architecture decisions; resolve those here first or hand off planning explicitly.

### Sender preflight

For a fresh or next-phase transfer starting a new OMX run, check the proposed checkout on the destination host read-only. Check ownership and output paths for every authorized stage, including Ultragoal after Ralplan. Never run or prescribe `omx ralplan preflight` as a dispatch or ownership check. For Continue use the original run checks under “OMX ownership”. Skip this preflight for work without OMX.

1. Use supported session diagnostics to check the canonical pointer, live owner and intended write paths. A live binding held by another root, including the sender, blocks a new root that needs that binding. A separate owner record or session selector cannot transfer it. Leave thread initialization, binding verification for the new thread and role routing to the receiver.
2. For a new Ultragoal run, also check the checkout-wide `.omx/ultragoal/` even if the binding conflicts. If present and nonempty, run `python3 ~/.agents/skills/handoff/scripts/archive_completed.py` there from the checkout root without `--archive`. Refusal blocks reuse. A completed run still requires the receiver’s archive checks. Never archive during dispatch.
3. **Choose placement.** Reuse a safe checkout unless explicit placement requires otherwise. A confirmed incompatible live owner or a verified unfinished run occupying required output paths triggers automatic isolation for fresh and next transfers without another confirmation. Verify unfinished goals against the plan and ledger. Archive refusal alone proves no such conflict. Unknown ownership, inconsistent evidence, unreadable state or an unexplained lock stops dispatch even if another conflict is confirmed. If the user pinned the occupied checkout or prohibited isolation, report the conflict and stop.

### Automatic isolation

1. Before creating anything, verify the destination can launch in a separate Git worktree. Pin the agreed base commit (default to the verified source HEAD). Record paths and hashes for required plans and task-specific staged, unstaged and untracked inputs. Stop if the base, input scope or transfer authority is unclear.
2. Create one new worktree at that commit using “Paseo workspace placement” for Paseo or `git worktree add -b <unique-branch> <unused-path> <commit>` for a supported local Codex destination. Verify the distinct resolved path, common Git directory and exact HEAD. Never reset an existing branch or reuse the blocked checkout.
3. Reproduce only required changes against the verified base. For tracked edits, apply scoped binary diffs in order, first the staged diff with `git apply --index`, then the unstaged diff with `git apply`. Verify both diffs and recheck input hashes against the source. Include required ignored plans by explicit path. Never copy session state, goal storage, locks, secrets or unrelated edits. Leave source files and workflow ownership intact.
4. Repeat sender preflight in the new checkout before launch. Verify independent OMX state and output paths, including any overrides or symlinks. On drift, shared storage, another conflict or failed verification, stop and report the created path. Never create a chain of worktrees or fall back to the source.

For every transfer, include the placement reason, destination path, branch, revision and input evidence in the brief and report the selected workspace on dispatch. Always require the receiver to repeat “OMX ownership” checks before writing, even after a clean preflight.

## Fresh subagent

1. **Dispatch.** For native Codex delegation, use the subagent tool with `fork_turns: "none"` and an installed role suited to the task (`executor` for implementation). For Paseo delegation, use the agent launch steps below. Pass the brief as the initial task. Tell the agent which checkout it shares or owns and which files it owns. Ask it to report `DONE`, `NEEDS_CONTEXT`, or `BLOCKED`, with findings or changed files, checks, and remaining issues.
2. **Supervise.** Keep assigned files free of concurrent parent edits. Supply context to the same agent using Codex `send_message` while it is running and `followup_task` after its turn ends, or Paseo `send_agent_prompt`. In Paseo, report that verification is pending and resume supervision when the completion notification arrives. If it remains blocked, review partial work and report outstanding criteria.
3. **Verify here.** Assess the result against the brief and acceptance criteria. For changes, compare the diff with the starting state, check that existing edits were preserved, and rerun key checks. For read-only work, check the supporting evidence and scope. Resume the same agent with actionable findings within scope, then verify again. Report criteria met and remaining gaps.

## Codex desktop chat

1. **Create.** Use the Codex desktop `create_thread` tool with the brief as its initial prompt and a short title. For project work, use `list_projects` to select the source project and host, or the explicitly requested destination. Target the exact checkout selected for the transfer and verify it matches any branch, worktree, or uncommitted edits the brief depends on. Use a newly created chat and leave the source chat open for reference.
2. **Confirm dispatch.** Report the new chat's title and link or creation indicator. Use a compact status check to confirm receipt if available. The destination owns execution; distinguish successful handoff from completion of its task.

## Paseo workspace placement

Apply this before dispatch for both `$handoff` and `$paseo-handoff`. Resolve paths and IDs on the destination host. Never use a local ID for another daemon.

1. **Check placement.** For automatic isolation, use the occupied checkout only to identify the project and base. An existing source workspace does not satisfy isolation. Otherwise inspect the current or original workspace as required by “Workflow intent”. Search `list_workspaces` by checkout, including background workspaces. Compare resolved paths exactly, since a path filter can include descendants. Check for an existing match across projects before creating anything. Stop on ambiguous matches or incomplete results.
2. **Resolve the Git owner.** For Git checkouts, identify the main checkout from the first entry of `git -C <checkout> worktree list --porcelain`. Match its resolved path to exactly one project in `paseo project ls --json` on that daemon. Confirm the checkout and project share the same resolved `git rev-parse --path-format=absolute --git-common-dir`. Use that project's `projectId`. A linked worktree can be registered as its own project, so neither the current workspace's ID nor a matching project name proves ownership. Stop on missing or conflicting ownership. If registering a new repository is authorized, register its main checkout first and verify it before adding worktrees.
3. **Create only when needed.** For authorized Git worktree creation, call `create_workspace` with `projectId`, `isolation: "worktree"`, the main checkout path and verified base ref. For an existing main checkout or prepared linked worktree without a workspace, pass the same `projectId`, `isolation: "local"` and the exact checkout path. Omitting the ID can create a duplicate project. Never retry without the ID. For an existing non-Git directory use local isolation without a Git project ID.
4. **Verify before launch.** Call `inspect_workspace` with the selected `workspaceId` on the intended server, including for reuse. Check server, workspace ID, resolved checkout, isolation and expected branch or revision. For Git also require the canonical `projectId` and matching Git common directory. A prepared linked worktree must report `worktree` after adoption. For automatic isolation, complete the input transfer and repeat preflight in the inspected worktree. Verify required dirty inputs. On mismatch, report expected and actual IDs and paths and stop before `create_agent`. Leave registrations intact.

## Paseo agent

1. **Resolve placement.** Follow “Paseo workspace placement” above. For remote work use the verified destination `serverId`, paths and `workspaceId`.
2. **Choose the launch settings.** Read `list_profiles`. In a Paseo chat, use `PASEO_AGENT_ID` and the source host with `get_agent_status` to read the live `snapshot.provider`, `snapshot.model` and `snapshot.currentModeId`. Apply these rules in order.
   - Honor a model explicitly requested by the user, including one selected through a named profile. An explicit model overrides the profile's model.
   - Otherwise inherit the verified source provider and model. Only use an automatically selected profile if its provider and model match the source and its notes fit the task. If none matches, launch with the source provider and model directly. Never change models just to match a profile's notes.
   - When there is no Paseo source, use the known source model if supported. If the source model is unknown, choose a fitting profile and disclose the selection. Use `list_providers`, `list_models` and `inspect_provider` as needed. If a required model is unavailable, report the blocker and return the brief without silently substituting another model.
   - Use a mode requested by the user or set through a named profile first. For the same provider, prefer the source's live mode over an automatically selected profile's mode. For other launches, use a supported mode from the destination provider or profile. Mode IDs are provider-specific.
3. **Launch.** Call `create_agent` with a short title, `provider/model`, the brief as `initialPrompt`, and the selected `workspaceId`. Always pass the verified workspace ID to avoid implicit placement. Pass the chosen mode explicitly as `settings.modeId` alongside supported profile settings such as `settings.features`. Verify provider, model and mode availability on the destination for remote launches. If the live mode is unavailable and the user supplied no mode override, omit `settings.modeId` for a same-provider call scoped to the source agent so Paseo can inherit it. If the destination cannot preserve the required mode, stop and report the blocker. Use the installed tool’s notification option (`subscribe` when available), enabled for supervision and disabled for dispatch-only transfers.
4. **Confirm dispatch.** Use `get_agent_status` on the returned agent ID and destination host to compare the launched workspace, provider, model and mode with the intended settings. Report the agent and workspace identifiers or link, the actual model and mode, and any mismatch or missing verification. Verify parentage separately from workspace placement. Use the supported detached option for an independent handoff when available. Keep supervised agents attached. A fresh handoff ends at confirmed dispatch, while supervised delegation continues through verification.

If dispatch cannot be confirmed, report the blocker and return the standalone brief. Reconcile an ambiguous creation result before retrying.
