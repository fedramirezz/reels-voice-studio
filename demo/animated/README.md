# Animated cartoon demo

A 35-second vertical short in the **"2D cartoon characters in a 3D toon world"** style. The voices, music bed,
ducking and loudness all come from reels-voice-studio. The picture is three.js rendered inside
[Remotion](https://www.remotion.dev/).

**Story:** Maya posts a video every day but has never recorded her own voice. Each voice she asks Claude for (hype
announcer, deadpan documentary narrator, pirate, robot, astronaut, villain) pops out of her laptop as a character
in her room.

## Credits

The look comes from [mromidev/claude-animated-shorts](https://github.com/mromidev/claude-animated-shorts)
(MIT License, © 2026 Mr omi). `src/look/` holds its ink-outline pass, lens blur, colour grade, two-tone shading,
character-card shading, painted textures and cartoon-character kit. Each file has an attribution header and small
changes: `toon.ts` gained a talking-mouth option. The story, script, room, characters, cameras and audio are our own.
None of that project's reference frames are used or included.

## Build it

Requirements: Node 18+, Python with reels-voice-studio installed (`pip install -e "../..[local]"`) and ffmpeg.

```bash
npm install
python make_audio.py                     # voice (examples/demo_cartoon.txt) + music + mix + src/timeline.json
./stills.sh out/check 72 267 539 953     # spot-check shots (contact sheet in out/check/sheet.jpg)
npx remotion render src/index.ts Demo out/video.mp4 --codec h264 --crf 17
python finish.py                         # mux the mix, QA every frame -> out/reels-voice-studio-cartoon.mp4
```

- `--engine elevenlabs` (or `openai`) on `make_audio.py` re-voices the short. Everything re-times itself from
  `src/timeline.json`: cuts, glides, pops, expressions, mouth flaps and the one-word captions.
- With no GPU (CI or a cloud container), add `--gl=swangle` to the Remotion commands. Expect about 4 s per frame.

## Files

| File | What it does |
|---|---|
| `make_audio.py` | Voices the script with reels-voice-studio. Writes the mix (music ducked 7 dB, −14 LUFS), word timings and a per-frame voice envelope. |
| `src/story.ts` | Shot list and cameras: cuts, ease-out glides, push-ins, impact kicks, dutch rolls. Also lens-blur focus, light changes, pops, expressions and talking. |
| `src/world.ts` | Maya's room: painted walls, wood floor, rug, window with a night city, desk, laptop, lamps and shelf. |
| `src/cast.ts` | The characters as lit, camera-facing cards. Also pop bursts, vanish puffs, contact shadows and music notes. |
| `src/Demo.tsx` | Post-processing chain (ink, lens blur, bloom, Neutral tone map, grade) and the caption overlay. |
| `finish.py` | Muxes picture and sound, then checks for black, white, frozen and popping frames and measures loudness. |
