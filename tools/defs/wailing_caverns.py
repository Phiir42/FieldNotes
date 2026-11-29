# Wailing Caverns as Forever has it: the old cave, whole. The game's own sheet (uiMap 279) is of
# the cave after it was cut down (it lacks most of the Winding Chasm), so the sheets are painted
# by tools/codex_sheet.py: tools/art/wailing-caverns-lower.png and -upper.png.
#
# They are painted from the cave's own ground, not from its minimap (tools/wailing_caverns_levels.py
# draws the layouts from the model's geometry): the minimap is a render from above, with rock of
# the ceiling lying over the floor in it. Two sheets, because the Crag of the Everliving is a
# climb: its floor, then ledges up its wall, then the plateau where Serpentis and Verdan stand,
# one over another. The lower sheet has the way in, the Screaming Gully, the Pit of Fangs,
# Dreamer's Rock and the Crag's floor; the upper has the Winding Chasm (which is at the ledges'
# height) and the Crag as seen from above. The Chasm's way out comes down onto the Crag's floor,
# so the floor is on both. Serpentis' plateau and the ledges under it are not joined to the rest
# by any walkable slope: they are reached by a jump (which one is not checked in game).
#
# The areas are the client's own: WMOAreaTable names each chamber of the model (Screaming Gully,
# Pit of Fangs, Dreamer's Rock, Crag of the Everliving, Winding Chasm), and the seeds below lie on
# the chambers so named. The Winding Chasm, one name for the whole maze, is in three parts: the
# ring you come into from the Gully, the north-east with Lord Pythas, and the south-east round to
# the Crag with Skum; the classic round goes through them in that order. The passage you arrive
# in has no name and holds nothing: it shows on arrival. The great round cavern behind it is the
# cave outside, before the portal, and is on no sheet (the game's sheets stop at the portal too).
# Kresh swims the length of the Gully's river: his skull is in the middle of it, where it is widest.
#
# "frame" is where each sheet lies in the world (the minimap's own scale, 2 px a yard, and the
# sheet's crop in tools/codex_sheet.py): of the classic database's 358 spawn points, 353 are
# within five yards of the ground drawn on one sheet or the other, by height too. The bosses are
# pinned at their spawn points on the sheet they stand on (the Crag is on both). Lady Anacondra
# and Mutanus have no spawn point: she is pinned where the game's sheet marks her, he where
# Naralex sleeps.
MAP = {
    "instance": 43,
    "slug": "wailing-caverns",
    "bosses": {
        "Lady Anacondra": (1, 461, 284), "Kresh": (1, 508, 237), "Lord Cobrahn": (1, 322, 385),
        "Mutanus the Devourer": (1, 499, 122),
        "Lord Pythas": (2, 607, 194), "Skum": (2, 678, 519), "Lord Serpentis": (2, 388, 352),
        "Verdan the Everliving": (2, 330, 315),
    },
    "floors": [
        {
            "art": "wailing-caverns-lower",
            "name": "Lower caverns",
            "portal": (607, 397),  # where you arrive: world (-163.5, 132.9)
            "frame": (-430.2, -256.1, 228.5, 731.9),
            "decor": [],
            "start": [(520, 298), (624, 381), (484, 401), (558, 356), (477, 339)],
            "areas": {
                "Screaming Gully": [(398, 302), (434, 298), (368, 300), (540, 250), (406, 265), (664, 252), (461, 167), (601, 315), (478, 303), (542, 170), (599, 210), (470, 235), (662, 313), (420, 212), (712, 277), (611, 262), (511, 208), (531, 297)],
                "Pit of Fangs": [(292, 245), (284, 357), (202, 191), (323, 152), (367, 305), (362, 234), (242, 300), (267, 185), (233, 242), (309, 302), (317, 201), (338, 270), (334, 336), (352, 184), (275, 280), (274, 321)],
                "Lord Cobrahn": [(319, 365), (286, 338), (320, 402)],
                "Dreamer's Rock": [(504, 105), (588, 109), (435, 139), (472, 43), (541, 164), (549, 59), (488, 157), (449, 90), (545, 121), (508, 63), (470, 122), (535, 89), (514, 137), (478, 76), (572, 81)],
                "Crag of the Everliving": [(730, 426), (690, 598), (697, 257), (779, 532), (781, 329), (829, 417), (677, 504), (643, 400), (699, 340), (785, 466), (721, 547), (775, 388), (730, 483), (675, 447), (738, 295), (693, 390)],
            },
            "aliases": {
                "Deviate Python": "Pit of Fangs",  # there and in Cobrahn's nook beyond it
                "Deviate Adder": "Pit of Fangs",
                "Deviate Viper": "Pit of Fangs",
                "Deviate Moccasin": "Dreamer's Rock",
                "Deviate Nightmare": "Dreamer's Rock",
                "Mutanus the Devourer": "Dreamer's Rock",
                "Naralex": "Dreamer's Rock",
                "Nightmare Ectoplasm": "Dreamer's Rock",
                "Lady Anacondra": "Screaming Gully",
            },
        },
        {
            "art": "wailing-caverns-upper",
            "name": "Upper caverns",
            "frame": (-430.2, -630.1, 228.5, 357.9),
            "decor": [],
            "areas": {
                "Winding Chasm": [(481, 323), (410, 219), (572, 397), (452, 416), (501, 232), (390, 312), (441, 274), (510, 379), (429, 355), (536, 330), (499, 279), (395, 267), (457, 231), (468, 375), (566, 357), (428, 310)],
                "Lord Pythas": [(576, 262), (647, 357), (527, 179), (494, 307), (617, 183), (568, 341), (651, 255), (504, 234), (616, 305), (571, 209), (544, 299), (610, 233), (534, 259), (615, 269), (580, 308), (539, 223)],
                "Skum": [(583, 479), (392, 571), (695, 328), (517, 587), (706, 453), (582, 361), (663, 534), (466, 523), (654, 394), (509, 462), (451, 615), (590, 546), (722, 388), (556, 419), (531, 523), (646, 472)],
                "Crag of the Everliving": [(351, 426), (311, 598), (318, 257), (400, 532), (402, 329), (450, 417), (298, 504), (264, 400), (320, 340), (406, 466), (342, 547), (396, 388), (351, 483), (296, 447), (359, 295), (314, 390)],
            },
            "aliases": {
                "Lord Serpentis": "Crag of the Everliving",
                "Verdan the Everliving": "Crag of the Everliving",
                "Deviate Faerie Dragon": "Winding Chasm",
            },
        },
    ],
}
