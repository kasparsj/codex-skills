# Codex Skills

Use Codex to audit repositories, triage feedback, take a GitHub issue from selection through PR review, or hand work off to a fresh agent or chat. Invoke individual skills in Codex.

## Install the interactive skills

With Node.js 22.20 or later, install all skills for Codex.

```bash
npx skills add kasparsj/codex-skills --skill '*' -a codex -g
```

Omit `-g` for a project-only install. [Skills CLI reference](https://github.com/vercel-labs/skills/blob/main/docs/commands.md#skills-add)

See the [shared macOS and Ubuntu skill restore guide](docs/skill-restore.md) for the installed skill inventory and recovery sources.

In a Codex chat, replace `owner/repo` with your repository and try `$next-issue owner/repo --rank`. This returns a shortlist and a recommended issue without writing to GitHub.

## Interactive GitHub skills

`next-issue` → `plan-pr` → `implement-plan` → `pr-closeout`

Start at the step you need. The write behavior below applies to the examples shown.

| Skill | Example | Result and GitHub writes |
| --- | --- | --- |
| [`next-issue`](skills/next-issue/SKILL.md) | `$next-issue owner/repo --rank` | Ranks open issues and recommends an eligible candidate. Read-only. |
| [`plan-pr`](skills/plan-pr/SKILL.md) | `$plan-pr https://github.com/owner/repo/issues/42` | Plans an issue or written brief and opens a draft PR. Add `--local` to keep the plan in the checkout. |
| [`implement-plan`](skills/implement-plan/SKILL.md) | `$implement-plan https://github.com/owner/repo/pull/43` | Implements and verifies a plan, publishes the implementation PR, and moves the linked issue into review. Add `--local` to work in the checkout. |
| [`pr-closeout`](skills/pr-closeout/SKILL.md) | `$pr-closeout https://github.com/owner/repo/pull/43` | Checks CI, approvals, and stack dependencies. Read-only by default. Add `--merge` to merge a ready PR and reconcile its linked issue. |

Before code review, run [`$pr-necessity owner/repo#43`](skills/pr-necessity/SKILL.md) to check whether the change is worth building. This optional, read-only review returns one verdict with evidence and the smallest justified next step. Possible verdicts are KEEP, REDUCE, DEFER and DROP.

`next-issue --review` requires [ECC’s `issue-review` skill](https://github.com/affaan-m/ecc/blob/main/skills/issue-review/SKILL.md), installed separately.

## Improve a repository

`$improve owner/repo` audits a pinned GitHub revision and returns up to three issue drafts. It checks open and closed issues and pull requests, including drafts, for overlap. Each proposed issue includes source evidence and testable acceptance criteria. A run can defer findings when evidence or review is incomplete.

Improve uses Python 3.10+, Git and a configured independent reviewer. Its bundled helper makes read-only GitHub requests. See the [skill](skills/improve/SKILL.md) and [reviewer setup](skills/improve/references/helper.md).

## Feedback and handoff skills

| Skill | Example | When to use it |
| --- | --- | --- |
| [`client-feedback-triage`](skills/client-feedback-triage/SKILL.md) | `$client-feedback-triage Draft issue changes from the feedback below.` | Check feedback against the codebase and existing issues, then draft a change set for review. Publishing requires authorization. |
| [`handoff`](skills/handoff/SKILL.md) | `$handoff Implement the agreed CSV export change.` | Continue here, delegate with parent verification, or hand the next step to a fresh Codex chat or Paseo agent. Also supports review, investigation, and planning. |
| [`paseo-handoff`](skills/paseo-handoff/SKILL.md) | `$paseo-handoff fresh Implement the agreed change.` | Use Paseo with the shared handoff rules and verify Git project ownership before dispatch. |
| [`paseo-closeout`](skills/paseo-closeout/SKILL.md) | `$paseo-closeout preview` | Check workspace identity and preservation requirements before archiving. |

Install `handoff` with its references. For OMX workflows install [omx-ownership](skills/omx-ownership/SKILL.md) with its script alongside it. OMX ownership checks can also run independently of handoff. For Paseo, install the Paseo app or CLI and its `paseo` skill first, then put this repository’s `paseo-handoff` alongside them. When restoring the historical skill inventory, install these current handoff skills and `paseo-closeout` last.

Use `$handoff` with “Codex desktop chat” or “Paseo agent in a worktree” to choose a destination explicitly. When the choice is open, the skill can use Paseo even when Codex desktop chat tools are unavailable. A fresh handoff completes when dispatch is confirmed. If no route meets the request, the skill returns a ready-to-use brief.

Use `$handoff fresh` for independent work, `$handoff continue` to resume verified unfinished work, or `$handoff next` to start the next authorized phase. Choose the destination separately.

Both handoff commands reuse a safe checkout by default. For fresh and next transfers, a verified OMX ownership conflict or unfinished run blocking required outputs automatically selects a new Git worktree. The sender verifies the base and required inputs before launch. Uncertain ownership or a conflict with explicit placement stops dispatch. Continue stays in the original workspace.

### Global routing for OMX and Paseo

To apply these rules across chats, copy the following into your global Codex instructions. The example uses global paths. For project-only installs, use the project’s own [handoff](skills/handoff/SKILL.md) and [ownership](skills/omx-ownership/SKILL.md) paths in project instructions. The archive helper travels with the ownership skill. Skills installation alone does not update global instructions. These rules guide the agent and do not enforce runtime isolation.

```markdown
- Explicit requests win. Handle routine work directly. Resolve consequential ambiguity first, using `$deep-interview` for structured clarification. Use independent review when requested or warranted by risk.
- For multi-phase projects, use GSD for roadmap and phase sequencing. For substantial authorized implementation needing critique and durable execution, use non-interactive `$ralplan` for the selected plan and critique, then `$ultragoal` for execution, verification and checkpoints. Carry authorization through passed gates. Reuse accepted plans and link evidence instead of maintaining duplicate checklists.
- For `$handoff` and `$paseo-handoff`, apply “Workflow intent” from `~/.agents/skills/handoff/SKILL.md` before following the requested transport’s launch rules. Preserve the chosen workflow and stop condition.
- Before Ralplan or Ultragoal writes, including resumes, read and apply “OMX ownership” from `~/.agents/skills/omx-ownership/SKILL.md`. If unavailable, preserve live state and block unverifiable writes.
- On Paseo the Ultragoal leader uses `$paseo-progress`. Check `progress_show` first. Match the worktree, session and run before starting or reusing a panel. Reconcile tickets by run and goal ID against the ledger after interruptions. Update the same ticket on activation, phase changes, blockers and recovery. Link verified evidence once. Mark done after checkpoint and finish only after the whole panel passes its final gate. For shared jobs update only the assigned ticket. Report unclear ownership or unavailable reporting in chat without altering workflow state or repeating execution.
```
