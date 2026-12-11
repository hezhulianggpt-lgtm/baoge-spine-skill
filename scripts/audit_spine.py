"""Audit exported Spine JSON without inferring visual action semantics."""
import argparse
import json
from pathlib import Path


def duration(value):
    if isinstance(value, dict):
        own = value.get("time", 0)
        return max([float(own) if isinstance(own, (int, float)) else 0] + [duration(v) for v in value.values()])
    if isinstance(value, list):
        return max((duration(v) for v in value), default=0)
    return 0


def audit(data):
    return {
        "version": data.get("skeleton", {}).get("spine"),
        "bones": data.get("bones", []),
        "slots": data.get("slots", []),
        "skins": [s["name"] for s in data.get("skins", [])] if isinstance(data.get("skins"), list) else list(data.get("skins", {})),
        "events": data.get("events", {}),
        "actions": [{"name": name, "duration": duration(a), "zeroDuration": duration(a) == 0,
                     "events": a.get("events", []), "boneTimelines": list(a.get("bones", {})),
                     "slotTimelines": a.get("slots", {}), "direction": "requires_visual_mapping"}
                    for name, a in data.get("animations", {}).items()],
        "note": "Names and zero-duration states do not establish visual meaning; inspect playback and game calls."
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    if args.source.suffix.lower() != ".json":
        p.error("Export binary/native skeleton to matching-version JSON first; this script does not decode .skel/.spine")
    result = json.dumps(audit(json.loads(args.source.read_text(encoding="utf-8-sig"))), ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result + "\n", encoding="utf-8")
    else:
        print(result)
