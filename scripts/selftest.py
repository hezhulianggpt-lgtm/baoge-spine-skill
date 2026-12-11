"""Deterministic synthetic tests; no user artwork, image generation or network."""
import argparse
import copy
import json
from pathlib import Path
from PIL import Image, ImageDraw
from build_sequence import build, read, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path)
    args = parser.parse_args()
    work = Path(__file__).resolve().parent.parent / ".test-output"
    work.mkdir(exist_ok=True)
    frames = []
    for i in range(4):
        image = Image.new("RGBA", (64, 64))
        ImageDraw.Draw(image).polygon([(14 + i, 14), (45, 19 + i), (43 - i, 48), (17, 45 - i)], fill=(60 + i * 20, 120, 80, 255))
        image.save(work / f"frame-{i}.png")
        frames.append(f"frame-{i}.png")
    sheet = Image.new("RGBA", (128, 128))
    for i, file in enumerate(frames):
        with Image.open(work / file) as image:
            sheet.paste(image, ((i % 2) * 64, (i // 2) * 64))
    sheet.save(work / "sheet.png")
    source = {"skeleton": {"spine": "3.8.75"}, "bones": [{"name": "root", "scaleX": .5, "scaleY": .5}, {"name": "mount", "parent": "root", "x": 3}],
              "slots": [{"name": "old-front", "bone": "mount", "attachment": "old"}],
              "skins": [{"name": "default", "attachments": {"old-front": {"old": {"type": "region", "width": 10, "height": 10}}}}],
              "events": {"jump": {"int": 2}}, "animations": {
                  "run-front": {"bones": {"mount": {"rotate": [{}, {"time": .4, "angle": 5}]}}, "events": [{"name": "jump", "time": .1333, "int": 3}]},
                  "run-back": {"bones": {"mount": {"rotate": [{}, {"time": .3}]}}},
                  "appear": {"bones": {"mount": {"translate": [{}, {"time": .5}]}}},
                  "hide-front": {"slots": {"old-front": {"attachment": [{"name": None}]}}}}}
    write(work / "source.json", source)
    config = {"source": "source.json", "output": "build", "name": "test-character", "parentBone": "root", "placement": [0, 0], "unitsPerPixel": .3,
              "atlas": {"cell": 64, "columns": 4, "padding": 4, "maxSize": 1024}, "animations": {
                  "run-front": {"direction": "front", "sheet": "sheet.png", "columns": 2, "rows": 2, "loop": True},
                  "run-back": {"direction": "back", "frames": frames, "normalizeHeightTo": "run-front", "loop": True},
                  "appear": {"direction": "back", "reuse": "run-back", "order": [0, 1, 2, 3], "translate": [{"y": 20}, {"time": .5, "y": 0}], "color": [{"color": "ffffff00"}, {"time": .2, "color": "ffffffff"}]},
                  "hide-front": {"state": True, "hideDirections": ["front"]}}}
    write(work / "config.json", config)
    report = build(work / "config.json", args.runtime, force=True)
    generated = read(work / "build/test-character.json")
    assert report["atlas"]["regions"] == 8
    assert generated["skeleton"]["spine"] == source["skeleton"]["spine"]
    assert generated["bones"][:2] == source["bones"]
    assert generated["events"] == source["events"]
    assert generated["animations"]["run-front"]["events"] == source["animations"]["run-front"]["events"]
    assert generated["animations"]["run-front"]["slots"]["baoge-sequence-front"]["attachment"][-1]["time"] == .4
    assert generated["animations"]["hide-front"]["slots"]["baoge-sequence-front"]["attachment"][0]["name"] is None
    assert (work / "build/test-character-runtime.zip").is_file()
    checked = ["build", "registration_and_trim_offsets", "original_bones", "exact_event_values", "duration", "zero_state", "zip"]

    def refused(label, cfg, text):
        write(work / "bad.json", cfg)
        try:
            build(work / "bad.json", force=True)
        except ValueError as error:
            assert text.lower() in str(error).lower(), (label, error)
            checked.append(label)
        else:
            raise AssertionError("Accepted invalid case: " + label)

    for label, image, expected in [
        ("reject_opaque", Image.new("RGBA", (64, 64), (255, 255, 255, 255)), "transparent"),
        ("reject_empty", Image.new("RGBA", (64, 64)), "empty")]:
        image.save(work / "bad.png")
        cfg = copy.deepcopy(config)
        cfg["animations"]["run-front"] = {"direction": "front", "frames": ["bad.png"]}
        refused(label, cfg, expected)
    image = Image.new("RGBA", (64, 64))
    ImageDraw.Draw(image).rectangle((0, 10, 20, 30), fill="red")
    image.save(work / "bad.png")
    refused("reject_clipped", cfg, "edge")
    cfg = copy.deepcopy(config)
    del cfg["animations"]["run-back"]
    refused("reject_missing_action", cfg, "cover")
    cfg = copy.deepcopy(config)
    cfg["atlas"]["maxSize"] = 64
    refused("reject_atlas_overflow", cfg, "maxSize")
    unsupported = copy.deepcopy(source)
    unsupported["skeleton"]["spine"] = "4.3.00"
    write(work / "unsupported.json", unsupported)
    cfg = copy.deepcopy(config)
    cfg["source"] = "unsupported.json"
    refused("reject_version_relabel", cfg, "3.8")
    unsupported = copy.deepcopy(source)
    unsupported["skins"][0]["attachments"]["old-front"]["hook"] = {"type": "point"}
    write(work / "unsupported.json", unsupported)
    refused("reject_silent_hook_loss", cfg, "non-image")
    cfg = copy.deepcopy(config)
    cfg["output"] = "."
    refused("reject_source_overwrite", cfg, "output")
    if args.runtime:
        assert read(work / "build/runtime-check.json")["passed"]
        checked.append("real_spine_runtime_and_state_composition")
    write(work / "selftest-result.json", {"passed": True, "checks": checked, "runtimeProvided": bool(args.runtime)})
    print(json.dumps({"passed": True, "checks": len(checked), "runtimeProvided": bool(args.runtime)}, indent=2))


if __name__ == "__main__":
    main()
