"""Saved custom voices, A/B auditions, and consent-gated ElevenLabs voice cloning."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .models import VoiceSpec
from .presets import BASE_VOICES, MODIFIERS, REELS_PROFILES, resolve_voice

if TYPE_CHECKING:
    from .studio import Studio

_NAME = re.compile(r"^[a-z][a-z0-9_]{1,40}$")

CONSENT_REQUIREMENT = (
    "Voice cloning requires explicit consent. Pass consent=true AND a consent_statement naming the "
    "speaker and confirming they gave permission (e.g. 'This is my own voice' or 'Jane Doe gave me "
    "written permission to clone her voice for our channel'). Never clone a voice without permission."
)


class VoiceLibrary:
    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        self._data: dict[str, dict] | None = None

    @property
    def data(self) -> dict[str, dict]:
        if self._data is None:
            if self.path.is_file():
                try:
                    self._data = json.loads(self.path.read_text(encoding="utf-8")).get("voices", {})
                except (json.JSONDecodeError, OSError):
                    self._data = {}
            else:
                self._data = {}
        return self._data

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"version": 1, "voices": self.data}, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def save(self, name: str, base: str | VoiceSpec = "narrator", overrides: dict[str, Any] | None = None,
             description: str = "", overwrite: bool = True, extra: dict | None = None) -> VoiceSpec:
        key = name.strip().lower().replace(" ", "_").replace("-", "_")
        if not _NAME.match(key):
            raise ValueError("Voice names must be 2-41 chars: lowercase letters, digits and underscores.")
        if key in REELS_PROFILES or key in BASE_VOICES or key in MODIFIERS:
            raise ValueError(f"'{key}' is a built-in preset name; pick a different name.")
        if key in self.data and not overwrite:
            raise ValueError(f"A saved voice named '{key}' already exists.")
        spec = resolve_voice(base, overrides, library=self.data)
        spec.name, spec.category = key, "saved"
        if description:
            spec.description = description
        entry = spec.to_dict()
        entry["saved_from"] = base if isinstance(base, str) else base.name
        entry["saved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        entry.update(extra or {})
        self.data[key] = entry
        self._write()
        return spec

    def delete(self, name: str) -> bool:
        key = name.strip().lower()
        if key in self.data:
            del self.data[key]
            self._write()
            return True
        return False

    def get(self, name: str) -> dict | None:
        return self.data.get(name.strip().lower())


def audition(studio: "Studio", text: str, voices: list[str], *, engine: str | None = None,
             out_dir: str | Path | None = None, announce: bool = True, gap: float = 0.8,
             fmt: str = "mp3") -> dict:
    """Render the same line in several voices: one file each + one combined A/B reel."""
    from . import audio

    if not voices:
        raise ValueError("give at least one voice to audition")
    out_dir = Path(out_dir or studio.settings.output_dir / "auditions")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    results, parts = [], []
    for i, v in enumerate(voices, 1):
        try:
            clip, info = studio.render_line(text, v, engine=engine)
        except Exception as e:  # keep auditioning the rest
            results.append({"take": i, "voice": v, "error": str(e)})
            continue
        dst = out_dir / f"{stamp}_{i:02d}_{re.sub(r'[^a-z0-9_+]+', '_', v.lower())}.{fmt}"
        audio.export(clip, dst)
        results.append({"take": i, "voice": v, "file": str(dst), **{k: info[k] for k in ("engine", "engine_voice", "duration")}})
        if announce:
            label, _ = studio.render_line(f"Take {i}.", "narrator", engine=engine, effects=["volume:-3"])
            parts += [label, audio.silence(0.25)]
        parts += [clip, audio.silence(gap)]
    combined = None
    if parts:
        combined = out_dir / f"{stamp}_audition_all.{fmt}"
        tmp = audio.tmp_wav()
        audio.concat(parts, tmp)
        audio.export(tmp, combined)
    return {"text": text, "takes": results, "combined": str(combined) if combined else None,
            "tip": "Pick a take, then save it with save_voice (you can tweak speed/pitch/effects first)."}


def clone_voice(studio: "Studio", name: str, files: list[str | Path], *, consent: bool = False,
                consent_statement: str = "", description: str = "") -> dict:
    """Instant-clone a voice on ElevenLabs and save it to the library. Hard-gated on consent."""
    statement = (consent_statement or "").strip()
    if not consent or len(statement) < 12:
        raise PermissionError(CONSENT_REQUIREMENT)
    paths = [Path(f).expanduser() for f in files]
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"sample file(s) not found: {missing}")
    if not paths:
        raise ValueError("provide 1+ clean speech samples (30s–3min total works best)")
    from .engines import get_engine
    eng = get_engine("elevenlabs", studio.settings)
    voice_id = eng.clone(name, paths, description=description)  # type: ignore[attr-defined]
    spec = studio.library.save(
        name, "narrator", {"elevenlabs": voice_id}, description=description or f"Cloned voice ({name})",
        extra={"cloned": True, "consent_statement": statement,
               "consent_recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
    )
    return {"name": spec.name, "elevenlabs_voice_id": voice_id,
            "note": "Cloned voices only work on the ElevenLabs engine; other engines fall back to the narrator voice."}
