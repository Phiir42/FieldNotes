<p align="center"><img src=".github/icon.png" width="128" alt="Field Notes icon"></p>

# Field Notes

A dungeon journal for **World of Warcraft: Forever** that starts blank and fills
in as you play. Nothing is shown until your character has seen it: the halls
you walk, the creatures you fight, the bosses you face and what they drop.

> **Beta.** This is an early test build. It has been played through ten
> dungeons: the Deadmines, the Wailing Caverns, Shadowfang Keep, Blackfathom
> Deeps, Razorfen Kraul, Gnomeregan, Scarlet Monastery and Razorfen Downs,
> and of Forever's own the Excavation Site and the City of Dalaran. The
> rest is built from data and not yet played. Expect rough edges, and
> please report them (see [Reporting problems](#reporting-problems)).

## What it does

- **Map** – a parchment sheet for each dungeon that is uncovered room by room
  as you reach it, drawn in the game's own dungeon-map art. Bosses you have
  faced are marked with a skull; click one for its page. Roll the mouse
  wheel over the map to look closer, drag to move about, right-click to see
  it whole again. Inside a dungeon the
  map key (`M`) opens this map together with the game's own; Shift-`M`
  opens the game's map alone.
- **Bosses** – a page per boss: attempts, victories, defeats, your fastest
  kill, its abilities (written in once you have beaten it), the quests that
  send you after it, and its loot set against your victories.
- **Bestiary** – the creatures you have killed, with level, type, the
  abilities they are known to use, and the quests that want them.
- **Quests** – the errands that lead into each dungeon: who gives them, what
  to look for, what they pay, and how far along yours are. The map marks
  where each one takes you, where one is handed out inside, and where a
  finished one is handed in. Quests you carry come first, those done last.
- **Spoils** – every item of note found in the dungeon and who carried it.
  Shift-click a line to link the item in chat. An item's tooltip, wherever
  you see it, says where the journal noted it and who carried it, and
  which dungeon quest it rewards or begins.
- **Diary** – a dated log of each visit, the quests taken up and handed in,
  a summary of every visit (how long, at what level, with whom, what came
  of it), and
  a box on every page for notes of your own (click a creature, find, hall or
  quest to write on that alone).
- **Contents** – the first page lists every place written about;
  `/fn find <words>` searches the whole journal.

Maps ship for the 26 classic dungeons and raids (Ragefire Chasm to Naxxramas)
and for the nine new Forever dungeons. The City of Dalaran uses the game's own
map of the city; the other new dungeons' maps are painted from their minimaps,
and Wailing Caverns', which Forever has whole and the game's map does not, from
the cave's own floor in the game's files (two sheets, lower and upper).
Which room is which on those is a first guess, except in the Excavation Site,
which follows a real run.

## Installing

1. Download `FieldNotes-<version>.zip` from the
   [latest release](https://github.com/Phiir42/FieldNotes/releases).
2. Unzip it into your game's addon folder so that you end up with

   ```
   World of Warcraft\_forever_\Interface\AddOns\FieldNotes\FieldNotes.toc
   ```

3. Start the game (or `/reload`). The first time, a line in chat tells you the
   journal is in your pack.

To update, delete the old `FieldNotes` folder and unzip the new one. Your
journal is kept separately (in `WTF\Account\<you>\SavedVariables\FieldNotes.lua`)
and survives updates.

## Using it

Open the journal with the minimap button, `/fn`, or a key of your choice
(Options → Keybindings → AddOns → Field Notes). Inside a dungeon, the map key
opens the journal's map and the game's map together (turn off "Game's map
opens too" in Preferences for the journal alone). Hold Shift with the map key
for the game's own map only, or bind a key to "Open the game's world map" in
the same place; to keep the game's map on the map key always, turn off "Map
key opens the journal" in Preferences.

| Command | |
| --- | --- |
| `/fn` | open or close the journal |
| `/fn full` | the journal fills the screen, or goes back to its usual size (you can also drag its bottom right corner) |
| `/fn find <words>` | every boss, creature, find, hall, quest, ability, diary line and note of yours that holds the words, each leading to its page |
| `/fn settings` | the Preferences page, where everything below can be clicked (also: right-click the minimap button) |
| `/fn announce` | chat lines when something new is written down, on/off |
| `/fn quality <0-5>` | lowest item quality worth noting (default 2, uncommon) |
| `/fn button` | show or hide the minimap button |
| `/fn mapkey` | whether the map key opens the journal inside dungeons |
| `/fn notices` | the slip of parchment shown on screen when something new is written down, on/off |
| `/fn notices move` | hold a sample on screen so you can drag it where notes should appear (`reset` puts it back) |
| `/fn sound` | the journal's sounds, on/off |
| `/fn sketch` | whether new parts of a map are sketched in or simply appear |
| `/fn maptest [instance id \| off]` | preview a shipped map without going there |
| `/fn debug` | what the game let the journal read, and what it hid |
| `/fn errors` | anything that went wrong, for reporting |
| `/fn version` | the installed version |

"Tear these pages out", at the bottom of a dungeon's first page, erases
everything noted about that dungeon.

## Things to know

- **The game hides a lot from addons inside dungeons.** Enemy names, ids and
  spell casts are not readable there, and the combat log is closed. The journal
  works from what is left: zone names, boss encounter events, experience and
  loot messages, corpses you loot, and what creatures say. So:
  - a creature enters the bestiary when you **kill it for experience** or
    **loot its corpse**, not when you first see it;
  - at maximum level, or for kills that give no experience, only looted
    corpses count;
  - abilities are not observed in the fight; they come from a list shipped
    with the addon and appear after the kill.
- **Maps of single-road dungeons fill in behind you.** Reaching a room also
  uncovers the rooms you must have passed through.
- **Boss positions are researched, not surveyed.** Most come from the classic
  spawn database and the retail dungeon journal; a few are best guesses
  (notably Shadowfang Keep's upper floors and all of Alcaz Prison).
- The journal is account-wide, English only for now.

## Reporting problems

Open an [issue](https://github.com/Phiir42/FieldNotes/issues) and include, if
you can:

- what you were doing and what you expected;
- the output of `/fn errors` and `/fn version`;
- a screenshot of the journal page that looks wrong;
- for map problems: the dungeon, where you were standing and which part of the
  map did or did not show;
- best of all, your saved journal:
  `WTF\Account\<you>\SavedVariables\FieldNotes.lua` (it holds only what the
  journal recorded: dungeon, creature and item names, your characters'
  names and levels on each visit and the names of those who went with
  them, and your own notes).

Saved journals from the new Forever dungeons are especially useful: the room
names and creatures recorded there are what the missing maps will be built from.

## For developers

```
FieldNotes/        the addon (Core, Notice, Record, Journal, Tooltip, Buttons; Maps, Abilities and Quests are generated)
tools/             the generators and tests
tools/defs/        one map definition per dungeon (see tools/defs/BRIEF.md)
```

- `python tools/test_addon.py` loads the addon into Lua 5.1 against a mock of
  the game client and plays a dungeon run through it (needs `pip install lupa`).
- `python tools/test_runs.py` replays real runs (`tools/data/runs.json`, taken
  from testers' saved journals) against the maps and fails if a sheet now
  uncovers at another moment than before.
- `python tools/make_logo.py` builds the addon's icon from `tools/logo.svg`: the
  README image, the social preview and the in-game `FieldNotes/logo.tga`
  (needs Pillow, and Edge or Chrome to draw the SVG).
- `python tools/test_editor.py` checks that the map editor
  (`python tools/map_editor.py`) saves a definition without losing its layout
  or comments.
- `python tools/sheet_painter.py` opens the Cartographer's Desk in the browser,
  for every painted sheet: trace over the minimap, the ground's heights, the
  spawn points or a screenshot of your own; paint the layout (floor, rock,
  water) by hand, with the wall drawn for you; have Codex paint it, see where
  the painting is off its layout and mend it, or mark out a part and have
  only that painted again; drag the skulls and the way
  in, write names on the sheet; finish, build and install.
  A painting is kept and shipped as large as Codex makes it (1536x1024, half
  again the game's sheets); the tools work on it at the sheet's 1002x668 and
  lay what they change over the large one.
  `python tools/test_painter.py` checks what it writes into the definitions.
- `python tools/check_quest_marks.py`, `check_boss_marks.py` and
  `check_map_names.py` look for quest targets and bosses with no spot on
  their map and for parts of a map nothing can uncover. They run with the
  tests on GitHub, from a copy of the game's names in `tools/data/`
  (`python tools/game_names.py` refreshes it). `check_skulls.py`,
  `check_creatures.py`, `check_routes.py` and `check_boss_rooms.py` read the
  map art under `refs/` and run only where that is at hand.
- `python tools/package.py` builds `dist/FieldNotes-<version>.zip`.
- `python tools/make_maps.py` and `python tools/make_abilities.py` rebuild the
  generated data. They need reference material that is not in this repository
  (map tiles and data tables from the game and from wago.tools, and the cmangos
  classic database), which they fetch or expect under `refs/`.

## Credits and licence

Field Notes is free software under the GNU General Public License, version 2
or (at your option) any later version; see [LICENSE](LICENSE).

Creature and ability data is derived from the
[cmangos classic database](https://github.com/cmangos/classic-db) (GPL),
[Wowhead](https://www.wowhead.com/forever)'s listings and datamined ability
lists for the bosses and creatures new to Forever, the
retail dungeon journal tables published by [wago.tools](https://wago.tools),
and the spell lists tracked by the BigWigs and LittleWigs boss modules.

The classic dungeons' maps are not shipped: they are drawn from tiles already
in the game client, shown through masks. The sheets the game lacks are painted
for this addon; of the game's own art they carry only the small skull over
each boss and the swirl at the way in on Wailing Caverns' two, lifted from the
game's sheet of that cave. World of Warcraft and all related names and art
are property of Blizzard Entertainment; this project is not affiliated with or
endorsed by Blizzard.
