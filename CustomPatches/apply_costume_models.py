"""Reapply audited rank 4/5 costume model fixes without touching other data."""
import csv
import re
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
PREFIX = "Data/Resource/Model/Item/"
ASSET = re.compile(r'(<asset\b[^>]*?\bname\s*=\s*")([^"]+)(")', re.I)
TOOL = re.compile(r'(<tool\b[^>]*?\bitemPreset\s*=\s*")([^"]+)(")')

def read(path):
    return path.read_bytes().decode("utf-8-sig")

def change(path, row):
    before = read(path)
    item_id = row["id"]
    old = PREFIX + row["old_model"]
    new = PREFIX + row["new_model"]
    expected = int(row["asset_count"])
    root = ET.fromstring(before)
    names = [a.get("name", "").lower() for a in root.iter("asset")]
    if len(names) != expected or any(n not in (old.lower(), new.lower()) for n in names):
        raise ValueError(f"Unexpected model/slot configuration: {path}; review upstream change")
    after = ASSET.sub(lambda m: m[1] + new + m[3] if m[2].lower() == old.lower() else m[0], before)
    previous = row["old_preset_id_if_redirected"]
    if previous:
        tools = root.findall(".//tool")
        if len(tools) != 1 or tools[0].get("itemPreset") not in (previous, item_id):
            raise ValueError(f"Unexpected preset pointer in {path}")
        if tools[0].get("itemPreset") == previous:
            after, count = TOOL.subn(lambda m: m[1] + item_id + m[3] if m[2] == previous else m[0], after)
            if count != 1:
                raise ValueError(f"Cannot safely redirect {path}")
            tools[0].set("itemPreset", item_id)
    for asset in root.iter("asset"):
        if asset.get("name", "").lower() == old.lower():
            asset.set("name", new)
    if ET.tostring(root) != ET.tostring(ET.fromstring(after)):
        raise ValueError(f"Unexpected non-model change: {path}")
    return before, after

def apply_all(check=False):
    with (ROOT / "CustomPatches" / "costume_model_overrides.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    staged = []
    # Validate all target ranks and skin flags; check-only never writes.
    for row in rows:
        i = row["id"]
        if not re.fullmatch(r"\d{8}", i) or row["xml_type"] not in ("item", "itempreset"):
            raise ValueError("Invalid patch target")
        item = ROOT / "Xml" / "item" / "1" / i[1:3] / (i + ".xml")
        properties = ET.fromstring(read(item)).findall(".//property")
        if len(properties) != 1 or properties[0].get("skin") != "1" or properties[0].get("rank") != row["rank"] or row["rank"] not in ("4", "5"):
            raise ValueError(f"Unexpected item classification: {item}")
        path = ROOT / "Xml" / row["xml_type"] / "1" / i[1:3] / (i + ".xml")
        before, after = change(path, row)
        if before != after:
            staged.append((path, after))
    if check and staged:
        raise ValueError(f"{len(staged)} costume XML overrides are not applied")
    for path, after in staged:
        raw = path.read_bytes()
        bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
        tmp = path.with_suffix(".xml.tmp")
        tmp.write_bytes(bom + after.encode("utf-8"))
        tmp.replace(path)
    print(f"Costume model overrides: {len(rows)} verified, {len(staged)} updated")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    apply_all(parser.parse_args().check)
