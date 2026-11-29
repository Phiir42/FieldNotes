"""List bosses a definition files under another room than the one they stand in.

    python tools/check_boss_rooms.py [slug ...]      # exit 1 if any

make_maps.py points a boss's name at the piece under its mark, whatever the
definition says (a boss uncovers the room it stands in). Where the two
disagree, one of them is wrong: the room is named after a boss who stands
elsewhere, its seeds are on another room, or the boss's mark is misplaced.
Until 0.2.0-beta.14 thirty-six such lines were printed on every build and
hid the new ones; now there are none, and this keeps it so. Put the
definition right (rename the room, move the alias or the seeds, or pin the
boss with "bosses"), then rebuild.

Needs refs/ (map tiles, tables, classicdb); see make_maps.py.
"""
import sys

import make_maps as m


def main():
    want = sys.argv[1:]
    blank, _ = m.blank_parchment()
    bad = 0
    for d in m.definitions():
        if want and d["slug"] not in want:
            continue
        splits = [m.split(f, blank) for f in d["floors"]]
        bosses = m.boss_points(d, splits)
        for f, floor in enumerate(d["floors"]):
            keys = {m.area_key(a): a for a in floor["areas"]}
            keys.update({m.area_key(a): t for a, t in floor.get("aliases", {}).items()})
            for name, x, y in bosses[f]:
                if (f, name) in d.get("_guessed", ()):
                    continue
                room = m.room_at(splits[f][1], x, y)
                was = keys.get(m.area_key(name))
                if room and was and was != room:
                    bad += 1
                    print("%s sheet %d: %s stands in %r, the definition says %r" % (d["slug"], f + 1, name, room, was))
    print("%d boss(es) filed under another room than they stand in" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
