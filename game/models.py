"""
LuckoPrompt pa itilize modèl baz done pou eta jwèt la.

Jan sijè a mande, tout pwogresyon jwè a (nivo debloke, istwa chak
konvèsasyon, kantite tantativ) rete nan `request.session` — pa gen
login, pa gen modèl `LevelSecret` an baz done. Tout kontni nivo yo
(non, sekrè, defans) defini kòm konfigirasyon estatik nan `game/config.py`,
sa ki pi senp e evite ke sekrè yo ta ka aksesib atravè Django admin pa
mistak.

Fichye sa a rete la entansyonèlman (menm si li vid) pou Django ka
detekte `game` kòm yon app estanda ak pou dokimante chwa sa a.
"""
