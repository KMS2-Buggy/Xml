"""Find additional rank 4/5 skin fixes using actual client NIFs and Korean item names.
Discovery is explicitly invoked; releases only replay the frozen CSV overrides.
"""
import collections
import csv
import re
import unicodedata
from pathlib import Path
import xml.etree.ElementTree as ET
from apply_costume_models import apply_all

ROOT = Path(__file__).resolve().parent.parent
PATCH = ROOT / "CustomPatches"
XML = ROOT / "Xml"
PREFIX = "data/resource/model/item/"
MANIFEST = PATCH / "costume_model_overrides.csv"
REPORT = PATCH / "remaining_costume_review.csv"
FIELDS = ["id", "rank", "xml_type", "old_model", "new_model", "reason", "asset_count", "old_preset_id_if_redirected"]
# Names differ only in generic footwear terminology or lack a gender suffix.
# These specific pairs were cross-checked against the Korean catalogue and local NIF inventory.
MANUAL = {
    "11720077": "1/17/11710025_m_shmagicalschool.nif",
    "11720078": "1/17/11710026_f_shmagicalschool.nif",
    "11320303": "1/13/11300388_c_cphallohalloween_c.nif",
    "11320304": "1/13/11300388_c_cphallohalloween_c.nif",
}
def norm(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or "")).casefold()
def base_name(s):
    return re.sub(r"\((남|여)\)$", "", s)
def gender(s):
    return "m" if s.endswith("(남)") else "f" if s.endswith("(여)") else ""
def file_parts(path):
    return re.match(r"^(\d{8})_([mfc])_(.+)\.nif$", Path(path).name, re.I)
def family(path):
    m = file_parts(path)
    return m.group(3).lower() if m else Path(path).stem.lower()
def gender_ok(path, g, common_only=False):
    m = file_parts(path)
    if not m:
        return False
    return m.group(2) == "c" if common_only else (not g or m.group(2) in (g, "c"))
def primary(paths):
    return [p for p in paths if not re.search(r"_d\.nif$", p, re.I) or len(paths) == 1]

def refs(root):
    assets = list(root.iter("asset"))
    slots = [(s.get("name"), a) for s in root.findall(".//slots/slot") for a in s.findall("asset")]
    values = [(a.get("name") or "").lower().replace("\\", "/") for a in assets]
    if len(assets) != len(slots) or not values or any(not n.startswith(PREFIX) or not n.endswith(".nif") for n in values):
        return None
    return {"models": frozenset(n[len(PREFIX):] for n in values),
            "count": len(values), "slots": tuple(sorted(s for s, a in slots))}
def path_for(kind, i):
    return XML / kind / i[0] / i[1:3] / (i + ".xml")

def main():
    # Verify previous work first; never overwrite prior decisions.
    apply_all()
    with MANIFEST.open(encoding="utf-8-sig", newline="") as f:
        existing = list(csv.DictReader(f))
    already = {r["id"] for r in existing}
    available = set((PATCH / "client_item_nif_inventory.txt").read_text(encoding="utf-8").splitlines())
    local = collections.defaultdict(list)
    for p in sorted(available):
        m = file_parts(p)
        if m:
            local[m.group(1)].append(p)
    raw_names = collections.defaultdict(set)
    for node in ET.parse(XML / "string" / "kr" / "itemname.xml").getroot().iter("key"):
        i, n = node.get("id", ""), node.get("name", "")
        if re.fullmatch(r"\d{8}", i) and re.search(r"[가-힣]", n) and "ITEMNAME_" not in n:
            raw_names[i].add(norm(n))
    names = {i: next(iter(v)) for i,v in raw_names.items() if len(v) == 1}
    groups = collections.defaultdict(set)
    base_groups = collections.defaultdict(set)
    for i, n in names.items():
        groups[i[:3], n].add(i)
        base_groups[i[:3], base_name(n)].add(i)

    items = {}
    presets = {}
    owners = collections.defaultdict(set)
    model_titles = collections.defaultdict(set)
    parse_errors = []
    for kind, target in (("item", items), ("itempreset", presets)):
        for path in (XML / kind / "1").rglob("*.xml"):
            i = path.stem
            if not re.fullmatch(r"1\d{7}", i) or path != path_for(kind, i):
                continue
            try:
                root = ET.parse(path).getroot()
            except ET.ParseError:
                parse_errors.append(str(path.relative_to(ROOT)))
                continue
            data = refs(root)
            if kind == "itempreset":
                target[i] = data
                continue
            prop = root.findall(".//property")
            tools = root.findall(".//tool")
            if len(prop) != 1:
                continue
            ptr = tools[0].get("itemPreset", "") if len(tools) == 1 else ""
            if ptr:
                owners[ptr].add(i)
            rank = prop[0].get("rank", "")
            skin = prop[0].get("skin", "")
            icon = Path(prop[0].get("slotIcon", "").replace("\\", "/")).stem
            target[i] = (rank, skin, ptr, icon, data)
            if data and i in names:
                for p in data["models"]:
                    model_titles[p].add(base_name(names[i]))

    def effective(i):
        d = items.get(i)
        return presets.get(d[2]) if d else None
    def single(d):
        return next(iter(d["models"])) if d and len(d["models"]) == 1 else None
    def own_models(i, g, common_only=False):
        return [p for p in primary(local.get(i, [])) if gender_ok(p, g, common_only)]
    def safe_source(j, n, g):
        source = items.get(j)
        if not source or source[1] != "1" or j not in names:
            return None
        p = single(source[4])
        ep = single(effective(j))
        if not p or p != ep or p not in available or not gender_ok(p, g):
            return None
        m = file_parts(p)
        if not m:
            return None
        # A matching catalogue title, or a matching icon and exclusive title usage,
        # corroborates the identity. A broadly reused fallback is not evidence.
        owner_name = names.get(m.group(1))
        if owner_name and base_name(owner_name) == base_name(n):
            return p
        if source[3] == m.group(1) and model_titles[p] == {base_name(n)}:
            return p
        return None

    new_rows = []
    reports = []
    scanned = 0
    for i, (rank, skin, ptr, icon, data) in sorted(items.items()):
        if rank not in ("4", "5") or skin != "1" or i in already:
            continue
        scanned += 1
        n = names.get(i, "")
        g = gender(n)
        current = single(data)
        own = presets.get(i)
        current_preset = single(own)
        effective_model = single(effective(i))
        group = groups.get((i[:3], n), set()) if n else set()
        common_group = base_groups.get((i[:3], base_name(n)), set()) if n else set()
        candidates = set()
        sources = set()
        for j in group:
            direct = own_models(j, g)
            candidates.update(direct)
            if direct:
                sources.add(j)
            p = safe_source(j, n, g)
            if p:
                candidates.add(p)
                sources.add(j)
        for j in common_group - group:
            if gender(names[j]) and gender(names[j]) != g:
                # Opposite-sex ID is only eligible for genuinely common NIFs.
                direct = own_models(j, g, True)
            else:
                direct = own_models(j, g, True)
            candidates.update(direct)
            if direct:
                sources.add(j)
            p = safe_source(j, n, g)
            if p and gender_ok(p, g, True):
                candidates.add(p)
                sources.add(j)
        direct_self = own_models(i, g)
        candidates.update(direct_self)
        if direct_self:
            sources.add(i)
        if i in MANUAL:
            p = MANUAL[i]
            if p not in available or not gender_ok(p, g):
                raise ValueError(f"Curated model not in inventory: {i} {p}")
            candidates = {p}
            sources = {file_parts(p).group(1)}

        # Do not mistake unused placeholder presets for a broken effective model.
        mismatch = bool(current and ((effective_model and effective_model != current) or (current_preset and current_preset != current)))
        unresolved = mismatch or bool(current and len(model_titles[current]) > 2 and n)
        # No evidence for a different model: preserve existing data.
        if not candidates:
            if unresolved:
                reports.append([i, rank, n, "REVIEW_NO_VERIFIED_MODEL", current or "", current_preset or "", effective_model or "", "", "No unambiguous catalogue/resource evidence"])
            continue
        by_family = collections.defaultdict(set)
        for p in candidates:
            by_family[family(p)].add(p)
        if current in candidates:
            desired = current
        elif len(by_family) == 1:
            desired = sorted(candidates, key=lambda p: (p not in direct_self, p != effective_model, p != current_preset, p))[0]
        elif len(direct_self) == 1 and (not current or current not in candidates):
            desired = direct_self[0]
        else:
            if unresolved or (current and current not in candidates):
                reports.append([i, rank, n, "REVIEW_MULTIPLE_MODELS", current or "", current_preset or "", effective_model or "", " | ".join(sorted(candidates)), "Multiple distinct model families"])
            continue

        # A normal reuse of a canonical model family is not an error.
        if current and family(current) == family(desired) and current in available and gender_ok(current,g):
            desired = current
        # All repairs need an existing single-model item and compatible own preset;
        # never synthesize missing slot metadata or overwrite another costume's shared preset.
        if current == desired and effective_model == desired and (not own or current_preset == desired):
            continue
        if not current or not own or not current_preset or not data or data["slots"] != own["slots"] or not ptr:
            reports.append([i, rank, n, "REVIEW_SLOT_OR_PRESET", current or "", current_preset or "", effective_model or "", desired, "Missing/complex item or preset; no automatic rewrite"])
            continue
        if any(j != i and (not names.get(j) or base_name(names[j]) != base_name(n)) for j in owners.get(i, set())):
            reports.append([i, rank, n, "REVIEW_SHARED_PRESET", current, current_preset, effective_model or "", desired, "Preset used by another differently named item"])
            continue
        # Where donor XML is present, compare slot layouts, not just the filename.
        donor_id = file_parts(desired).group(1) if file_parts(desired) else ""
        donor = items.get(donor_id)
        if donor and donor[4] and desired in donor[4]["models"] and donor[4]["slots"] != data["slots"]:
            reports.append([i, rank, n, "REVIEW_DONOR_SLOTS", current, current_preset, effective_model or "", desired, "Donor slot layout differs"])
            continue
        reason = "verified same-name or same-ID local NIF; preserve item metadata"
        redirect = ptr if ptr != i and effective_model != desired else ""
        # Preserve a correct shared preset pointer; repair only the bad own preset if present.
        if current != desired or redirect:
            new_rows.append(dict(zip(FIELDS, [i, rank, "item", current, desired, reason, str(data["count"]), redirect])))
        if current_preset != desired:
            new_rows.append(dict(zip(FIELDS, [i, rank, "itempreset", current_preset, desired, reason, str(own["count"]), ""])))
        if current != desired or redirect or current_preset != desired:
            reports.append([i,rank,n,"PATCH",current,current_preset,effective_model or "",desired,"catalogue IDs: "+" ".join(sorted(sources))])

    if new_rows:
        with MANIFEST.open("a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
            writer.writerows(new_rows)
    with REPORT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["id","rank","name_normalized","status","item_model","own_preset_model","effective_preset_model","candidate","reason"])
        writer.writerows(reports)
    apply_all()
    apply_all(check=True)
    counts = collections.Counter(r[3] for r in reports)
    print("Scanned remaining rank 4/5 skins:", scanned)
    print("Newly patched IDs:", len({r["id"] for r in new_rows}), "XML files:", len(new_rows))
    print("Review status:", dict(counts), "Unrelated XML parse errors:", len(parse_errors))
    with (PATCH / "remaining_costume_summary.txt").open("w", encoding="utf-8") as f:
        f.write(f"Scanned: {scanned}\nNew IDs: {len({r['id'] for r in new_rows})}\nNew XML files: {len(new_rows)}\n")
        for k,v in sorted(counts.items()):
            f.write(f"{k}: {v}\n")
        f.write(f"Unrelated XML parse errors: {len(parse_errors)}\n")

if __name__ == "__main__":
    main()
