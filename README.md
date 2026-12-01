# 🎙️ reels-voice-studio

Voiceovers for **Instagram Reels, TikTok and YouTube Shorts**, plus any script, caption file or
document, driven by Claude. Ask in plain English ("make a deadpan nature-doc voiceover for my cat
video, land the punchline on the beat, duck the music") and Claude Code renders, aligns, mixes and
loudness-normalizes it.

- **3 pluggable engines** with automatic fallback: ElevenLabs, OpenAI, and **Kokoro (free, offline, no key)**
- **20 Reels narration profiles**, 29 base voices and 44 stackable emotion/character modifiers
- **52 audio effects**: podcast polish, punch, pitch, tempo, EQ, reverb, radio, phone, walkie-talkie, megaphone, cave, underwater, robot, ghost and more
- **Multi-speaker scripts** with inline styles, parameters, pauses, beat markers and timestamps
- **Edit-aware timing**: snap lines to the music's beat (auto-detected or BPM), pin to timestamps, or fit into SRT caption cues
- **Mixing**: music bed auto-ducked under speech, narration on video (duck / mix / replace), **−14 LUFS** loudness, short caption `.srt` files (optionally burned in)
- **Voice library**: save tweaked voices, A/B audition several voices on one line, consent-gated ElevenLabs cloning
- Exposed as an **MCP server** (16 tools) + a **Claude Code skill**, plus an `rvs` CLI

---

## Quick start

```bash
git clone https://github.com/<you>/reels-voice-studio.git
cd reels-voice-studio
./scripts/setup.sh          # venv + install + ffmpeg check + free offline model (~330 MB) + .env
```

Then open the folder in Claude Code:

```bash
claude
```

Approve the `reels-voice-studio` MCP server when asked, then ask for what you want:

> "Give me 3 hook options for a 20-second Reel about my sourdough fail, audition them in
> `warm_storyteller`, `sarcastic_commentary` and `deadpan_documentary`, then render the best one over
> `music.mp3` with lines on the beat."

<details>
<summary>Manual install</summary>

Requirements: Python 3.10+ and **ffmpeg** (`brew install ffmpeg` · `sudo apt install ffmpeg` · `winget install Gyan.FFmpeg`).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[all]"        # or just [local], [elevenlabs], [openai]
rvs download-local-model       # only for the free offline engine
cp .env.example .env           # add API keys if you have them
rvs engines                    # see what's ready
```

`.mcp.json` launches `.venv/bin/python`. On Windows change it to `.venv\\Scripts\\python.exe`, or point it
at any Python that has the package installed. Other MCP clients (Claude Desktop, etc.) can run
`rvs-mcp` (or `python -m reels_voice_studio.mcp_server`).
</details>

---

## Engines

| | ElevenLabs | OpenAI | Local (Kokoro) |
|---|---|---|---|
| Quality | ★★★★★ most natural | ★★★★ | ★★★½ surprisingly good |
| Acting directions (`instructions`) | partial (via stability/style) | ★ best (`gpt-4o-mini-tts`) | ✗ (use speed/pitch/pauses/fx) |
| Voice cloning | ✓ (consent-gated) | ✗ | ✗ (blend voices instead: `af_heart:0.6,am_adam:0.4`) |
| Cost | paid credits | paid per character | **free** |
| Works offline | ✗ | ✗ | ✓ CPU only |
| Key | `ELEVENLABS_API_KEY` | `OPENAI_API_KEY` | none |

`engine="auto"` tries `RVS_ENGINE_ORDER` (default `elevenlabs,openai,local`) and skips anything not
configured. If a request fails (network, quota), the next engine takes over and the result reports
`fallback_from`. Every preset maps to a voice on **every** engine, so scripts are portable.

---

## Voices

A voice is an **expression**: `profile` + any number of `+modifiers` and `key=value` overrides.

```
energetic_coach
warm_storyteller+nostalgic+whisper
deadpan_documentary+tired+pitch=-1
local:bf_emma+excited            # raw engine voice
my_saved_voice+angry
```

**Reels profiles** (`rvs voices -c reels`): `deadpan_documentary`, `explainer`, `warm_storyteller`,
`energetic_coach`, `dramatic_reveal`, `hype_announcer`, `true_crime`, `horror_narrator`,
`storytime_bestie`, `sarcastic_commentary`, `nature_doc`, `news_flash`, `product_demo`, `asmr_calm`,
`motivational_speech`, `sports_hype`, `cozy_recipe`, `fun_facts`, `luxury_ad`, `podcast_clip`.

**Base voices**: narrators (neutral, female, deep, British), young creators, news anchor, radio DJ,
teacher, ASMR, grandma/grandpa, kid, Aussie, Southern, corporate, gamer, sportscaster, movie trailer,
villain, hero, witch, robot, Spanish and French.

**Modifiers**: emotions `happy excited sad angry scared nervous calm confident sarcastic deadpan
whisper shouting warm nostalgic mysterious suspenseful playful serious romantic tired fast slow punchy`
· characters `pirate robot ghost alien demon chipmunk giant fairy detective announcer_pa pilot astronaut
phone_call radio_host underwater in_a_cave cathedral monster cyborg old_movie dreamy`.

Overrides: `speed` (0.5–2), `pitch` (semitones), `volume` (dB), `stability`/`similarity`/`style`
(ElevenLabs), `instructions` (acting direction), `fx`, `pause_after`, and per-engine voice pins
`local=… openai=… elevenlabs=…`.

```bash
rvs describe "dramatic_reveal+whisper"                       # see the resolved settings
rvs audition "You won't believe this." explainer true_crime hype_announcer
rvs save-voice gary --base "deadpan_documentary+tired" --set pitch=-1 --fx radio
```

---

## Scripts

```text
@cast NARRATOR = deadpan_documentary
@cast COACH    = energetic_coach+excited
@gap 0.25

[NARRATOR pause_after=0.3s]: This is Gary. Gary has not been to the gym in four hundred days.
[beat]
[COACH]: Today… [pause 0.4s] that changes.
[beat]
[NARRATOR slow]: Gary has already sat down.
[beat]
[COACH shouting speed=1.15]: GET UP, GARY!
```

| Syntax | Meaning |
|---|---|
| `[NAME style style key=val]: text` | speaker, styles (modifiers or a voice name) and params |
| `NAME (style, key=val): text` | screenplay style (CAPS name) |
| plain line | continues the previous speaker |
| `@cast NAME = voice+mods` | map speaker → voice (otherwise: a preset with that name, or auto-cast distinct voices) |
| `@default voice`, `@gap 0.3` | defaults |
| `[pause 0.6s]`, `[pause=600ms]` | silence (also inline) |
| `[beat]`, `[beat 8]`, `[beat +2]` | next line on the next beat / beat #8 / skip 2 beats |
| `@00:04.5 [NAME]: …` or `at=4.5` | pin a line to an absolute time |
| `[whisper] text` inline | switch style mid-line |
| `# comment` | ignored |

Documents (`.txt`/`.md`) are narrated with `rvs narrate file.md`. Headings, lists and links are cleaned up and paced.

---

## Reels workflows

**Voiceover on the beat**
```bash
rvs script examples/hook_and_beats.txt --music track.mp3 --detect-beats --beat-every 2 -o gary.mp3
# or: --bpm 120 --beat-offset 0.05   |   --beats 0.5,1.5,3.0   |   --align beats (snap every line)
```

**Narration onto a video** (original audio ducked under the voice, music bed, captions burned in)
```bash
rvs script examples/storytime.txt --video clip.mp4 --video-mode duck --music bed.mp3 --burn-captions -o reel.mp4
```
`--video-mode mix` keeps the original at full level; `replace` drops it. The video stream is copied
untouched unless captions are burned. A voice-only stem is saved next to the video for re-edits.

**Dub from captions** (each line starts at its cue; overlong lines are sped up to fit, up to 1.25×)
```bash
rvs dub examples/captions.srt -v explainer --video clip.mp4
```

**Mix an existing voiceover**
```bash
rvs mix voice.wav --music bed.mp3 --music-db -20 --duck-db 10 -o final.mp3
rvs loudness final.mp3      # Reels/TikTok/Shorts target ≈ -14 LUFS, -1 dBTP
```

**Effects on any audio**
```bash
rvs effects                                   # list all 52
rvs fx line.wav walkie_talkie                  # device
rvs fx line.wav "pitch:-4" "reverb:wet=0.4,room=2" "eq:low=3"
```

Every render returns JSON with file paths, per-line start/end times, engines used, the cast, loudness
and any warnings (e.g. a line overrunning its caption cue, or a Reel that's long for retention).

### MCP tools

`list_engines` · `list_voices` · `describe_voice` · `speak` · `render_script` · `dub_subtitles` ·
`narrate_document` · `audition_voices` · `save_voice` · `delete_voice` · `list_effects` ·
`apply_effects` · `mix_reel` · `detect_beats` · `measure_loudness` · `clone_voice`

The skill at `.claude/skills/reels-voice-studio/SKILL.md` teaches Claude hook writing, words-per-second
budgets, pause placement, beat and caption timing, ducking levels and voice choice per content type.

---

## Environment variables

| Variable | Default | |
|---|---|---|
| `ELEVENLABS_API_KEY` | – | enables ElevenLabs |
| `OPENAI_API_KEY` | – | enables OpenAI |
| `RVS_DEFAULT_ENGINE` | `auto` | `auto` / `elevenlabs` / `openai` / `local` |
| `RVS_ENGINE_ORDER` | `elevenlabs,openai,local` | auto + fallback order |
| `ELEVENLABS_MODEL` | `eleven_multilingual_v2` | |
| `OPENAI_TTS_MODEL` | `gpt-4o-mini-tts` | `tts-1`/`tts-1-hd` use native speed instead of directions |
| `RVS_DEFAULT_VOICE` | `narrator` | |
| `RVS_OUTPUT_DIR` | `output` | |
| `RVS_TARGET_LUFS` | `-14` | |
| `RVS_LIBRARY_PATH` | `~/.config/reels-voice-studio/library.json` | saved voices |
| `RVS_KOKORO_DIR` | `~/.cache/reels-voice-studio/kokoro` | offline model |

Put them in `.env` (git-ignored). Real environment variables win over `.env`.

---

## Voice cloning & ethics

`clone_voice` (ElevenLabs) refuses to run unless `consent=true` **and** a `consent_statement` naming
the speaker is provided; the statement is stored with the voice. Only clone your own voice or a voice
you have explicit permission to use. Don't impersonate real people, and label AI voices where
platforms require it (Instagram, TikTok and YouTube all have AI-content disclosure settings).

---

## Project layout

```
src/reels_voice_studio/
  engines/        base.py, elevenlabs_engine.py, openai_engine.py, local_engine.py, mock_engine.py
  presets/        voices.py (base), reels.py (Reels profiles), modifiers.py (emotions & characters)
  effects/        chain.py (52 ffmpeg effects, composable chains)
  script.py       script + Markdown parsing
  reels.py        beats, SRT/captions, timeline placement, ducking, video mixing, loudness
  library.py      saved voices, auditions, consent-gated cloning
  studio.py       orchestration
  mcp_server.py   MCP server
  cli.py          `rvs` CLI
.claude/skills/reels-voice-studio/SKILL.md
examples/         sample scripts, captions and a Markdown article
tests/            42 tests (mock engine, no keys or model needed)
```

## Development

```bash
pip install -e ".[all,dev]"
pytest            # runs offline with the mock engine
ruff check src tests
```

## Push to GitHub

```bash
gh repo create reels-voice-studio --private --source . --push
```

Or create an empty repo on github.com, then:

```bash
git remote add origin https://github.com/<you>/reels-voice-studio.git
git push -u origin main
```

`.env`, `output/` and model weights are git-ignored, so keys and renders never get committed.

## License

MIT
