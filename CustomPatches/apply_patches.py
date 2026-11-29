"""Apply local hair overrides before XML packing."""
from copy import deepcopy
from apply_korean_strings import apply_all as apply_korean_strings
from apply_costume_models import apply_all as apply_costume_models
from pathlib import Path
import argparse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
PATCH = ROOT / "CustomPatches"

def read(path):
    return ET.parse(path, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))

def block(root, kind):
    if root.tag != "ms2":
        raise ValueError("Expected ms2 root")
    return one(root, "environment") if kind == "item" else root

def one(root, path):
    nodes = root.findall(path)
    if len(nodes) != 1:
        raise ValueError(f"Expected exactly one {path}, got {len(nodes)}")
    return nodes[0]

def signature(node):
    return (node.tag, sorted(node.attrib.items()), (node.text or "").strip(),
            tuple(signature(c) for c in node))

def replace_children(dst, src, tag):
    existing = dst.findall(tag)
    desired = src.findall(tag)
    if not desired:
        raise ValueError(f"Missing fixture {tag}")
    if [signature(x) for x in existing] == [signature(x) for x in desired]:
        return
    index = list(dst).index(existing[0]) if existing else len(dst)
    for n in existing:
        dst.remove(n)
    for offset, n in enumerate(desired):
        dst.insert(index + offset, deepcopy(n))

def apply(item_id, kind, check):
    fixture = PATCH / f"{item_id}.{kind}.xml"
    target = ROOT / "Xml" / kind / "1" / "02" / f"{item_id}.xml"
    source = read(fixture)
    src = block(source.getroot(), kind)
    if not target.exists():
        if check:
            raise ValueError(f"Missing {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(fixture.read_bytes())
        print(f"Restored missing {target.relative_to(ROOT)}")
        return
    tree = read(target)
    dst = block(tree.getroot(), kind)
    before = signature(tree.getroot())
    srcslot = one(src, "slots/slot[@name='HR']")
    dstslot = one(dst, "slots/slot[@name='HR']")
    main_model = srcslot.find("asset").get("name")
    if main_model.lower() not in [x.get("name", "").lower() for x in dstslot.findall("asset")]:
        raise ValueError(f"Unexpected base hair model in {target}; review ID collision")
    replace_children(dstslot, srcslot, "asset")
    replace_children(dstslot, srcslot, "scale")
    src_c = one(src, "customize")
    if dst.find("customize") is None:
        dst.append(deepcopy(src_c))
    dst_c = one(dst, "customize")
    one(dst_c, "HR").attrib.update(one(src_c, "HR").attrib)
    # Original 259 preset had no CP override; retain upstream CP transform.
    if not (item_id == "10200259" and kind == "itempreset"):
        one(dst_c, "CP/transform").attrib.update(one(src_c, "CP/transform").attrib)
    if signature(tree.getroot()) == before:
        print(f"OK {target.relative_to(ROOT)}")
        return
    if check:
        raise ValueError(f"Unapplied custom settings: {target}")
    ET.indent(tree, space="\t")
    tmp = target.with_suffix(".xml.tmp")
    tree.write(tmp, encoding="utf-8", xml_declaration=True)
    tmp.replace(target)
    print(f"Patched {target.relative_to(ROOT)}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for item_id in ("10200259", "10201160"):
        for kind in ("item", "itempreset"):
            apply(item_id, kind, args.check)
    apply_costume_models(args.check)
    apply_korean_strings(ROOT, args.check)

if __name__ == "__main__":
    main()
