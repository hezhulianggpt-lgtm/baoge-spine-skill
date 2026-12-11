"""Pack full-pose raster frames into genuine Spine 3.8 region timelines."""
import argparse
import copy
import json
import math
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from PIL import Image
from audit_spine import audit, duration


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def pow2(n):
    return 1 << max(0, int(n - 1).bit_length())


def foreground(image):
    alpha = image.getchannel("A")
    box = alpha.point(lambda v: 255 if v > 24 else 0).getbbox()
    if box is None:
        raise ValueError("Empty frame")
    histogram = alpha.histogram()
    if not histogram[0]:
        raise ValueError("No truly transparent background: alpha=0 pixels required")
    if box[0] == 0 or box[1] == 0 or box[2] == image.width or box[3] == image.height:
        raise ValueError("Foreground touches a source-cell edge; redraw padding, do not hide clipping by padding later")
    return box


def build(config_path, runtime=None, force=False):
    config_path = Path(config_path).resolve()
    config = read(config_path)
    base = config_path.parent
    resolve = lambda p: (base / p).resolve()
    source = resolve(config["source"])
    data = read(source)
    version = str(data.get("skeleton", {}).get("spine", ""))
    if not version.startswith("3.8."):
        raise ValueError("Only actual Spine 3.8 input is supported; changing version strings is not conversion")
    if data.get("path"):
        raise ValueError("Path constraints require explicit migration before sequence conversion")
    if any(a.get("deform") for a in data.get("animations", {}).values()):
        raise ValueError("Deform timelines require explicit migration before sequence conversion")
    skins = data.get("skins", [])
    if not isinstance(skins, list) or any(s.get("name") != "default" for s in skins):
        raise ValueError("Only the 3.8 default-skin array is supported; migrate other skins explicitly")
    for skin in skins:
        for attachments in skin.get("attachments", {}).values():
            if any(a.get("type", "region") not in ("region", "mesh", "linkedmesh") for a in attachments.values()):
                raise ValueError("Non-image attachments need explicit migration; their semantics cannot be discarded")
    specs = config["animations"]
    if set(specs) != set(data.get("animations", {})):
        raise ValueError("Animation configuration must exactly cover original names; audit missing/extra actions")
    name = config.get("name", "character")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Unsafe output filename")
    out = resolve(config["output"])
    if source.is_relative_to(out) or config_path.is_relative_to(out):
        raise ValueError("Output must not contain source/config; use a separate generated directory")
    if out.exists() and any(out.iterdir()) and not force:
        raise ValueError("Output is not empty; choose a new version or explicitly use --force")
    reserved = "baoge-sequence-"
    parent = config.get("parentBone", data["bones"][0]["name"])
    if parent not in {b["name"] for b in data["bones"]}:
        raise ValueError("parentBone does not exist")
    if any(b["name"].startswith(reserved) for b in data["bones"]) or any(s["name"].startswith(reserved) for s in data.get("slots", [])):
        raise ValueError("Input already contains generated sequence names")
    units = float(config.get("unitsPerPixel", 0.2))
    if not math.isfinite(units) or units <= 0:
        raise ValueError("unitsPerPixel must be finite and positive")
    placement = config.get("placement", [0, 0])
    if len(placement) != 2 or not all(math.isfinite(float(x)) for x in placement):
        raise ValueError("placement must be a finite [x,y]")
    sequences, bounds, input_paths = {}, {}, {source, config_path}
    for action, spec in specs.items():
        d = duration(data["animations"][action])
        if spec.get("state"):
            if d != 0 or not isinstance(spec.get("hideDirections"), list):
                raise ValueError("State mapping must have original duration zero and explicit hideDirections")
            continue
        if d <= 0:
            raise ValueError("Zero-duration states need explicit state mapping")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", spec.get("direction", "")):
            raise ValueError("Every non-state action needs a safe direction identifier")
        if spec.get("reuse"):
            continue
        frames = []
        if "frames" in spec:
            for file in spec["frames"]:
                p = resolve(file)
                input_paths.add(p)
                with Image.open(p) as image:
                    frames.append(image.convert("RGBA"))
            if len({f.size for f in frames}) != 1:
                raise ValueError("Frame canvases differ; establish fixed registration before packing")
        elif "sheet" in spec:
            p = resolve(spec["sheet"])
            input_paths.add(p)
            columns, rows = int(spec["columns"]), int(spec["rows"])
            if columns < 1 or rows < 1:
                raise ValueError("Invalid grid")
            with Image.open(p) as image:
                image = image.convert("RGBA")
                for row in range(rows):
                    for col in range(columns):
                        frames.append(image.crop((round(col * image.width / columns), round(row * image.height / rows),
                                                  round((col + 1) * image.width / columns), round((row + 1) * image.height / rows))))
            w, h = max(f.width for f in frames), max(f.height for f in frames)
            padded = []
            for frame in frames:
                canvas = Image.new("RGBA", (w, h))
                canvas.paste(frame, (0, 0))
                padded.append(canvas)
            frames = padded
        else:
            raise ValueError("Action needs sheet, frames, or reuse: " + action)
        if not frames:
            raise ValueError("No frames: " + action)
        sequences[action] = frames
        bounds[action] = [foreground(f) for f in frames]
    if any(p.is_relative_to(out) for p in input_paths):
        raise ValueError("Input artwork must not live in the output directory")
    for action, spec in specs.items():
        if spec.get("reuse") and spec["reuse"] not in sequences:
            raise ValueError("reuse must refer directly to an image-backed action, not a state or chained reuse")
    directions = list(dict.fromkeys(s["direction"] for s in specs.values() if not s.get("state")))
    if not directions:
        raise ValueError("At least one image-backed direction is required")
    for spec in specs.values():
        if spec.get("state") and not set(spec["hideDirections"]).issubset(directions):
            raise ValueError("Unknown direction in hideDirections")
    atlas_spec = config.get("atlas", {})
    cell, columns, pad, maximum = (int(atlas_spec.get(k, v)) for k, v in (("cell", 256), ("columns", 8), ("padding", 6), ("maxSize", 4096)))
    if columns <= 0 or pad < 2 or cell <= pad * 2 or maximum < cell:
        raise ValueError("Invalid atlas dimensions/padding")
    count = sum(map(len, sequences.values()))
    width, height = pow2(min(columns, count) * cell), pow2(math.ceil(count / columns) * cell)
    if max(width, height) > maximum:
        raise ValueError("Atlas exceeds maxSize; choose smaller cells or explicit multiple-asset strategy")
    result = copy.deepcopy(data)
    result["skeleton"] = {**data["skeleton"], "images": "./", "hash": "baoge-sequence-v1"}
    result["skeleton"].pop("audio", None)
    result.setdefault("slots", [])
    for slot in result["slots"]:
        slot.pop("attachment", None)
    result["skins"] = [{"name": "default", "attachments": {}}]
    for direction in directions:
        slot = reserved + direction
        result["bones"].append({"name": slot, "parent": parent, "x": placement[0], "y": placement[1]})
        result["slots"].append({"name": slot, "bone": slot})
        result["skins"][0]["attachments"][slot] = {}
    image = Image.new("RGBA", (width, height))
    atlas = [f"{name}.png", f"size: {width},{height}", "format: RGBA8888", "filter: Linear,Linear", "repeat: none"]
    regions, frame_report = {}, []
    slot_defs = {s["name"]: s for s in result["slots"]}
    for action_index, (action, frames) in enumerate(sequences.items()):
        spec = specs[action]
        boxes = bounds[action]
        first = boxes[0]
        anchor = spec.get("anchor", [(first[0] + first[2]) / 2, first[3]])
        scale = units * float(spec.get("scale", 1))
        normalize = spec.get("normalizeHeightTo")
        if normalize:
            if normalize not in bounds:
                raise ValueError("normalizeHeightTo must refer to image-backed action")
            target = bounds[normalize][0]
            scale *= (target[3] - target[1]) / (first[3] - first[1])
        if scale <= 0 or not math.isfinite(scale):
            raise ValueError("Invalid action scale")
        regions[action] = []
        for index, (frame, box) in enumerate(zip(frames, boxes)):
            region = f"pose_{action_index:03d}_{index:03d}"
            crop = frame.crop(box)
            crop.thumbnail((cell - pad * 2, cell - pad * 2), Image.Resampling.LANCZOS)
            n = len(frame_report)
            x, y = (n % columns) * cell + pad, (n // columns) * cell + pad
            image.paste(crop, (x, y))
            atlas += [region, "  rotate: false", f"  xy: {x}, {y}", f"  size: {crop.width}, {crop.height}",
                      f"  orig: {crop.width}, {crop.height}", "  offset: 0, 0", "  index: -1"]
            slot = reserved + spec["direction"]
            result["skins"][0]["attachments"][slot][region] = {
                "type": "region", "path": region,
                "x": ((box[0] + box[2]) / 2 - anchor[0]) * scale,
                "y": (anchor[1] - (box[1] + box[3]) / 2) * scale,
                "width": (box[2] - box[0]) * scale, "height": (box[3] - box[1]) * scale}
            regions[action].append(region)
            frame_report.append({"action": action, "frame": index, "region": region, "sourceBounds": box,
                                 "uniformUnitsPerPixel": scale, "atlasRect": [x, y, crop.width, crop.height]})
            if "attachment" not in slot_defs[slot] and spec["direction"] == directions[0]:
                slot_defs[slot]["attachment"] = region
    coverage = []
    for action, spec in specs.items():
        old = data["animations"][action]
        animation = result["animations"][action]
        d = duration(old)
        slots = animation.setdefault("slots", {})
        for timeline in slots.values():
            if "attachment" in timeline:
                timeline["attachment"] = [{"name": None}]
        if spec.get("state"):
            for direction in spec["hideDirections"]:
                slots[reserved + direction] = {"attachment": [{"name": None}]}
            coverage.append({"name": action, "duration": d, "state": True, "hideDirections": spec["hideDirections"]})
            continue
        source_action = spec.get("reuse", action)
        if specs[source_action]["direction"] != spec["direction"]:
            raise ValueError("Cross-direction reuse requires explicit artwork mapping")
        order = spec.get("order", list(range(len(regions[source_action]))))
        if not order or any(not isinstance(i, int) or i < 0 or i >= len(regions[source_action]) for i in order):
            raise ValueError("Invalid order indexes")
        for direction in directions:
            slots[reserved + direction] = {"attachment": [{"name": None}], "color": [{"color": "ffffffff"}]}
        slot = reserved + spec["direction"]
        track = [{"time": round(d * i / len(order), 7), "name": regions[source_action][k]} for i, k in enumerate(order)]
        track.append({"time": d, "name": regions[source_action][order[-1]]})
        slots[slot]["attachment"] = track
        if "color" in spec:
            if duration(spec["color"]) > d:
                raise ValueError("Color timeline extends original duration")
            slots[slot]["color"] = spec["color"]
        if "translate" in spec:
            if duration(spec["translate"]) > d:
                raise ValueError("Translation timeline extends original duration")
            animation.setdefault("bones", {})[slot] = {"translate": spec["translate"]}
        coverage.append({"name": action, "duration": d, "direction": spec["direction"], "loop": bool(spec.get("loop")),
                         "frames": len(order), "uniqueFrames": len(set(order)), "events": old.get("events", []),
                         "reuse": spec.get("reuse")})
    out.mkdir(parents=True, exist_ok=True)
    write(out / f"{name}.json", result)
    (out / f"{name}.atlas").write_text("\n".join(atlas) + "\n", encoding="utf-8")
    image.save(out / f"{name}.png", compress_level=9)
    write(out / "source-audit.json", audit(data))
    manifest = {"name": name, "spineVersion": version, "type": "Spine 3.8 sequence-frame runtime asset",
                "atlas": {"width": width, "height": height, "regions": count, "decodedRgbaBytes": width * height * 4},
                "coverage": coverage, "frames": frame_report, "sourceBoneNamesPreserved": True,
                "nativeSpineProject": False, "runtimeValidation": "pending", "cocosComponentRender": "not_verified",
                "gameSceneIntegration": "not_verified", "visualQuality": "requires_review"}
    write(out / "manifest.json", manifest)
    package_files = [f"{name}.json", f"{name}.atlas", f"{name}.png", "manifest.json", "source-audit.json"]
    if runtime:
        runtime = Path(runtime).resolve()
        if not runtime.is_file() or runtime.is_relative_to(out):
            raise ValueError("Runtime must be an existing external compatible file")
        shutil.copyfile(runtime, out / "spine-runtime.js")
        assets = Path(__file__).resolve().parent.parent / "assets"
        for file in ("preview.html", "runtime-preview.js"):
            shutil.copyfile(assets / file, out / file)
        write(out / "preview-config.json", {"name": name})
        checked = subprocess.run(["node", str(Path(__file__).with_name("validate_runtime.cjs")), str(out / f"{name}.json"), "--runtime", str(runtime)], capture_output=True, text=True)
        if checked.returncode:
            raise ValueError("Real runtime validation failed: " + checked.stderr)
        manifest = read(out / "manifest.json")
        package_files.append("runtime-check.json")
    with zipfile.ZipFile(out / f"{name}-runtime.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for file in package_files:
            z.write(out / file, file)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    try:
        report = build(args.config, args.runtime, args.force)
        print(json.dumps({k: report[k] for k in ("name", "spineVersion", "atlas", "coverage")}, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"Build refused: {error}\n")
