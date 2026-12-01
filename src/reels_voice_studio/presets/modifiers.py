"""Stackable emotion / character / delivery modifiers.

Use them with `+`:  `warm_storyteller+nostalgic+whisper`, or as script styles:
`[STORYTELLER warm pitch=-1]: ...`  (bare words after the speaker are modifiers).
"""

from __future__ import annotations

EMOTIONS: dict[str, dict] = {
    "happy": dict(speed_mul=1.05, pitch_add=0.5, style=0.5, instructions="Sound genuinely happy."),
    "excited": dict(speed_mul=1.12, pitch_add=1, style=0.75, stability=0.3, pause_add=-0.1,
                    instructions="Very excited, can barely contain it."),
    "sad": dict(speed_mul=0.88, pitch_add=-0.5, volume_add=-2, stability=0.6, pause_add=0.2,
                instructions="Sad and subdued, heavy-hearted."),
    "angry": dict(speed_mul=1.06, volume_add=2, stability=0.25, style=0.8, instructions="Angry, sharp and forceful."),
    "scared": dict(speed_mul=1.1, pitch_add=1, stability=0.2, effects=["tremolo:depth=0.15"],
                   instructions="Scared, breathless and shaky."),
    "nervous": dict(speed_mul=1.06, stability=0.25, effects=["tremolo:depth=0.08"],
                    instructions="Nervous, hesitant, a bit shaky."),
    "calm": dict(speed_mul=0.94, stability=0.75, pause_add=0.15, instructions="Calm and grounded."),
    "confident": dict(stability=0.6, style=0.4, instructions="Confident and assured."),
    "sarcastic": dict(speed_mul=0.97, style=0.6, instructions="Heavily sarcastic, dry."),
    "deadpan": dict(stability=0.9, style=0.0, instructions="Completely deadpan, flat affect."),
    "whisper": dict(volume_add=-4, speed_mul=0.92, stability=0.35, instructions="Whispering.",
                    voices={"elevenlabs": "piTKgcLEGmPE4e6mEKli"}),
    "shouting": dict(volume_add=3, speed_mul=1.05, style=0.9, instructions="Shouting across a room."),
    "warm": dict(style=0.35, effects=["warmth"], instructions="Warm and kind."),
    "nostalgic": dict(speed_mul=0.94, pause_add=0.15, instructions="Wistful and nostalgic."),
    "mysterious": dict(speed_mul=0.92, volume_add=-1, pause_add=0.2, instructions="Mysterious, withholding."),
    "suspenseful": dict(speed_mul=0.9, pause_add=0.3, instructions="Building suspense."),
    "playful": dict(speed_mul=1.05, pitch_add=0.5, style=0.5, instructions="Playful and teasing."),
    "serious": dict(stability=0.75, style=0.1, instructions="Serious and grave."),
    "romantic": dict(speed_mul=0.92, volume_add=-1, instructions="Soft, romantic."),
    "tired": dict(speed_mul=0.86, pitch_add=-0.5, volume_add=-2, instructions="Exhausted and sleepy."),
    "fast": dict(speed_mul=1.15, pause_add=-0.1),
    "slow": dict(speed_mul=0.85, pause_add=0.15),
    "punchy": dict(speed_mul=1.06, pause_add=-0.1, effects=["punch"]),
}

CHARACTERS: dict[str, dict] = {
    "pirate": dict(pitch_add=-1, speed_mul=0.95, style=0.7, instructions="Gruff old pirate, rolling Rs, arr."),
    "robot": dict(stability=0.95, effects=["robot"], instructions="Monotone robot."),
    "ghost": dict(speed_mul=0.85, volume_add=-2, effects=["ghost"], instructions="Distant, wailing ghost."),
    "alien": dict(pitch_add=2, effects=["alien"], instructions="Strange alien visitor."),
    "demon": dict(pitch_add=-6, speed_mul=0.9, effects=["demon"], instructions="Deep demonic growl."),
    "chipmunk": dict(effects=["chipmunk"]),
    "giant": dict(pitch_add=-4, speed_mul=0.88, effects=["reverb:wet=0.25"], instructions="Booming giant."),
    "fairy": dict(pitch_add=4, speed_mul=1.08, effects=["sparkle"], instructions="Tiny, tinkly fairy."),
    "detective": dict(speed_mul=0.94, pitch_add=-1, effects=["old_radio"], instructions="1940s noir detective."),
    "announcer_pa": dict(effects=["megaphone"], instructions="Public address announcement."),
    "pilot": dict(effects=["intercom"], instructions="Calm airline captain on the intercom."),
    "astronaut": dict(effects=["walkie_talkie"], instructions="Astronaut radioing mission control."),
    "phone_call": dict(effects=["phone"]),
    "radio_host": dict(effects=["radio"]),
    "underwater": dict(effects=["underwater"]),
    "in_a_cave": dict(effects=["cave"]),
    "cathedral": dict(effects=["cathedral"]),
    "monster": dict(pitch_add=-5, effects=["distortion:amount=0.3", "reverb:wet=0.2"], instructions="Growling monster."),
    "cyborg": dict(effects=["robot", "flanger"], instructions="Half-human cyborg."),
    "old_movie": dict(effects=["old_radio"], instructions="1930s newsreel announcer, fast and dramatic."),
    "dreamy": dict(speed_mul=0.92, effects=["dreamy"], instructions="Floaty and dreamlike."),
}

MODIFIERS: dict[str, dict] = {}
for _n, _m in EMOTIONS.items():
    MODIFIERS[_n] = {**_m, "category": "emotion"}
for _n, _m in CHARACTERS.items():
    MODIFIERS[_n] = {**_m, "category": "character"}
