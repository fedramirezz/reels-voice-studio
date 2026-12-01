"""`rvs` command line: the same features as the MCP server, for terminals and scripts."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import audio, reels
from .config import get_settings
from .effects import list_effects
from .engines import download_models, engines_info, get_engine
from .library import audition
from .presets import list_presets
from .studio import Studio


def _print(obj) -> None:
    def default(o):
        return o.to_dict() if hasattr(o, "to_dict") else str(o)
    print(json.dumps(obj, indent=2, default=default))


def _kv(pairs: list[str] | None) -> dict:
    out = {}
    for p in pairs or []:
        k, _, v = p.partition("=")
        out[k.strip()] = v.strip()
    return out


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rvs", description="Reels Voice Studio")
    p.add_argument("--engine", "-e", default=None, help="auto | elevenlabs | openai | local | mock")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("speak", help="text -> audio")
    s.add_argument("text", help="text, or @file.txt to read from a file")
    s.add_argument("--voice", "-v")
    s.add_argument("--fx", action="append", help="effect step, repeatable (e.g. --fx radio --fx reverb:wet=0.2)")
    s.add_argument("--set", action="append", metavar="KEY=VAL", help="override: speed=1.1 pitch=-2 ...")
    s.add_argument("--out", "-o")
    s.add_argument("--no-normalize", action="store_true")

    s = sub.add_parser("script", help="render a script file (multi-speaker, beats, music, video)")
    s.add_argument("file")
    s.add_argument("--out", "-o")
    s.add_argument("--cast", action="append", metavar="SPEAKER=VOICE")
    s.add_argument("--align", default="auto", choices=["auto", "sequential", "beats", "cues"])
    s.add_argument("--bpm", type=float)
    s.add_argument("--beat-offset", type=float, default=0.0)
    s.add_argument("--beat-every", type=int, default=1)
    s.add_argument("--beats", help="comma-separated beat times in seconds")
    s.add_argument("--detect-beats", action="store_true", help="detect beats from --music")
    s.add_argument("--cues", help="SRT file: line i starts at cue i")
    s.add_argument("--music")
    s.add_argument("--music-db", type=float, default=-18.0)
    s.add_argument("--duck-db", type=float, default=10.0)
    s.add_argument("--video")
    s.add_argument("--video-mode", default="duck", choices=["duck", "mix", "replace"])
    s.add_argument("--burn-captions", action="store_true")
    s.add_argument("--no-captions", action="store_true")

    s = sub.add_parser("dub", help="voice an SRT at its timestamps")
    s.add_argument("srt")
    s.add_argument("--voice", "-v")
    s.add_argument("--video")
    s.add_argument("--video-mode", default="duck", choices=["duck", "mix", "replace"])
    s.add_argument("--music")
    s.add_argument("--out", "-o")

    s = sub.add_parser("narrate", help="narrate a .txt/.md document")
    s.add_argument("file")
    s.add_argument("--voice", "-v")
    s.add_argument("--music")
    s.add_argument("--out", "-o")

    s = sub.add_parser("audition", help="same line, several voices")
    s.add_argument("text")
    s.add_argument("voices", nargs="+")
    s.add_argument("--no-announce", action="store_true")

    s = sub.add_parser("voices", help="list presets (or an engine's raw voices)")
    s.add_argument("--category", "-c")
    s.add_argument("--raw", action="store_true", help="list the --engine's own voices")

    s = sub.add_parser("describe", help="show the resolved settings of a voice expression")
    s.add_argument("voice")

    s = sub.add_parser("save-voice", help="save a tweaked voice")
    s.add_argument("name")
    s.add_argument("--base", default="narrator")
    s.add_argument("--set", action="append", metavar="KEY=VAL")
    s.add_argument("--fx", action="append")
    s.add_argument("--description", default="")

    s = sub.add_parser("delete-voice")
    s.add_argument("name")

    sub.add_parser("effects", help="list effects")
    s = sub.add_parser("fx", help="apply effects to an audio file")
    s.add_argument("input")
    s.add_argument("chain", nargs="+")
    s.add_argument("--out", "-o")

    s = sub.add_parser("mix", help="mix a voiceover with music and/or a video")
    s.add_argument("voice")
    s.add_argument("--music")
    s.add_argument("--music-db", type=float, default=-18.0)
    s.add_argument("--duck-db", type=float, default=10.0)
    s.add_argument("--video")
    s.add_argument("--video-mode", default="duck", choices=["duck", "mix", "replace"])
    s.add_argument("--offset", type=float, default=0.0)
    s.add_argument("--out", "-o")

    s = sub.add_parser("beats", help="detect BPM/beats of a music file")
    s.add_argument("music")
    s = sub.add_parser("loudness", help="measure LUFS")
    s.add_argument("file")

    sub.add_parser("engines", help="engine status")
    s = sub.add_parser("download-local-model", help="download the free offline Kokoro model (~330 MB)")
    s.add_argument("--dir")
    sub.add_parser("mcp", help="run the MCP server on stdio")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    st = Studio(engine=args.engine)
    try:
        if args.cmd == "speak":
            text = Path(args.text[1:]).read_text() if args.text.startswith("@") else args.text
            _print(st.speak(text, args.voice, out=args.out, effects=args.fx, overrides=_kv(args.set),
                            normalize=not args.no_normalize))
        elif args.cmd == "script":
            beats = [float(b) for b in args.beats.split(",")] if args.beats else None
            _print(st.render_script(Path(args.file).read_text(), out=args.out, cast=_kv(args.cast),
                                    align=args.align, beats=beats, bpm=args.bpm, beat_offset=args.beat_offset,
                                    beat_every=args.beat_every, detect_beats_from_music=args.detect_beats,
                                    cues_srt=args.cues, music=args.music, music_db=args.music_db,
                                    duck_db=args.duck_db, video=args.video, video_mode=args.video_mode,
                                    captions=not args.no_captions, burn_captions=args.burn_captions))
        elif args.cmd == "dub":
            _print(st.dub_srt(args.srt, voice=args.voice, video=args.video, video_mode=args.video_mode,
                              music=args.music, out=args.out, captions=False))
        elif args.cmd == "narrate":
            _print(st.narrate_document(args.file, voice=args.voice, music=args.music, out=args.out))
        elif args.cmd == "audition":
            _print(audition(st, args.text, args.voices, announce=not args.no_announce))
        elif args.cmd == "voices":
            if args.raw:
                _print(get_engine(args.engine or "local").list_voices())
            else:
                for row in list_presets(args.category, st.library.data):
                    print(f"{row['category']:<10} {row['name']:<24} {row['description']}")
        elif args.cmd == "describe":
            _print(st.resolve(args.voice).to_dict())
        elif args.cmd == "save-voice":
            ov = _kv(args.set)
            if args.fx:
                ov["effects"] = args.fx
            _print(st.library.save(args.name, args.base, ov, description=args.description).to_dict())
        elif args.cmd == "delete-voice":
            _print({"deleted": st.library.delete(args.name)})
        elif args.cmd == "effects":
            for e in list_effects():
                params = ", ".join(f"{k}={v}" for k, v in e["params"].items())
                print(f"{e['category']:<10} {e['name']:<18} {e['description']}" + (f"  [{params}]" if params else ""))
        elif args.cmd == "fx":
            _print(st.process_file(args.input, args.chain, out=args.out))
        elif args.cmd == "mix":
            if args.video:
                dst = st.output_path(args.out, "reel", "mp4")
                _print(reels.mix_into_video(args.video, args.voice, dst, mode=args.video_mode, music=args.music,
                                            music_db=args.music_db, duck_music_db=args.duck_db,
                                            voice_offset=args.offset, target_lufs=st.settings.target_lufs))
            else:
                dst = st.output_path(args.out, "reel-mix", "mp3")
                _print(reels.mix(args.voice, dst, music=args.music, music_db=args.music_db,
                                 duck_music_db=args.duck_db, voice_offset=args.offset,
                                 target_lufs=st.settings.target_lufs))
        elif args.cmd == "beats":
            info = reels.detect_beats(args.music)
            info["beats"] = info["beats"][:32]
            _print(info)
        elif args.cmd == "loudness":
            _print(audio.measure_loudness(args.file))
        elif args.cmd == "engines":
            _print(engines_info())
        elif args.cmd == "download-local-model":
            target = Path(args.dir).expanduser() if args.dir else get_settings().kokoro_dir
            print(f"Model ready in {download_models(target)}")
        elif args.cmd == "mcp":
            from .mcp_server import main as run
            run()
    except Exception as e:  # friendly one-line errors for the terminal
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
