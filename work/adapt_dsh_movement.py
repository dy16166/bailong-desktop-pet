"""Build the standalone manifest from the DSH white-dragon motion clips."""
from __future__ import annotations

import json
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MOVEMENT_SOURCE = ROOT / "work" / "movement-source"
ASSET_ROOT = ROOT / "outputs" / "白龙桌宠素材"
VIDEO_ROOT = ASSET_ROOT / "透明WebM"
MANIFEST_PATH = ASSET_ROOT / "素材清单.json"


def times_ms(path: Path) -> list[int]:
    # The container advertises 60 Hz. Its actual pictures have variable spacing.
    cmd = [str(ROOT / 'tools/ffmpeg.exe'), '-v', 'error', '-i', str(path),
           '-map', '0:v:0', '-c:v', 'copy', '-f', 'framecrc', 'pipe:1']
    report = subprocess.check_output(cmd, encoding='utf8').splitlines()
    tb = Fraction(next(s.split(':', 1)[1].strip() for s in report if s.startswith('#tb 0:')))
    pts = [round(int(s.split(',')[2]) * tb * 1000) for s in report if s.startswith('0,')]
    if not pts or pts[0] != 0 or pts != sorted(set(pts)):
        raise ValueError(f'Invalid frame times: {path}')
    return pts


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    old = {item["id"]: item for item in manifest["movementAnimations"]}
    base_ids = {
        "move01right": old.get("move01right", old.get("dsh-walk", {})),
        "move02": old.get("move02", old.get("dsh-run", {})),
        "move03right": old.get("move03right", old.get("dsh-fly", {})),
    }
    movements = (
        ("dsh-walk", "走路", "走路.webm", "move01right", 1500, 3542, "walk"),
        ("dsh-run", "跑步", "跑步.webm", "move02", 3000, 9500, "run"),
        ("dsh-fly", "飞行", "飞行.webm", "move03right", 3000, 7900, "fly"),
    )
    adapted = []
    for item_id, name, source_name, base_id, move_start, move_stop, filename in movements:
        source = MOVEMENT_SOURCE / source_name
        if not source.is_file():
            raise FileNotFoundError(source)
        target_name = f"codex_{filename}.webm"
        target = VIDEO_ROOT / target_name
        shutil.copy2(source, target)
        base = base_ids[base_id]
        item = {
            "id": item_id,
            "name": name,
            "file": f"透明WebM/{target_name}",
            "playbackFile": f"透明WebM/{target_name}",
            "durationMs": base["durationMs"],
            "moveStartMs": move_start,
            "moveStopMs": move_stop,
            # Artwork is facing left. Decode to a canonical right-facing clip
            # before applying the renderer's leftward mirror, just like idle.
            "sourceFacing": "left",
            "playbackFacing": "right",
            "skipTransparentOpening": True,
            "fps": 24,
            "frameTimesMs": times_ms(target),
            "mirrorHorizontal": True,
            # The captured run and flight already reach the source boundaries.
            # Preserve every horizontal pixel when rendering the outstretched wings.
            "renderScale": base.get("renderScale", 1.0) if filename=="walk" else 1.0,
            "renderOffset": [base.get("renderOffset",[0,0])[0] if filename=="walk" else 0.0,
                             base.get("renderOffset",[0,0])[1]],
            "renderAnchor": base.get("renderAnchor", "bottom-center"),
        }
        if filename == "walk":
            item["number"] = "01"
            item["movementSpeed"] = 0.5
        elif filename == "run":
            item["number"] = "02"
            item["movementSpeed"] = 1.0
        else:
            item["number"] = "03"
            item["movementSpeed"] = 0.65
            item["movementAngleRange"] = [45, 80]
        adapted.append(item)
    manifest["movementAnimations"] = adapted
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Adapted 3 movement clips with 1.5s / 3s lead-ins and mirrored leftward playback.")


if __name__ == "__main__":
    main()
