---
name: omx-ownership
description: Verify write ownership and recover completed run storage before Ralplan or Ultragoal writes, including resumes.
---

# OMX ownership

**Ralplan role routing.** Check routing in the thread doing the work, independently of write ownership. When native `agent_type` routing is available, use installed OMX roles. Run `omx ralplan preflight --json` only when the native surface reports `role_routing_unavailable` **and** the workflow attempts adapted Ralplan roles, role-intent or consensus as defined by the installed Ralplan skill. On `unsupported_documented_leader_proof`, stop before using that adapted authority. Never simulate roles with prompt labels. The diagnostic alone cannot block native planning or Ultragoal bootstrap. Routing never grants write access.

Use existing native hooks and supported read-only session diagnostics. Verify workspace, current thread, canonical binding, owner and intended artifact paths before writes and again after a change of thread or owner. Reuse a verified same-thread binding. A different root thread needs its own proven scope. Respect child and fork lineage. Never infer authority from a shared checkout, inherited selector or brief. Never rewrite `session.json`.

For a resume, verify original identity, checkout and inputs, workflow state, latest checkpoint and remaining goals against durable evidence. For Ultragoal compare `.omx/ultragoal/brief.md`, `goals.json`, `ledger.jsonl` and a fresh native goal snapshot where applicable. Require supported resume authority and exclusive write ownership. If the goal is bound to another thread, return to that thread when authorized and supported or report the blocker. Missing, inconsistent or changed evidence blocks continuation. Never start a replacement run.

For new runs, check the requirements of every authorized stage in the receiving thread before the first write. For Ralplan followed by Ultragoal in that thread, verify Ultragoal readiness before planning and again before bootstrap. If blocked, stop before starting the chain. Planning-only requests need only Ralplan readiness. Preserve approved plans when execution is blocked.

- **Ralplan** — With an absent pointer, verify the receiving root thread owns an unused scope and has its own nonempty `CODEX_THREAD_ID`. Use `--session "$CODEX_THREAD_ID"` on Ralplan commands that support it. This selects a scope without creating a native binding.
- **Ultragoal bootstrap** — Require a verified live native binding for this thread and workspace. Neither explicit Ralplan selection nor an environment selector establishes it. If the pointer is absent or stale, report that native OMX session initialization and ownership verification are required. Never create the pointer manually or fall back to shared state.
- **Stale pointer recovery** — Only when OMX explicitly reports `stale-dead`, the receiving root thread has a verified nonempty `CODEX_THREAD_ID` and no binding exists, use `OMX_SESSION_ID="$CODEX_THREAD_ID"` per command where the writer supports this recovery. Exclude Ultragoal bootstrap, resumes, conflicting selectors and indeterminate owners. Keep selector expressions literal in briefs. Never copy a sender’s binding or export a selector globally.

## Archive helper

On the target host, set `helper` to the absolute path of [archive_completed.py](scripts/archive_completed.py) relative to this loaded skill’s directory. Run from the target checkout root. Stop if the helper is unavailable.

For a **new Ultragoal run only**, an empty artifact directory or an absent one is ready after the ownership checks above. A completed aggregate run can also be reused as follows.

1. Before planning, run `python3 "$helper"`. This read-only check prints a digest for a completed run. Keep it with the checkout and binding evidence. Check for active or resumable workflows, competing writers and conflicting native goals separately. A digest alone grants no authority.
2. Only immediately before authorized bootstrap, reverify the same live binding, exclusive ownership, unchanged inputs and fresh native goal state. Run `python3 "$helper" --archive "$digest"` with the original digest. It locks the run, verifies copies of the three files in a unique sibling directory under `.omx/`, then clears only the verified originals. Report the archive link and digest.
3. Recheck ownership and empty output paths before ordinary bootstrap. Stop on any failure, drift, incomplete evidence, existing lock or concurrent writer. Preserve any copies and report their locations. Never force overwrite, clear a native goal, or archive for Continue, planning alone or an unauthorized execution stage.

Never write to shared state or recreate a missing resume session. Fail closed on ambiguous or changing ownership. Even with separate sessions, block writes to shared or occupied workflow artifacts unless isolation is proven. Preserve predecessor evidence and live writers. Report the exact conflict and what would establish safe ownership.
