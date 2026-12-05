"""Generate a premium skin catalogue and its tabs from the checked-out XML."""
import argparse
import collections
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET


def tab_for(slots):
    if slots == {"CL", "PA"}:
        return 48104
    if slots and slots <= {"LH", "RH", "OH"}:
        return 48101
    if slots and slots <= {"FD", "FH", "EY", "EA", "PD", "RI", "BE", "ER"}:
        return 48102
    return {frozenset([slot]): tab for slot, tab in (
        ("CP", 48103), ("CL", 48105), ("PA", 48106), ("MT", 48107),
        ("GL", 48108), ("SH", 48109),
    )}.get(frozenset(slots))


def price(tab, grade):
    base = 500 if tab == 48104 else 300 if tab in (48105, 48106) else 200
    return base * 2 if grade >= 5 else base + {3: 100, 4: 200}.get(grade, 0)


TAB_NAMES = (40101, 2007, 2003, 2000, 2001, 2002, 2004, 2006, 2005)
CATEGORY = Path("Xml/table/na/meratmarketcategory.xml")
SHOP = Path("Server/table/Server/shop_merat_custom.xml")
ID_OFFSET = 1_000_000_000


def collect(root):
    names = collections.defaultdict(set)
    for entry in ET.parse(root / "Xml/string/kr/itemname.xml").getroot():
        name = (entry.get("name") or "").strip()
        if name and entry.get("id", "").isdigit():
            names[int(entry.attrib["id"])].add(unicodedata.normalize("NFC", name))

    selected = {}
    eligible_ids = set()
    skipped = collections.Counter()
    for path in (root / "Xml/item").rglob("*.xml"):
        if not path.stem.isascii() or not path.stem.isdecimal():
            continue
        item_id = int(path.stem)
        entries = ET.parse(path).findall("environment")
        variants = [entry for entry in entries if not entry.get("feature") and entry.get("locale", "").upper() in ("", "NA")]
        if not variants:
            continue
        entry = max(variants, key=lambda variant: bool(variant.get("locale")))
        data = entry.find("property")
        if data is None or data.get("skin") not in ("1", "true") or data.get("skinType") == "99":
            continue
        tab = tab_for({slot.get("name", "").upper() for slot in entry.findall("slots/slot")})
        if tab is None:
            skipped["unsupported_slot"] += 1
            continue
        grade = int(data.get("rank") or "0")
        limit = entry.find("limit")
        gender = limit.get("genderLimit", "0") if limit is not None else None
        if not 1 <= grade <= 6 or gender not in ("0", "1", "2"):
            skipped["unknown_grade_or_gender"] += 1
            continue
        if len(names[item_id]) != 1:
            skipped["missing_or_ambiguous_name"] += 1
            continue
        eligible_ids.add(item_id)
        key = (next(iter(names[item_id])), grade, gender)
        if key not in selected or item_id < selected[key][0]:
            selected[key] = (item_id, tab, grade)

    return selected, eligible_ids, skipped


def generate(root, output):
    selected, eligible_ids, skipped = collect(root)
    if not selected:
        raise ValueError("No eligible skins in the input XML")

    category = ET.parse(root / CATEGORY)
    premium_sections = category.findall("./category[@id='100000']") + category.findall("./environment/category[@id='100000']")
    if not premium_sections:
        raise ValueError("Premium market category not found")
    for section in premium_sections:
        if any(48101 <= int(tab.get("id", "0")) <= 48109 for tab in section.iter("tab")):
            raise ValueError("Skin tab ID already occupied; supply the original category XML")
        group = section.find("tab[@id='40100']")
        if group is None:
            group = ET.SubElement(section, "tab", name="40100", id="40100", symbol="UIMeratMarketDialog_symbol_clothes", static="1")
        group.set("priority", "4")
        group.set("alwaysOpen", "true")
        group.set("sortGender", "true")
        for priority, label in enumerate(TAB_NAMES, 1):
            ET.SubElement(group, "tab", name=str(label), id=str(48100 + priority),
                          priority=str(priority + 10), static="1", sortGender="true")

    shop = ET.parse(root / SHOP)
    shop_root = shop.getroot()
    for entry in list(shop_root.findall("item")):
        if int(entry.get("itemID", "0")) in eligible_ids:
            shop_root.remove(entry)
    used_ids = {int(entry.attrib["id"]) for entry in shop_root.iter() if "id" in entry.attrib}
    counts = collections.Counter()
    for item_id, tab, grade in sorted(selected.values()):
        listing_id = ID_OFFSET + item_id
        if listing_id in used_ids or not 0 < listing_id <= 2**31 - 1:
            raise ValueError(f"Market listing ID unavailable: {listing_id}")
        used_ids.add(listing_id)
        ET.SubElement(shop_root, "item", id=str(listing_id), tabID=str(tab), itemID=str(item_id),
                      grade=str(grade), quantity="1", bonusQuantity="0", durationDay="0",
                      paymentType="1", price=str(price(tab, grade)), salePrice="0", banner="",
                      bannerTag="0", saleTag="0", saleStartTime="", saleEndTime="",
                      jobRequire="1,10,20,30,40,50,60,70,80,90,100,110",
                      noRestock="0", minLevel="0", maxLevel="0", achieveID="0", achieveGrade="0",
                      pcCafe="0", giftable="0", showSaleTime="0", promoName="",
                      promoSaleStartTime="", promoSaleEndTime="")
        counts[tab] += 1

    for path, tree in ((CATEGORY, category), (SHOP, shop)):
        target = output / path
        target.parent.mkdir(parents=True, exist_ok=True)
        ET.indent(tree, space="\t")
        tree.write(target, encoding="utf-8", xml_declaration=True)
    print(f"Listings: {sum(counts.values())}; duplicates omitted: {len(eligible_ids) - len(selected)}")
    print(dict(sorted(counts.items())))
    print(dict(skipped))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Root of the Xml repository")
    parser.add_argument("output", type=Path, help="Separate directory for the generated XML")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Output must differ from source")
    generate(args.source, args.output)
