# Working conventions for Field Notes

These instructions apply to Codex and Claude Code across the repository.
Claude Code loads them through [CLAUDE.md](CLAUDE.md). Read
[workflow/HANDOFF.md](workflow/HANDOFF.md) before taking over work.

## Shared checkout

- Before editing, check `git status --short`, the branch, and the worktree.
  Preserve changes that were already there. For concurrent edits, use separate
  worktrees or agree on disjoint files. Coordinate edits to shared generated files
  with the agent integrating the changes.
- Before committing, check status and stage explicit paths. Inspect the staged
  diff and preserve other agents' work and staging. Record the implementer's
  harness and the reviewer's harness and model when known. If interrupted,
  leave the work where it can be resumed and report whether it is uncommitted,
  committed locally, or pushed.
- Work in the repository by default. Coordinate with the maintainer before
  changing the live WoW addon or saved journals, or publishing a release.

## Implementation and review

- Either agent can implement. For substantial changes, have the other agent
  independently review the diff against the request and the relevant code, data,
  or in-game evidence. Give the reviewer the base and head revisions or identify
  the exact worktree and uncommitted changes to review.
- The reviewer reports concrete findings and which checks passed, failed, or
  were skipped, including any in-game checks. Resolve findings or record them
  in the handoff. If review is pending, say so. The maintainer may authorize a
  fresh session of the same agent to review independently when the other agent
  is unavailable.
- Before handing off unfinished work, record its scope, branch and worktree,
  commit or changed paths, verification, remaining decisions, and next action in
  [workflow/HANDOFF.md](workflow/HANDOFF.md). On resuming, confirm that the
  recorded Git state and results still apply.

## Field Notes sources and verification

- [README.md](README.md#for-developers) documents the project and its developer
  commands. `FieldNotes/` is the Lua addon. `FieldNotes/FieldNotes.toc` defines
  its load order, version, and saved variables. Preserve existing
  `FieldNotesDB` journals and the discovery rules when changing recorded data or
  the journal UI.
- `tools/` holds the Python generators and tests. Edit the upstream inputs or
  generator for changes to `FieldNotes/Maps.lua`, `Abilities.lua`, `Quests.lua`,
  and map textures. Start map-definition work with
  [tools/defs/BRIEF.md](tools/defs/BRIEF.md). `python tools/make_maps.py --only <slug>`
  previews one dungeon. Coordinate a full rebuild before updating shared
  generated outputs. For map placement, prefer recorded Forever runs when they
  disagree with reference art or spawn data. Document placements that are still
  estimates.
- Use [.github/workflows/test.yml](.github/workflows/test.yml) for the CI commands
  and dependencies. Run `python tools/test_addon.py` for addon behavior,
  `python tools/test_runs.py` for map discovery, and the editor or painter tests
  when changing those tools. `python tools/package.py` checks and builds the
  release ZIP locally. Some map checks and generators require inputs under
  `refs/`. Report missing inputs and distinguish mock or replay results from
  verification in the game client.

## Writing

Use direct, literal language. When a literal phrase is available, use it.
