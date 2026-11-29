# Wailing Caverns as Forever has it: the old cave, whole. The game's own sheet (uiMap 279) is of
# the cave after it was cut down (it lacks most of the Winding Chasm), so the sheet is
# tools/art/wailing-caverns.png, painted by tools/codex_sheet.py from the cave's own minimap
# (tools/fetch_wmo_minimap.py stitches it from the model's chambers).
#
# The areas are the client's own: WMOAreaTable names each chamber of the model (Screaming Gully,
# Pit of Fangs, Dreamer's Rock, Crag of the Everliving, Winding Chasm), and the seeds below lie on
# the chambers so named. The Winding Chasm, one name for the whole maze, is in three parts: the
# ring you come into from the Gully, the north-east with Lord Pythas, and the south-east round to
# the Crag with Skum; the classic round goes through them in that order. The passage you arrive
# in and the great round cavern behind it have no name and hold nothing: they show on arrival.
#
# "frame" is where the sheet lies in the world (the minimap's own scale and the crop in
# tools/draw_minimap_sheet.py): 357 of the classic database's 358 spawn points fall on the cave
# drawn, so bosses, creatures and quest targets are placed from their spawn points. Lady
# Anacondra and Mutanus have none: she is pinned where the game's sheet marks her (the two
# sheets agree where both draw the cave), he where Naralex sleeps.
MAP = {
    "instance": 43,
    "slug": "wailing-caverns",
    "bosses": {"Lady Anacondra": (1, 305, 284), "Mutanus the Devourer": (1, 343, 122)},
    "floors": [
        {
            "art": "wailing-caverns",
            "frame": (-430.2, -410.1, 228.5, 577.9),
            "decor": [],
            "start": [(380, 481), (364, 298), (279, 589), (482, 584), (468, 381), (257, 463), (381, 611), (494, 481), (328, 401), (316, 519), (402, 356), (435, 442), (249, 529), (437, 510), (321, 339), (373, 540)],
            "areas": {
                "Screaming Gully": [(384, 250), (517, 372), (250, 265), (508, 252), (305, 167), (445, 315), (322, 303), (386, 170), (443, 210), (314, 235), (506, 313), (264, 212), (556, 277), (455, 262), (355, 208), (375, 297)],
                "Kresh": [(242, 302), (278, 298), (212, 300)],
                "Pit of Fangs": [(136, 245), (128, 357), (46, 191), (167, 152), (211, 305), (206, 234), (86, 300), (111, 185), (77, 242), (153, 302), (161, 201), (182, 270), (178, 336), (196, 184), (119, 280), (118, 321)],
                "Lord Cobrahn": [(163, 365), (130, 338), (164, 402)],
                "Dreamer's Rock": [(348, 105), (432, 109), (279, 139), (316, 43), (385, 164), (393, 59), (332, 157), (293, 90), (389, 121), (352, 63), (314, 122), (379, 89), (358, 137), (322, 76), (416, 81)],
                "Winding Chasm": [(704, 323), (633, 219), (795, 397), (675, 416), (724, 232), (613, 312), (664, 274), (733, 379), (652, 355), (759, 330), (722, 279), (618, 267), (680, 231), (691, 375), (789, 357), (651, 310)],
                "Lord Pythas": [(799, 262), (870, 357), (750, 179), (717, 307), (840, 183), (791, 341), (874, 255), (727, 234), (839, 305), (794, 209), (767, 299), (833, 233), (757, 259), (838, 269), (803, 308), (762, 223)],
                "Skum": [(806, 479), (615, 571), (918, 328), (740, 587), (929, 453), (805, 361), (886, 534), (689, 523), (877, 394), (732, 462), (674, 615), (813, 546), (945, 388), (779, 419), (754, 523), (869, 472)],
                "Crag of the Everliving": [(574, 426), (534, 598), (541, 257), (623, 532), (625, 329), (673, 417), (521, 504), (487, 400), (543, 340), (629, 466), (565, 547), (619, 388), (574, 483), (519, 447), (582, 295), (537, 390)],
            },
            "aliases": {
                "Deviate Python": "Pit of Fangs",  # there and in Cobrahn's nook beyond it
                "Lord Serpentis": "Crag of the Everliving",
                "Verdan the Everliving": "Crag of the Everliving",
                "Deviate Moccasin": "Dreamer's Rock",
                "Deviate Nightmare": "Dreamer's Rock",
                "Mutanus the Devourer": "Dreamer's Rock",
                "Naralex": "Dreamer's Rock",
                "Nightmare Ectoplasm": "Dreamer's Rock",
                "Deviate Adder": "Pit of Fangs",
                "Deviate Viper": "Pit of Fangs",
                "Lady Anacondra": "Screaming Gully",
                "Deviate Faerie Dragon": "Winding Chasm",
            },
        },
    ],
}
