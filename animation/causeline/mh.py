"""Load the MakeHuman base mesh (CC0) with body-shape targets, skeleton and skin weights.

Pure Python + numpy, no Blender import, so it can be tested on its own. Coordinates are
converted from MakeHuman (decimetres, Y up, facing +Z) to Blender (metres, Z up, facing -Y).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

CACHE = Path(__file__).resolve().parent.parent / ".cache" / "makehuman"

# Body shape: an average adult man, slightly stocky, mixed ethnicity weights.
DEFAULT_TARGETS = {
    "caucasian-male-young": 0.45,
    "african-male-young": 0.25,
    "asian-male-young": 0.30,
    "universal-male-young-averagemuscle-averageweight": 1.0,
    "universal-male-young-maxmuscle-averageweight": 0.25,
    "universal-male-young-averagemuscle-maxweight": 0.20,
    "male-young-averagemuscle-averageweight-idealproportions": 0.5,
}


def to_blender(v: np.ndarray) -> np.ndarray:
    return np.stack([v[:, 0], -v[:, 2], v[:, 1]], axis=1) * 0.1


@dataclass
class BaseMesh:
    verts: np.ndarray                     # (N, 3) blender coords
    groups: dict[str, list[list[int]]]    # group -> faces (vertex index lists)
    joints: dict[str, np.ndarray] = field(default_factory=dict)
    bones: dict = field(default_factory=dict)
    planes: dict = field(default_factory=dict)
    weights: dict[str, list[tuple[int, float]]] = field(default_factory=dict)

    def group_verts(self, *names: str) -> np.ndarray:
        idx = {i for n in names for f in self.groups.get(n, []) for i in f}
        return np.array(sorted(idx), dtype=int)

    def joint(self, name: str) -> np.ndarray:
        return self.joints[name]


def _read_obj(path: Path):
    verts, groups, cur = [], {}, "default"
    with open(path) as fh:
        for line in fh:
            if line.startswith("v "):
                verts.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("g "):
                cur = line.split()[1]
            elif line.startswith("f "):
                groups.setdefault(cur, []).append([int(p.split("/")[0]) - 1 for p in line.split()[1:]])
    return np.array(verts, dtype=float), groups


def _read_target(path: Path, n: int) -> np.ndarray:
    d = np.zeros((n, 3))
    with open(path) as fh:
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            i, x, y, z = line.split()
            d[int(i)] = (float(x), float(y), float(z))
    return d


def _open_eyes(m: BaseMesh, up=0.0032, down=0.0014):
    """The base mesh's lid gap is ~6 mm; stylized characters read better with ~10 mm. Lift the
    upper lid and drop the lower lid (skin only, both eyes) with smooth falloff."""
    V = m.verts
    for side in ("L", "R"):
        e = m.joints[f"eye.{side}____head"]
        rel = V[:13380] - e
        wx = np.clip(1 - (rel[:, 0] / 0.0175) ** 2, 0, 1)
        front = rel[:, 1] < 0.012
        upper = np.clip(1 - (rel[:, 2] - 0.001) / 0.014, 0, 1) * (rel[:, 2] > -0.0015)
        lower = np.clip(1 - (-0.0053 - rel[:, 2]) / 0.011, 0, 1) * (rel[:, 2] < -0.0025)
        dz = (up * upper - down * lower) * wx * front
        V[:13380, 2] += dz


def load(targets: dict[str, float] | None = None) -> BaseMesh:
    targets = DEFAULT_TARGETS if targets is None else targets
    raw, groups = _read_obj(CACHE / "base.obj")
    for name, w in targets.items():
        raw = raw + w * _read_target(CACHE / "targets" / f"{name}.target", len(raw))
    m = BaseMesh(verts=to_blender(raw), groups=groups)

    skel = json.loads((CACHE / "default.mhskel").read_text())
    m.joints = {k: m.verts[v].mean(axis=0) for k, v in skel["joints"].items()}
    _open_eyes(m)
    m.joints = {k: m.verts[v].mean(axis=0) for k, v in skel["joints"].items()}
    m.bones = skel["bones"]
    m.planes = skel["planes"]
    m.weights = {k: [(int(i), float(w)) for i, w in v] for k, v in json.loads((CACHE / "default_weights.mhw").read_text())["weights"].items()}
    return m
