"""Rebuild the public-institution scope panel from final published evidence."""
from core.public_institution_scope import build_scope, number


def refresh_public_scope(catalog, storage, load_details, checked_date):
    """Keep original citation IDs and reconstruct the scope panel from final rows.

    The editor catalogue rebuild parses changed sources while keeping vetted
    evidence for unchanged ones. Reusing final keyed forward rows preserves
    that distinction and keeps scope filtering aligned with the ordinary map.
    """
    workbench = catalog["workbench"]
    previous = workbench["public_scope"]
    docs, evidence, external = [], {}, {}

    for entry in catalog["laws"]:
        document = storage.read(entry["file"])
        doc = {
            "name": entry["name"],
            "source_url": entry["url"],
            "effective": entry["effective"],
            "articles": document["articles"],
        }
        docs.append(doc)
        bodies = {a["jo"]: a["text"] for a in document["articles"]}
        by_jo = load_details(storage, entry, document)
        collected = [r for detail in by_jo.values() for r in detail.get("rows", ())]
        outside = [r for detail in by_jo.values() for r in detail.get("external", ())]
        for rows, table in (
            (collected + document.get("broad", []), evidence),
            (outside, external),
        ):
            for row in rows:
                if row["source_law"] != entry["name"] or row.get("direction") == "reverse":
                    continue
                raw = row.get("cite_raw") or row.get("raw")
                start, end = row.get("source_start"), row.get("source_end")
                jo = str(row["source_jo"])
                eid = row.get("evidence_id")
                if (jo not in bodies or not eid or not raw or type(start) is not int
                        or type(end) is not int or bodies[jo][start:end] != raw):
                    continue
                item = {
                    **row,
                    "source_jo": jo,
                    "target_ref": row.get("target_ref_recorded") or row.get("target_ref", ""),
                    "target_kind": row.get("target_kind", row.get("kind", "article")),
                    "cite_raw": raw,
                }
                # External PDF/annex locators cannot be reinterpreted as numbered provisions.
                if item["target_law"] and item.get("source_url") == entry["url"]:
                    table.setdefault(eid, item)

    available = {d["name"]: {a["jo"] for a in d["articles"]} for d in docs}
    checked_edges = []
    for edge in evidence.values():
        # The scope engine requires all named endpoints in the same collection.
        if edge["target_law"] not in available:
            continue
        if edge["target_kind"] == "article" and number(edge) not in available[edge["target_law"]]:
            continue
        checked_edges.append(edge)

    graph = {"edges": checked_edges, "external_references": list(external.values())}
    panel = build_scope({"laws": docs, "built_at": checked_date}, graph)
    if "designations" in previous:
        panel["designations"] = previous["designations"]
    return {**catalog, "workbench": {**workbench, "public_scope": panel}}
