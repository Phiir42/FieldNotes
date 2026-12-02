# The Drowned City (a Forever dungeon). The game has no map sheet for it, so the sheet
# is tools/art/the-drowned-city.png, drawn by tools/draw_minimap_sheet.py from the
# instance's minimap. Areas are keyed by the instance's sub-zone names, with bosses as aliases.
# PLACED FROM A REAL RUN (1 Dec, the saved journal and the player's word): the way in is
# the rock cave in the east, which the game calls Sunken Hollow; Zul'Alai is fought at the
# end of its rock path, where it meets the city, before any other sub-zone is named.
# Makrura Snappers and Chasm Crawlers are met in the cave before him.
# WHERE every other name sits on the sheet is still a GUESS from the terrain and the
# encounter order: check in game and move the seeds. The same run named Altar of the
# Serpent next and fought Captain Dreadrise in it, with no sub-zone called The Unsinkable.
MAP = {'instance': 2970,
 'slug': 'the-drowned-city',
 'bosses': {"Zul'Alai": (1, 685, 320)},
 'floors': [{'art': 'the-drowned-city',
             'decor': [],
             'start': [(870, 282), (915, 288), (940, 295)],
             'areas': {'Eternal Amphitheater': [(490, 310),
                                                (400, 300),
                                                (610, 330),
                                                (500, 240),
                                                (500, 380),
                                                (640, 250),
                                                (600, 400)],
                       'The Unsinkable': [(530, 110), (480, 90), (590, 130), (520, 170)],
                       'Flooded Shrine': [(390, 200), (350, 240), (440, 180)],
                       'Deep Archives': [(510, 480), (470, 540), (560, 560), (420, 450), (600, 540)],
                       'Altar of the Serpent': [(290, 310), (210, 320), (250, 280)],
                       'Abyssal Dais': [(110, 320), (90, 130), (160, 200), (220, 220), (130, 430), (215, 410)],
                       'Sunken Hollow': [(700, 315), (730, 260), (770, 225), (815, 262)]},
             'aliases': {"Ataal'Byzal": 'Eternal Amphitheater',
                         'Deathless Guardians': 'Eternal Amphitheater',
                         'Captain Dreadrise': 'The Unsinkable',
                         "Zul'Alai": 'Sunken Hollow',
                         'Makrura Snapper': 'Sunken Hollow',
                         'Chasm Crawler': 'Sunken Hollow',
                         "Var'Taka": 'Deep Archives',
                         'Primeval Elemental': 'Altar of the Serpent',
                         "Min'loth the Serpent": 'Abyssal Dais'}}]}
