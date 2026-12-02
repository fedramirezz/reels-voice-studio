"""Pilot 1 edit decisions: caption highlights and sound cues, keyed to words in the voiceover."""

RED, YELLOW, CYAN = "#FF3B30", "#FFD60A", "#00D1FF"

# word (as spoken, case-insensitive prefix) -> highlight colour; first match in each line only
HIGHLIGHTS = [
    ("windpipe", RED), ("sneeze", YELLOW), ("hay", YELLOW), ("fever", YELLOW), ("clamped", YELLOW),
    ("reflex", YELLOW), ("20", YELLOW), ("times", YELLOW), ("2-millimeter", RED), ("under", YELLOW),
    ("skin", YELLOW), ("crackle", YELLOW), ("surgery", YELLOW), ("eardrums", RED), ("let", YELLOW), ("out", YELLOW),
]
# only highlight these occurrences (line index -> words) so each line has one idea in colour
LINE_HIGHLIGHTS = {
    0: ["windpipe"], 1: ["sneeze"], 2: ["hay", "fever"], 3: ["clamped"], 4: ["reflex"], 5: ["20", "times"],
    6: ["2-millimeter"], 7: ["under", "skin"], 8: ["crackle"], 9: ["surgery"], 10: ["eardrums"], 11: ["let", "out"],
}

# (word to sync to, occurrence, sound, gain dB, offset seconds)
SFX = [
    ("This", 1, "thud", -6, -0.02), ("This", 1, "inhale", -10, 0.25),
    ("And", 1, "sting", -12, 0.0),
    ("driving", 1, "whoosh_soft", -16, 0.0),
    ("pinched", 1, "thud_small", -14, 0.1), ("clamped", 1, "heartbeat", -10, 0.0),
    ("Air", 1, "whoosh", -8, 0.0),
    ("With", 1, "hiss", -12, 0.0), ("pressure", 1, "heartbeat_fast", -9, 0.0),
    ("gave", 1, "tear_pop", -4, 0.15), ("2-millimeter", 1, "whoosh_down", -10, -0.15),
    ("Air", 2, "bubbles", -10, 0.0),
    ("crackle", 1, "crackle", -6, 0.0),
    ("lucky", 1, "beeps", -14, -0.3),
    ("Doctors", 2, "ring", -10, 0.3), ("burst", 1, "riser", -10, -1.2),
    ("this", 2, "thud", -8, 0.0),
]
DUCK_MUSIC_AT = [("gave", 1, 1.2)]  # music cuts out for this long after the tear
