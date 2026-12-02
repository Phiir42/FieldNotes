# The Drowned City (a Forever dungeon). The game has no map sheet for it.
#
# Sheet 1, the city: tools/art/the-drowned-city.png, painted by tools/codex_sheet.py from the
# instance's minimap. Sheet 2, Ataal'Byzal: the flooded hall under the rock south-east of the
# central pool, a building of its own that the instance's minimap does not show
# (tools/fetch_wmo_minimap.py --model stitches the building's own minimap). Its sheet,
# tools/art/the-drowned-city-hall.png, is a STAND-IN drawn by tools/draw_minimap_sheet.py:
# Codex had no credits on 1 Dec. Paint it with tools/codex_sheet.py the-drowned-city-hall
# and tools/settle_sheet.py when it has.
#
# WHERE THE NAMES SIT is the game's own: each square of the instance's ground (33 yards)
# carries its sub-zone (AreaTable 17037..17043, read from the map's tiles), and the hall's
# model is named Ataal'Byzal (WMOAreaTable). Sunken Hollow is the entrance cave; Altar of the
# Serpent the north court with the wreck; Flooded Shrine the central pool; Deep Archives the
# south court; Eternal Amphitheater the bridge and stepped platform in the west; Abyssal Dais
# the coral cave beyond it. The courts round the pool and the water channel in the north-west
# have no sub-zone: they are keyed by the creatures a real run met there. No ground is named
# The Unsinkable; the name stays as another name of the north court, where the wreck is.
#
# A REAL RUN (1 Dec, the saved journal and the player's word) gave the order (Sunken Hollow,
# the courts, Altar of the Serpent, Flooded Shrine, Deep Archives, Ataal'Byzal), which
# creatures were first met in each, and the bosses fought: Zul'Alai at the end of the cave's
# rock path, where it meets the city; Captain Dreadrise in Altar of the Serpent; the Primeval
# Elemental in Ataal'Byzal; Var'Taka at the north end of the south court on its highest
# floor (the north-east platform is the highest by the ground's heights).
#
# STILL ESTIMATES: Captain Dreadrise's spot in the north court (at the wreck); which room of
# the hall the Primeval Elemental is in (pinned in the round chamber); the Deathless
# Guardians (the run did not fight them: placed in the Eternal Amphitheater) and Min'loth the
# Serpent (placed in the Abyssal Dais).
MAP = {'instance': 2970,
 'slug': 'the-drowned-city',
 'bosses': {"Zul'Alai": (1, 685, 320),
            "Var'Taka": (1, 562, 432),
            'Primeval Elemental': (2, 585, 237)},
 'floors': [{'art': 'the-drowned-city',
             'name': 'The city',
             'decor': [],
             'start': [(870, 282), (915, 288), (940, 295)],
             'areas': {'Risen Sentry': [(400, 300),
                                        (610, 330),
                                        (500, 240),
                                        (500, 380),
                                        (640, 250),
                                        (600, 400),
                                        (390, 200),
                                        (350, 240),
                                        (440, 180)],
                       'Altar of the Serpent': [(530, 110), (480, 90), (590, 130), (520, 170)],
                       'Flooded Shrine': [(500, 310), (500, 285), (500, 340), (450, 310), (550, 310)],
                       'Deep Archives': [(510, 480), (470, 540), (560, 560), (420, 450), (600, 540), (560, 435), (485, 440)],
                       'Eternal Amphitheater': [(290, 310), (210, 320), (250, 280)],
                       'Abyssal Dais': [(110, 320), (90, 130), (160, 200), (220, 220), (130, 430), (215, 410)],
                       'Sunken Hollow': [(700, 315), (730, 260), (770, 225), (815, 262)]},
             # creatures by where the run of 1 Dec first met them
             'aliases': {'Bound Elemental': 'Risen Sentry',
                         'Profane Necromancer': 'Risen Sentry',
                         'Champion of the Deep': 'Risen Sentry',
                         'Drowned Spirit': 'Risen Sentry',
                         'Mindless Gorger': 'Risen Sentry',
                         'The Unsinkable': 'Altar of the Serpent',
                         'Captain Dreadrise': 'Altar of the Serpent',
                         'Saltseer Cultist': 'Altar of the Serpent',
                         'Saltseer Manhunter': 'Altar of the Serpent',
                         'Saltseer Murderer': 'Altar of the Serpent',
                         'Saltseer Coroner': 'Altar of the Serpent',
                         'Brinescale Explorer': 'Flooded Shrine',
                         'Brinescale Sorceress': 'Flooded Shrine',
                         'Saltscale Muckdweller': 'Flooded Shrine',
                         "Var'Taka": 'Deep Archives',
                         'Bladetooth Frenzy': 'Deep Archives',
                         'Brinescale Priestess': 'Deep Archives',
                         'Deathless Guardians': 'Eternal Amphitheater',
                         "Min'loth the Serpent": 'Abyssal Dais',
                         "Zul'Alai": 'Sunken Hollow',
                         'Makrura Snapper': 'Sunken Hollow',
                         'Chasm Crawler': 'Sunken Hollow'}},
            {'art': 'the-drowned-city-hall',
             'name': "Ataal'Byzal",
             'decor': [],
             'areas': {"Ataal'Byzal": [(398, 140),
                                       (478, 160),
                                       (460, 270),
                                       (585, 237),
                                       (500, 440),
                                       (440, 400),
                                       (560, 480),
                                       (485, 580)]},
             'aliases': {'Primeval Elemental': "Ataal'Byzal",
                         'Mana-Rich Frenzy': "Ataal'Byzal",
                         'Undying Offering': "Ataal'Byzal"}}]}
