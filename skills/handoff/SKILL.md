---
name: handoff
description: Continue agreed work here, delegate with supervision, or transfer it to a fresh Codex chat or Paseo agent.
license: MIT
---

# Handoff

## Workflow intent

For either command, parse the leading mode separately from destination, host, profile and isolation. Infer missing intent from the latest agreement. Preserve numbered scope such as `1-5`. Ask only about consequential ambiguity.

- **fresh** starts independent work in a new conversation or agent by default. Prior results supply context. Start a new run for authorized workflows.
- **continue** resumes unfinished work in its original workspace, preferably in the verified original thread. Require the original checkpoint for durable work. Never recreate or relocate a blocked run.
- **next** or **next phase** verifies the accepted predecessor, preserves its evidence and starts only the authorized next stage. Use a distinct run when needed.

Carry forward the agreed workflow, including a single recommendation followed by `$handoff`. Preserve the user’s authority, exclusions and stop condition. Review, investigation and planning stay within their scope. Report unavailable workflows before any fallback and say what actually ran.

For Ultragoal on Paseo, the leader follows [progress reporting](../paseo-handoff/references/ultragoal-progress.md). Include these rules verbatim in the brief if the receiver lacks access. If reporting is unavailable, note the gap in chat and continue.

## Choose the path

`$handoff` alone selects a path. Honor explicit placement and supervision. Check available tools and required independence first. Prefer the current host, using Paseo for fresh transfers when Codex desktop tools are absent. State the choice and one reason, then proceed without reconfirmation.

- **Continue here** when context helps and transfer adds little. Load the workflow. For OMX, verify [ownership](../omx-ownership/SKILL.md) before writes. Execute and verify here. Skip transfer steps.
- **Supervise** a bounded assignment when fresh context helps but this chat owns verification.
- **Transfer** to a separate conversation for explicit new-chat requests or when prior assumptions would distract. The destination owns execution and follow-up.

## Prepare the transfer

Use this conversation unless directed elsewhere. Retrieve another source with `read_thread` or `get_agent_activity` on the verified agent and host. Report inaccessible decisions. Resolve major implementation choices before delegation or transfer planning if authorized.

Prepare one standalone brief with:

- Mode, objective, deliverable, workflow to load, scope, constraints and the source of each stop condition.
- Confirmed decisions and results, hypotheses, failed approaches and why, blockers, remaining work, next action, acceptance criteria and known check commands.
- For repositories, inspect applicable instructions and Git state. Record source and destination paths, placement reason, branch or detached HEAD, revision, relevant staged, unstaged and untracked inputs, hashes where useful, file ownership and edits to preserve.
- For durable work, include available host, workspace, agent, thread, session, run, native goal, checkpoint and ledger references. Mark missing evidence. IDs supply provenance only.

Tell the receiver to recheck mutable evidence, permissions and local workflow requirements before acting. Separate sender diagnostics from user constraints. Correct mistaken diagnostics without requesting renewed approval.

Reuse a safe checkout by default. **Only for OMX**, apply [Sender preflight](references/omx.md) before selecting placement. For verified conflicts follow automatic isolation there. For OMX writes require [ownership verification](../omx-ownership/SKILL.md) in the receiving thread even after clean preflight. Include applicable ownership instructions verbatim if the receiver lacks access. For ordinary work verify inputs directly.

## Dispatch

After placement and before sending on any route, finalize the brief with the verified destination, revision and input evidence. For Continue, send to the verified original thread when available. If bound to it and unreachable, report the blocker.

- **Paseo** — use [Paseo workspace placement and launch](../paseo-handoff/SKILL.md) once. Carry any workspace ID verified during isolation through launch. Follow supervision below for attached assignments.
- **Codex desktop** — for project work use `list_projects` to verify host, project and exact checkout including required dirty inputs. Use `create_thread` with a short title and the brief. Leave the source open. Report the title, workspace and link or creation indicator. Check receipt when supported.
- **Native supervised agent** — use `fork_turns: "none"`, an appropriate installed role (`executor` for implementation) and the brief. Request `DONE`, `NEEDS_CONTEXT` or `BLOCKED` with findings, changes, checks and gaps.

For independent transfers stop at confirmed dispatch and report execution pending. If no route fits or dispatch is unconfirmed, explain the blocker and return the brief. Reconcile uncertain creation before retrying.

## Supervise

Avoid concurrent edits to assigned files. Resume the same agent with context or findings via `send_message` while running, `followup_task` when idle, or `send_agent_prompt` on Paseo. On Paseo report pending verification and resume on notification.

Check findings against scope and evidence. Compare changes with starting state, verify existing edits survived and rerun key checks. Repeat for in-scope fixes. Report verified criteria, partial results and remaining blockers.
