# Current work

Record unfinished work that another agent needs to pick up and maintainer
decisions that have no other record. Include the branch and worktree, the
commit or changed paths, verification results, and the next action. Link to
existing notes and evidence where available. Update entries as work changes
and remove them when resolved. Git history holds completed work.

## The Drowned City: hall sheet to paint (1 Dec 2026)

- Branch `main`, no separate worktree. Sheet 2 of `tools/defs/the_drowned_city.py`
  (Ataal'Byzal, `tools/art/the-drowned-city-hall.png`) is a stand-in drawn by
  `tools/draw_minimap_sheet.py`: Codex answered "usage limit" until 7 Dec.
- Next action: `python tools/fetch_wmo_minimap.py 1.60.1.70862 --model 7748971 15 the-drowned-city-hall`
  (if `refs/minimap/the-drowned-city-hall.png` is missing), then
  `python tools/codex_sheet.py the-drowned-city-hall`, `python tools/settle_sheet.py the-drowned-city-hall`,
  check the seeds on `refs/preview/the-drowned-city-2-cells.png`, and `python tools/make_maps.py`.
- Estimates the maintainer has not confirmed in game: Captain Dreadrise's spot (north wreck),
  the Primeval Elemental's room in the hall (round chamber), the Deathless Guardians and
  Min'loth the Serpent (not fought on the run of 1 Dec).
- Verified by replay of the 1 Dec run (`tools/test_runs.py`, `tools/replay_journal.py`) and
  `tools/test_addon.py`; not seen in game. Review by the other agent is pending.
