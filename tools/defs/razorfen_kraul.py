MAP = {
    "instance": 47,
    "slug": "razorfen-kraul",
    "path": True,  # one road: areas are listed in the order you pass through them
    # on the skulls painted on the sheet (the spawn data puts them a little beside)
    "bosses": {"Aggem Thorncurse": (1, 807, 346), "Agathelos the Raging": (1, 79, 455),
               # where the classic data puts him (retail has him by Jargba); a real run met him
               # after Ramtusk and before the bats, as here
               "Roogug": (1, 649, 281)},
    "floors": [
        {
            "ref": "razorfen-kraul-1",
            "uimap": 301,
            "decor": [(235, 20, 810, 110), (150, 447, 350, 655), (60, 505, 150, 655)],
            "start": [(717, 558), (740, 572), (675, 545)],
            "areas": {
                "Aggem Thorncurse": [(635, 505), (640, 455), (808, 343), (860, 400), (770, 430), (700, 460), (600, 460), (560, 450)],
                "Death Speaker Jargba": [(877, 277), (800, 240), (740, 215), (840, 220)],
                "Roogug": [(573, 205), (620, 190), (680, 260), (640, 300), (700, 340), (570, 330), (600, 380), (650, 230)],
                "Earthcaller Halmgar": [(470, 240), (430, 290), (500, 300), (440, 380), (490, 410), (420, 440), (520, 240)],
                "Blind Hunter": [(110, 215), (160, 250), (80, 280), (150, 300), (100, 350), (170, 375), (130, 330)],
                "Agathelos the Raging": [(80, 455), (55, 420), (110, 480)],
                # this piece is listed last: Charlga Razorflank, the last boss, stands on it
                "Charlga Razorflank": [(220, 205), (290, 210), (360, 215), (270, 290), (260, 400), (310, 430), (350, 280), (370, 400), (300, 330)],
            },
            "aliases": {
                "Razorfen Warrior": "Aggem Thorncurse",
                "Razorfen Geomancer": "Aggem Thorncurse",
                "Stone Rumbler": "Aggem Thorncurse",
                "Razorfen Defender": "Aggem Thorncurse",
                "Razorfen Servitor": "Aggem Thorncurse",
                "Razorfen Quilguard": "Aggem Thorncurse",
                # met on a real run half an hour before Jargba, though the classic data has the
                # priests out west by Charlga: Forever has moved them
                "Razorfen Warden": "Aggem Thorncurse",
                "Death's Head Priest": "Aggem Thorncurse",
                # the boars roam the whole warren; a real run met them two minutes in,
                # on the edge of the first stretch
                "Agam'ar": "Aggem Thorncurse",
                "Death's Head Sage": "Roogug",
                "Death's Head Seer": "Aggem Thorncurse",
                "Razorfen Handler": "Aggem Thorncurse",
                "Tamed Hyena": "Earthcaller Halmgar",
                "Ward Guardian": "Earthcaller Halmgar",
                "Death's Head Ward Keeper": "Earthcaller Halmgar",
                "Razorfen Dustweaver": "Aggem Thorncurse",
                "Wind Howler": "Charlga Razorflank",
                "Razorfen Groundshaker": "Aggem Thorncurse",
                "Razorfen Totemic": "Death Speaker Jargba",
                "Razorfen Beast Trainer": "Aggem Thorncurse",
                "Quilguard Champion": "Roogug",
                # (Forever's own; a real run met it between the Champion and Ramtusk)
                "Razorfen Earthbreaker": "Roogug",
                "Rotting Agam'ar": "Aggem Thorncurse",
                "Raging Agam'ar": "Aggem Thorncurse",
                "Razorfen Beastmaster": "Death Speaker Jargba",
                "Blood of Agamaggan": "Aggem Thorncurse",
                "Overlord Ramtusk": "Roogug",
                "Kraul Bat": "Blind Hunter",
                "Greater Kraul Bat": "Blind Hunter",
                "Razorfen Spearhide": "Death Speaker Jargba",
                "Razorfen Stalker": "Death Speaker Jargba",
                "Death's Head Acolyte": "Death Speaker Jargba",
                "Death's Head Adept": "Aggem Thorncurse",
            },
        },
    ],
}
