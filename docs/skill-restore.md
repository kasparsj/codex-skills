# macOS Codex skill restore reference

Snapshot taken on 2026-12-03 with Codex CLI 0.172.0. There are 103 user skills with a readable `SKILL.md`, including 91 in `~/.agents/skills` and 12 in `~/.codex/skills`. The counts cover global Codex skills on this Mac. Project skills, Claude-only skills, Codex-bundled skills, and plugin skills have their own install scope.

## Restore from public sources

The commands use Git and Node.js 22.20 or newer. A pin identifies a release or commit available at the time of the snapshot. When no pin is listed, the command restores the named skill from the source's current version.

| Source | Skills | Observed location and version |
| --- | --- | --- |
| This repository | `client-feedback-triage`, `handoff`, `implement-plan`, `improve`, `next-issue`, `plan-pr`, `pr-closeout` | All seven matched commit `427ce3385eeed55854d1c1f00f5cb52f46cec54d`. `improve` was in `~/.codex/skills`, the other six in `~/.agents/skills`. |
| [Caveman](https://github.com/JuliusBrussee/caveman) | `caveman`, `caveman-commit` | `~/.agents/skills`, version unrecorded |
| [Vercel Skills](https://github.com/vercel-labs/skills) | `find-skills` | `~/.agents/skills`, version unrecorded |
| [ECC issue-review](https://github.com/affaan-m/ecc/tree/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/issue-review) | `issue-review` | `~/.agents/skills`, installed `SKILL.md` matches the pinned commit |
| [Personal skills repository](https://github.com/kasparsj/skills/tree/0d0af224cd85320ced5100608ca7add28bd36e4f/skills/plan-next-issue) | `plan-next-issue` | `~/.agents/skills`, installed `SKILL.md` matches the historical commit |
| [Paseo v0.18.2](https://github.com/getpaseo/paseo/tree/v0.18.2/skills) | `paseo`, `paseo-advisor`, `paseo-committee`, `paseo-handoff`, `paseo-help`, `paseo-plugin` | `~/.agents/skills`, installed `SKILL.md` files match the tag. Install the [Paseo app or CLI](https://github.com/getpaseo/paseo/releases/tag/v0.18.2) for the runtime. |

Use the [Skills CLI](https://github.com/vercel-labs/skills/blob/main/docs/commands.md#skills-add) to restore these entries for Codex. The resulting location can vary by installer version. Keep one copy of each skill under the two user roots.

```bash
npx skills add kasparsj/codex-skills@427ce3385eeed55854d1c1f00f5cb52f46cec54d --skill '*' -a codex -g
npx skills add JuliusBrussee/caveman --skill caveman --skill caveman-commit -a codex -g
npx skills add vercel-labs/skills --skill find-skills -a codex -g
npx skills add affaan-m/ecc@4adeee6732a12d1540f49a4d50a38ce8c97f9a53 --skill issue-review -a codex -g
npx skills add kasparsj/skills@0d0af224cd85320ced5100608ca7add28bd36e4f --skill plan-next-issue -a codex -g
npx skills add getpaseo/paseo@v0.18.2 -a codex -g \
  --skill paseo --skill paseo-advisor --skill paseo-committee \
  --skill paseo-handoff --skill paseo-help --skill paseo-plugin
```

The following installs use a release archive or a Git checkout. Copy the full skill directory, including its supporting files. For Humanizer, copy the contents of the pinned checkout into the destination without its `.git` directory.

| Skill | Source and path | Destination |
| --- | --- | --- |
| `impeccable` | [Impeccable 4.8.0](https://github.com/pbakaus/impeccable/releases/tag/skill-v4.8.0), `.agents/skills/impeccable` inside `universal.zip` | `~/.agents/skills/impeccable` |
| `doc-coauthoring` | [Anthropic Skills](https://github.com/anthropics/skills/tree/6e83444ffacecd38b93d1be8381967de84a427f6/skills/doc-coauthoring), `skills/doc-coauthoring` | `~/.codex/skills/doc-coauthoring` |
| `humanizer` | [blader/humanizer](https://github.com/blader/humanizer/tree/a32f24407364c74c812b43c15926d638bee1e072), repo root. The installed `SKILL.md` says 4.0.0 and matches this commit. | `~/.codex/skills/humanizer` |
| `playwright`, `playwright-interactive` | [OpenAI Skills](https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431/skills/.curated), `skills/.curated/playwright` and `skills/.curated/playwright-interactive` | `~/.codex/skills/playwright` and `~/.codex/skills/playwright-interactive` |

### GSD Core

The Mac has [GSD Core 1.20.1](https://github.com/open-gsd/gsd-core/releases/tag/v1.20.1) installed globally for Codex with the `full` profile. Use the bundle installer to restore its runtime and skill files together. Its local manifest lists the same 72 `gsd-*` skills observed in `~/.agents/skills`.

```bash
npx --yes --package=@opengsd/gsd-core@1.20.1 -- gsd-core --codex --global --profile=full
```

<details>
<summary>72 GSD skill names</summary>

- `gsd-add-tests`
- `gsd-ai-integration-phase`
- `gsd-audit-fix`
- `gsd-audit-milestone`
- `gsd-audit-uat`
- `gsd-autonomous`
- `gsd-capture`
- `gsd-cleanup`
- `gsd-code-review`
- `gsd-complete-milestone`
- `gsd-config`
- `gsd-debug`
- `gsd-discuss-phase`
- `gsd-docs-update`
- `gsd-eval-review`
- `gsd-execute-phase`
- `gsd-explore`
- `gsd-extract-learnings`
- `gsd-fast`
- `gsd-forensics`
- `gsd-graphify`
- `gsd-health`
- `gsd-help`
- `gsd-import`
- `gsd-inbox`
- `gsd-ingest-docs`
- `gsd-manager`
- `gsd-map-codebase`
- `gsd-mempalace-capture`
- `gsd-mempalace-recall`
- `gsd-milestone-summary`
- `gsd-mvp-phase`
- `gsd-new-milestone`
- `gsd-new-project`
- `gsd-next`
- `gsd-ns-context`
- `gsd-ns-ideate`
- `gsd-ns-manage`
- `gsd-ns-project`
- `gsd-ns-review`
- `gsd-ns-workflow`
- `gsd-onboard`
- `gsd-pause-work`
- `gsd-phase`
- `gsd-plan-phase`
- `gsd-plan-review-convergence`
- `gsd-pr-branch`
- `gsd-profile-user`
- `gsd-progress`
- `gsd-quick`
- `gsd-quick-batch`
- `gsd-resume-work`
- `gsd-review`
- `gsd-review-backlog`
- `gsd-secure-phase`
- `gsd-settings`
- `gsd-ship`
- `gsd-sketch`
- `gsd-spec-phase`
- `gsd-spike`
- `gsd-stats`
- `gsd-surface`
- `gsd-thread`
- `gsd-ui-phase`
- `gsd-ui-review`
- `gsd-ultraplan-phase`
- `gsd-undo`
- `gsd-update`
- `gsd-validate-phase`
- `gsd-verify-work`
- `gsd-workspace`
- `gsd-workstreams`

</details>

## Restore local copies from a backup

The exact public source revisions for these copies are unverified. Recover the whole directories from a private backup of the Mac. The matching copies in `~/.claude/skills` can also be used for the seven entries indicated below.

| Observed location | Skills | Recovery note |
| --- | --- | --- |
| `~/.agents/skills` | `paseo-progress` | Matches its Claude copy. The six skills in the pinned Paseo release are listed above. |
| `~/.codex/skills` | `agent-browser`, `benchmark-validator`, `engineering-mission-playbook`, `optimization-mission-playbook`, `scrutiny-validator`, `user-testing-validator` | Match their Claude copies. The local `agent-browser` instructions use the [Vercel agent-browser CLI](https://github.com/vercel-labs/agent-browser). |
| `~/.codex/skills` | `brainstorm-ideas-existing` | Recover from a private backup or the original source checkout. |

On the snapshot date, `~/.agents/skills/cua-driver` pointed to a missing skill inside `CuaDriver.app` and was excluded from the count. Restore the link only if the installed app version provides the target skill.

## Codex-bundled skills and plugins

- The installed Codex distribution supplied `create-statusline`, `imagegen`, `openai-docs`, `review-agent`, `skill-creator`, and `skill-installer` under `~/.codex/skills/.system`.
- [Oh My Codex v0.22.1](https://github.com/Yeachan-Heo/oh-my-codex/tree/v0.22.1) supplied the OMX skills through its local marketplace plugin. Follow the release's plugin-mode setup, which uses the `omx` CLI alongside the Codex plugin.
- The Codex session catalog also exposed skills from Documents, Figma, Google Drive, Notion, Pages, PDF, Plugin Management, Presentations, Spreadsheets, Template Creator, Visualize, and Work Pets. Enable the corresponding plugins in Codex and reconnect any accounts they need.

## Check the restored inventory

Run this in a shell and compare its output with the user skill names above. Each row prints the actual install path relative to the home directory, so duplicate copies and placement differences are visible. Restart Codex and check the skill picker for skills supplied by plugins.

```bash
bash <<'BASH'
for root in .agents/skills .codex/skills; do
  for skill_file in "$HOME/$root"/*/SKILL.md; do
    if [ -f "$skill_file" ]; then
      skill_dir=${skill_file%/SKILL.md}
      printf '%s/%s\n' "$root" "${skill_dir##*/}"
    fi
  done
done | LC_ALL=C sort
BASH
```
