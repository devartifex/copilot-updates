"""Source inventory and editorial plan validation for briefing mode."""

import json
import re
from datetime import date
from pathlib import Path
from unicodedata import east_asian_width


UI_KEYS = {
    "agenda", "appendix", "previous", "next", "published", "effective", "reference",
    "primary", "supplemental", "curated", "takeaway", "decisions",
}
STATUSES = {"preview", "ga", "scheduled_retirement", "confirmed_retirement"}
SLUG = re.compile(r"\d{4}-\d{2}-\d{2}-[a-zA-Z0-9_%.-]+")


def _object(value, context):
    if not isinstance(value, dict):
        raise ValueError(f"{context}: expected an object")
    return value


def _list(value, context, *, minimum=0, maximum=None):
    if not isinstance(value, list) or len(value) < minimum or (
        maximum is not None and len(value) > maximum
    ):
        raise ValueError(f"{context}: invalid list or list length")
    return value


def _text(value, context, limit):
    if (not isinstance(value, str) or not value.strip() or
        any(ord(char) < 32 for char in value) or
        sum(2 if east_asian_width(char) in "WF" else 1 for char in value) > limit):
        raise ValueError(f"{context}: expected one line of text, up to {limit} display characters")
    return value


def _date(value, context):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"{context}: expected YYYY-MM-DD")
    date.fromisoformat(value)
    return value


def _read_object(path):
    return _object(json.loads(path.read_text(encoding="utf-8-sig")), path.name)


def load_sources(output_dir: Path) -> dict:
    data = _read_object(output_dir / "briefing-sources.json")
    start = _date(data.get("from_date"), "from_date")
    end = _date(data.get("to_date"), "to_date")
    if start > end:
        raise ValueError("briefing source date range is reversed")
    for key in ("primary_labels", "supplemental_labels"):
        for label in _list(data.get(key), key, minimum=int(key == "primary_labels")):
            _text(label, key, 80)
    for slug, source in _object(data.get("articles"), "briefing sources").items():
        if not SLUG.fullmatch(slug) or not start <= _date(slug[:10], slug) <= end:
            raise ValueError(f"Invalid or out-of-range briefing source: {slug}")
        source = _object(source, slug)
        labels = _list(source.get("labels"), f"{slug} labels")
        for label in labels:
            _text(label, f"{slug} label", 80)
        if data["primary_labels"] == ["all"] or set(labels).intersection(data["primary_labels"]):
            scope = "primary"
        elif set(labels).intersection(data["supplemental_labels"]):
            scope = "supplemental"
        else:
            raise ValueError(f"{slug}: source does not match the requested labels")
        if source.get("scope") != scope:
            raise ValueError(f"{slug}: source scope does not match its labels")
    return data


def load_plan(path: Path, inventory: dict) -> dict:
    """Validate editorial assignments against the independent source inventory."""
    plan = _read_object(path)
    if plan.get("locale") != inventory["locale"]:
        raise ValueError("Plan locale does not match the inventory")
    for key in ("from_date", "to_date"):
        if plan.get(key) != inventory[key]:
            raise ValueError(f"Plan {key} does not match the inventory")
    _text(plan.get("title"), "briefing title", 95)
    ui = _object(plan.get("ui"), "ui")
    for key in sorted(UI_KEYS):
        _text(ui.get(key), f"ui.{key}", 28)
    statuses = _object(plan.get("statuses", {}), "statuses")
    articles = inventory["articles"]
    assigned = set()
    referenced = set()

    def claim(slug):
        if slug in assigned:
            raise ValueError(f"Duplicate primary assignment: {slug}")
        assigned.add(slug)

    def source_ids(values, context, minimum=0):
        ids = _list(values, context, minimum=minimum, maximum=4)
        for slug in ids:
            if not isinstance(slug, str) or slug not in articles:
                raise ValueError(f"{context}: unknown source {slug!r}")
        if len(set(ids)) != len(ids):
            raise ValueError(f"{context}: duplicate source")
        dates = [articles[slug]["date"] for slug in ids]
        if dates != sorted(dates):
            raise ValueError(f"{context}: sources must be in publication date order")
        return ids

    def entries(values, context, *, assignments):
        last_date = ""
        for entry in _list(values, context, minimum=int(assignments)):
            entry = _object(entry, context)
            _text(entry.get("text"), f"{context} entry", 210)
            ids = source_ids(entry.get("sources"), context, 1)
            refs = source_ids(entry.get("references", []), context)
            if len(ids) + len(refs) > 4 or set(ids).intersection(refs):
                raise ValueError(f"{context}: each entry needs 1–4 distinct sources/references")
            published = articles[ids[0]]["date"]
            if assignments and published < last_date:
                raise ValueError(f"{context}: entries must be in earliest publication date order")
            last_date = published
            if assignments:
                for slug in ids:
                    claim(slug)
            else:
                referenced.update(ids)
            referenced.update(refs)
            last_effective = ""
            for milestone in _list(entry.get("milestones", []), context, maximum=2):
                milestone = _object(milestone, context)
                status = milestone.get("status")
                if not isinstance(status, str) or status not in STATUSES:
                    raise ValueError(f"{context}: unknown milestone status {status!r}")
                _text(statuses.get(status), f"statuses.{status}", 24)
                effective = _date(milestone.get("date"), context)
                if effective < last_effective:
                    raise ValueError(f"{context}: milestones must be in effective date order")
                last_effective = effective

    for chapter in _list(plan.get("chapters"), "chapters", minimum=1):
        chapter = _object(chapter, "chapter")
        heading = _text(chapter.get("title"), "chapter title", 72)
        for topic in _list(chapter.get("topics"), heading, minimum=1):
            topic = _object(topic, heading)
            title = _text(topic.get("title"), "topic title", 72)
            if "takeaway" in topic:
                _text(topic["takeaway"], f"{title} takeaway", 150)
            entries(topic.get("entries"), title, assignments=True)

    for slug, reason in _object(plan.get("appendix_only", {}), "appendix_only").items():
        if slug not in articles:
            raise ValueError(f"Unknown appendix-only source: {slug}")
        _text(reason, f"{slug} appendix-only reason", 180)
        claim(slug)

    missing = {slug for slug, art in articles.items() if art["scope"] == "primary"} - assigned
    if missing:
        raise ValueError(f"Unaccounted primary sources ({len(missing)}): {', '.join(sorted(missing))}")
    entries(plan.get("decisions", []), ui["decisions"], assignments=False)
    if unselected := referenced - assigned:
        raise ValueError(f"Reference to unselected supplemental source: {', '.join(sorted(unselected))}")
    return plan
