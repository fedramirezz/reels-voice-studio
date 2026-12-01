---
name: reels-voice-studio
description: Generate, audition, style and mix voiceovers for Instagram Reels, TikTok and YouTube Shorts (and any script, caption file or document). Use whenever the user wants something read aloud, a voiceover, narration, character voices, a voice effect, dubbing from subtitles, music ducking under narration, or audio put onto a video.
---

# Reels Voice Studio

You drive this toolkit through the `reels-voice-studio` MCP tools (preferred) or the `rvs` CLI
(`.venv/bin/rvs …`, same features). Outputs land in `./output/` unless the user names a path.
**Always give the user the output file paths**, which engine rendered them, and any `warnings`.

## 1. Pick the engine
- Call `list_engines` once per session. `auto` uses ElevenLabs → OpenAI → local, whichever is set up.
- ElevenLabs = most natural and supports cloning; OpenAI = best at following acting directions
  (`instructions`); local (Kokoro) = free and offline, good quality, but ignores acting directions,
  so lean on speed/pitch/pauses/effects for emotion.
- Cloud engines spend the user's credits: audition with 2–4 voices, not 15.

## 2. Pick the voice
Voice = expression: `profile[+modifier…]`, e.g. `deadpan_documentary`, `warm_storyteller+nostalgic`,
`energetic_coach+excited+fast`, a saved voice, or a raw engine voice (`local:af_bella`, `openai:nova`).
`list_voices(category="reels")` shows the Reels profiles with `best_for` hints. Quick map:

| Content | Profile |
|---|---|
| Pets / mundane-life comedy | `deadpan_documentary`, `nature_doc` |
| Tips, how-tos, listicles | `explainer`, `fun_facts` |
| Memories, travel, recipes | `warm_storyteller`, `cozy_recipe` |
| Fitness, productivity, challenges | `energetic_coach`, `motivational_speech` |
| Before/after, twists | `dramatic_reveal` |
| Drops, giveaways, sports | `hype_announcer`, `sports_hype` |
| Storytime / GRWM | `storytime_bestie`, `true_crime`, `horror_narrator` |
| Ads / UGC | `product_demo`, `luxury_ad` |
| Commentary / memes | `sarcastic_commentary`, `podcast_clip` |

Modifiers stack: emotions (`excited sad angry scared nervous calm confident sarcastic deadpan whisper
shouting warm nostalgic mysterious suspenseful playful serious romantic tired fast slow punchy`) and
characters (`pirate robot ghost alien demon chipmunk giant fairy detective announcer_pa pilot astronaut
phone_call radio_host underwater in_a_cave cathedral monster cyborg old_movie dreamy`).
When unsure, call `audition_voices` with 3 candidates and let the user pick, then `save_voice`.

## 3. Write for the ear (retention pacing)
- **Hook in the first 1–2 s**: 4–9 words, no throat-clearing ("So, today…"). Front-load tension or a question.
- Spoken pace ≈ 2.5–3 words/s at speed 1.0. Budget: 15 s ≈ 40 words, 30 s ≈ 80, 60 s ≈ 160.
- One idea per line. Short lines = tighter captions and easier beat alignment.
- Pauses are punctuation for comedy and reveals: `[pause 0.4s]` before a punchline, 0.6–0.9 s before a reveal.
  Keep gaps elsewhere ≤ 0.3 s (`@gap 0.2` for fast edits). Silence that isn't deliberate kills retention.
- End on a line that loops back to the hook or a clear CTA.
- Write numbers and acronyms the way they should be said ("twenty twenty-six", "A I").

## 4. Script syntax (`render_script`)
```
@cast HOST = energetic_coach+excited        # speaker -> voice (else auto-cast, or a preset with that name)
@gap 0.2                                     # default gap between lines
[HOST]: Stop scrolling.                      # bracket form
[HOST speed=1.1 pause_after=0.5s]: Params.   # speed pitch volume stability style fx=radio|reverb pause_after at beat
[STORYTELLER warm pitch=-1]: Bare words after the speaker are styles.
PIRATE (angry, pitch=-2): Screenplay form.   # CAPS name, optional (styles)
Lines with no speaker continue the previous one.
[pause 0.6s]   [beat]   [beat 8]   [beat +2]   @00:03.2 [HOST]: pinned
Inline: "Wait for it… [pause 0.7s] boom."  "[whisper] quiet part"
```

## 5. Timing to the edit
- **Music with a beat**: pass `music` + `detect_beats_from_music=true` (or `bpm` + `beat_offset`
  if the user knows them). Put `[beat]` before lines that must hit on a beat, or use `align="beats"`
  to snap every line. `beat_every=2` (half-time) or `4` (once per bar) is usually more natural for speech.
- **Captions / cut timings exist**: `cues_srt` + `align="cues"` puts line *i* at cue *i*; long lines are
  sped up to `max_speedup` (default 1.25). If warnings say a line overruns, shorten the text rather
  than raising max_speedup past ~1.35.
- **Exact moments**: `@00:04.5` or `at=4.5` pins a line.
- **Dubbing an .srt**: `dub_subtitles`.

## 6. Mixing
- `music` is looped/trimmed and **ducked** under speech (`duck_db` 8–12 dB; `music_db` around −18 to −22 dB
  for talky Reels, −14 for hype edits).
- On a video, `video_mode`: `duck` (keep original audio, lower it under narration, the default for vlogs),
  `mix` (keep level, e.g. ASMR), `replace` (silent or noisy footage).
- Output is loudness-normalized to −14 LUFS / −1 dBTP (Reels/TikTok/Shorts). Check with `measure_loudness`.
- Captions: `render_script` writes a short-chunk `.srt` next to the output (`caption_words` 3–6 for
  Reels). `burn_captions=true` renders them into the video.

## 7. Effects
`list_effects` shows 50+. Useful defaults: `podcast_polish` (clean voice), `punch` (cuts through on phone
speakers), `warmth`, `cinematic`. Character/space: `radio phone walkie_talkie megaphone intercom old_radio
cave cathedral stadium underwater robot ghost demon alien chipmunk whisperize lofi`. Parametric:
`pitch:-3`, `speed:1.1`, `reverb:wet=0.3,room=1.5`, `echo:delay=0.3`, `eq:low=2,high=-1`. Apply to
existing audio with `apply_effects`.

## 8. Rules
- **Cloning**: only with the speaker's explicit permission. Ask the user who the speaker is and confirm
  consent *before* calling `clone_voice(consent=true, consent_statement="…")`. Refuse to clone public
  figures or anyone who hasn't agreed, and never use voices to impersonate a real person deceptively.
- Don't regenerate cloud audio in loops to "try again"; fix the script/params, then render once.
- Report `fallback_from` if an engine failed and another one took over.
