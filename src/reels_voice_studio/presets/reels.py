"""Reels / TikTok / Shorts narration profiles.

A profile = a base voice + pacing + polish + acting direction tuned for a short-form format.
`hook_speed` and `pause_after` are hints the renderer and Claude use for retention pacing.
"""

from __future__ import annotations

REELS_PROFILES: dict[str, dict] = {
    "deadpan_documentary": dict(
        base="british_narrator", speed_mul=0.97, stability=0.8, style=0.05, pause_after=0.45,
        effects=["podcast_polish"],
        instructions="Deadpan nature-documentary narrator describing something mundane with total seriousness.",
        description="Dry, serious documentary voice over absurd/mundane footage. Comedy through contrast.",
        best_for="day-in-the-life parodies, pets, office humor"),
    "explainer": dict(
        base="teacher", speed_mul=1.08, pause_after=0.2, effects=["podcast_polish"],
        instructions="Clear, upbeat explainer. Lands each fact crisply.",
        description="Fast, clean explainer for 'here's how X works' content.",
        best_for="edu, tips, how-tos, listicles"),
    "warm_storyteller": dict(
        base="narrator_female", speed_mul=0.93, stability=0.45, style=0.35, pause_after=0.5,
        effects=["warmth"],
        instructions="Warm, nostalgic storyteller, gentle smile, as if remembering a cherished moment.",
        description="Warm, nostalgic storytelling with room to breathe.",
        best_for="family/travel memories, recipes, slow vlogs"),
    "energetic_coach": dict(
        base="friendly_guy", speed_mul=1.12, style=0.7, stability=0.35, pause_after=0.12, volume_add=1,
        effects=["podcast_polish", "punch"],
        instructions="High-energy fitness coach, pushing the viewer, motivating and loud.",
        description="Punchy, hype motivation. Short pauses, high energy.",
        best_for="fitness, productivity, challenges"),
    "dramatic_reveal": dict(
        base="deep_narrator", speed_mul=0.9, pitch_add=-0.5, stability=0.7, pause_after=0.7,
        effects=["cinematic"],
        instructions="Slow, suspenseful build, then a dramatic reveal. Weighty pauses.",
        description="Suspense-build voice for before/after and plot twists.",
        best_for="transformations, reveals, 'wait for it'"),
    "hype_announcer": dict(
        base="radio_dj", speed_mul=1.1, style=0.85, pause_after=0.1, effects=["podcast_polish", "punch"],
        instructions="Arena announcer, maximum hype.",
        description="Arena-style hype for drops, launches, sales.",
        best_for="product drops, giveaways, sports"),
    "true_crime": dict(
        base="narrator_female", speed_mul=0.95, stability=0.65, pause_after=0.6, effects=["podcast_polish"],
        instructions="Hushed, serious true-crime narrator, building intrigue.",
        description="Low, serious, intrigue-building narration.",
        best_for="mysteries, storytimes, history"),
    "horror_narrator": dict(
        base="grandpa", speed_mul=0.9, pitch_add=-1, pause_after=0.7, effects=["eerie"],
        instructions="Creepy campfire horror storyteller, slow and unsettling.",
        description="Creepy campfire voice with eerie ambience.",
        best_for="scary stories, Halloween, urban legends"),
    "storytime_bestie": dict(
        base="young_female", speed_mul=1.1, style=0.5, pause_after=0.15,
        instructions="Spilling tea to your best friend, animated and conversational.",
        description="Chatty 'storytime' bestie energy.",
        best_for="storytimes, GRWM, reactions"),
    "sarcastic_commentary": dict(
        base="young_male", speed_mul=1.05, stability=0.4, style=0.6, pause_after=0.3,
        instructions="Dry, sarcastic commentary, unimpressed, with comic timing.",
        description="Dry sarcasm for commentary and roast content.",
        best_for="reactions, roasts, memes"),
    "nature_doc": dict(
        base="british_narrator", speed_mul=0.92, stability=0.75, pause_after=0.55, effects=["warmth"],
        instructions="Hushed, reverent wildlife documentary narrator.",
        description="Reverent wildlife-doc narration.",
        best_for="nature, pets, outdoor footage"),
    "news_flash": dict(
        base="news_anchor", speed_mul=1.08, pause_after=0.2, effects=["podcast_polish"],
        instructions="Breaking news urgency, crisp and fast.",
        description="Breaking-news urgency for updates and announcements.",
        best_for="updates, announcements, trends"),
    "product_demo": dict(
        base="corporate", speed_mul=1.05, pause_after=0.25, effects=["podcast_polish"],
        instructions="Confident, friendly product demo voice highlighting benefits.",
        description="Clean, persuasive product/UGC ad read.",
        best_for="ads, UGC, unboxings"),
    "asmr_calm": dict(
        base="asmr", speed_mul=0.95, pause_after=0.8,
        instructions="Calm, soothing ASMR whisper.",
        description="Soothing whisper for satisfying/calm videos.",
        best_for="cleaning, crafts, cooking ASMR"),
    "motivational_speech": dict(
        base="deep_narrator", speed_mul=0.96, style=0.5, pause_after=0.6, effects=["cinematic"],
        instructions="Inspirational speech, building intensity toward the end.",
        description="Slow-build motivational monologue.",
        best_for="motivation, quotes, edits"),
    "sports_hype": dict(
        base="sportscaster", speed_mul=1.05, pause_after=0.1, effects=["stadium"],
        instructions="Play-by-play commentator losing it at a highlight.",
        description="Stadium play-by-play for highlights.",
        best_for="sports clips, gaming highlights"),
    "cozy_recipe": dict(
        base="friendly_gal", speed_mul=1.0, pause_after=0.3, effects=["warmth"],
        instructions="Cozy, friendly home cook walking through a recipe.",
        description="Cozy cooking narration.",
        best_for="recipes, food"),
    "fun_facts": dict(
        base="young_male", speed_mul=1.12, pause_after=0.15, effects=["podcast_polish"],
        instructions="Fast, curious, 'did you know' energy.",
        description="Rapid-fire fun facts.",
        best_for="trivia, facts, history bites"),
    "luxury_ad": dict(
        base="british_female", speed_mul=0.9, stability=0.75, pause_after=0.6, effects=["warmth"],
        instructions="Elegant, sultry luxury commercial.",
        description="Elegant luxury/fragrance-ad read.",
        best_for="fashion, real estate, travel"),
    "podcast_clip": dict(
        base="friendly_guy", pause_after=0.25, effects=["podcast_polish"],
        instructions="Natural podcast host, conversational.",
        description="Natural podcast-host sound.",
        best_for="talking heads, clips, commentary"),
}

for _name, _p in REELS_PROFILES.items():
    _p.setdefault("category", "reels")
