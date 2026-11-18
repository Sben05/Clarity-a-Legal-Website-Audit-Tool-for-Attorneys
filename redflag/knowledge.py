"""Editable agent knowledge and checklist items.

Defaults live in agents.py and checklist.py. Edits made in the app are saved to data/knowledge.json and
applied in place, so every module sees the current version. Each issue in a review keeps a copy of its
checklist item, so later edits never change or break past reviews.
"""
import copy
import json
import os
import re
import threading

from . import agents, checklist

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(os.environ.get('CLARITY_DATA_DIR', os.path.join(ROOT, 'data')), 'knowledge.json')
DEFAULT_AGENTS = copy.deepcopy(agents.AGENTS)
DEFAULT_ITEMS = copy.deepcopy(checklist.ITEMS)
FIELDS = ["title", "severity", "parts", "jurisdiction", "look_for", "authority", "why", "fix"]
REF_LIMIT = 40000  # characters of reference material per agent sent to Gemini
_lock = threading.Lock()
DELETED = []  # ids of original agents the firm deleted, so they are not added back


def _apply(agent_list, item_list):
    for a in agent_list:
        a.setdefault("references", [])
    agents.AGENTS[:] = agent_list
    agents.BY_ID.clear()
    agents.BY_ID.update({a["id"]: a for a in agent_list})
    agents.BY_AREA.clear()
    agents.BY_AREA.update({a["area"]: a for a in agent_list})
    areas = [a["area"] for a in agent_list]
    checklist.ITEMS[:] = [i for i in item_list if i["area"] in areas]
    checklist.BY_ID.clear()
    checklist.BY_ID.update({i["id"]: i for i in checklist.ITEMS})
    checklist.AREAS[:] = areas


def load():
    try:
        with open(FILE) as f:
            data = json.load(f)
        DELETED[:] = data.get("deleted", [])
        saved = data["agents"]
        have = {a["id"] for a in saved}
        # Original agents added after the edits were saved (for example the generalist) are added in.
        for n, d in enumerate(DEFAULT_AGENTS):
            if d["id"] not in have and d["id"] not in DELETED:
                saved.insert(min(n, len(saved)), copy.deepcopy(d))
        items = data['items']
        from . import inventory
        if data.get('inventory_version') != inventory.VERSION:
            have_items = {i['id'] for i in items}
            items += [copy.deepcopy(i) for i in DEFAULT_ITEMS if i.get('inventory_version') and i['id'] not in have_items]
        _apply(saved, items)
    except (OSError, ValueError, KeyError):
        _apply(copy.deepcopy(DEFAULT_AGENTS), copy.deepcopy(DEFAULT_ITEMS))


def _save():
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w") as f:
        from . import inventory
        json.dump({"agents": agents.AGENTS, "items": checklist.ITEMS, "deleted": DELETED,
                   "inventory_version": inventory.VERSION}, f, indent=1)
    os.replace(tmp, FILE)


def is_edited(agent_id):
    d = next((a for a in DEFAULT_AGENTS if a["id"] == agent_id), None)
    a = agents.BY_ID.get(agent_id)
    if not d or not a:
        return True
    same = all(a.get(k) == d.get(k) for k in ("name", "focus", "knowledge")) and not a.get("references")
    if a.get("all_items"):
        return not same
    mine = [i for i in checklist.ITEMS if i["area"] == a["area"]]
    theirs = [i for i in DEFAULT_ITEMS if i["area"] == d["area"]]
    return not (same and mine == theirs)


def update_agent(agent_id, name, focus, knowledge):
    with _lock:
        a = agents.BY_ID[agent_id]
        old_area = a["area"]
        name = name.strip() or a["name"]
        a.update(name=name, focus=focus.strip(), knowledge=knowledge.strip())
        if name != old_area and name not in agents.BY_AREA:
            a["area"] = name
            for i in checklist.ITEMS:
                if i["area"] == old_area:
                    i["area"] = name
        _apply(agents.AGENTS, checklist.ITEMS)
        _save()


def add_agent(name, focus, knowledge):
    with _lock:
        name = name.strip()
        if not name or name in agents.BY_AREA:
            raise ValueError("Give the agent a name that is not already used.")
        base = re.sub(r"[^A-Z]", "", name.upper())[:5] or "AG"
        aid, n = base, 2
        while aid in agents.BY_ID:
            aid = "%s%d" % (base, n)
            n += 1
        agents.AGENTS.append(dict(id=aid, name=name, area=name, focus=focus.strip(), knowledge=knowledge.strip(),
                                  references=[]))
        _apply(agents.AGENTS, checklist.ITEMS)
        _save()
        return aid


def delete_agent(agent_id):
    with _lock:
        a = agents.BY_ID.pop(agent_id)
        if any(d["id"] == agent_id for d in DEFAULT_AGENTS) and agent_id not in DELETED:
            DELETED.append(agent_id)
        _apply([x for x in agents.AGENTS if x["id"] != agent_id], [i for i in checklist.ITEMS if i["area"] != a["area"]])
        _save()


def add_reference(agent_id, name, text):
    with _lock:
        agents.BY_ID[agent_id]["references"].append({"name": name, "text": text})
        _save()


def delete_reference(agent_id, index):
    with _lock:
        refs = agents.BY_ID[agent_id]["references"]
        if 0 <= index < len(refs):
            refs.pop(index)
        _save()


def save_item(agent_id, item_id, values):
    """Create (item_id empty) or update a checklist item. Returns its id."""
    with _lock:
        a = agents.BY_ID[agent_id]
        if item_id and item_id in checklist.BY_ID:
            it = checklist.BY_ID[item_id]
        else:
            prefix = a["id"]
            nums = [int(m.group(1)) for i in checklist.ITEMS for m in [re.match(r"^%s-(\d+)$" % re.escape(prefix), i["id"])] if m]
            it = {"id": "%s-%d" % (prefix, max(nums + [0]) + 1), "area": a["area"]}
            checklist.ITEMS.append(it)
        for k in FIELDS:
            if k in values:
                it[k] = values[k]
        if not it.get("parts"):
            it["parts"] = ["web", "docs"]
        if it.get("severity") not in checklist.SEVERITIES:
            it["severity"] = "Major"
        _apply(agents.AGENTS, checklist.ITEMS)
        _save()
        return it["id"]


def delete_item(item_id):
    with _lock:
        _apply(agents.AGENTS, [i for i in checklist.ITEMS if i["id"] != item_id])
        _save()


def reset(agent_id=None):
    with _lock:
        if agent_id is None:
            DELETED[:] = []
            _apply(copy.deepcopy(DEFAULT_AGENTS), copy.deepcopy(DEFAULT_ITEMS))
        else:
            d = next(a for a in DEFAULT_AGENTS if a["id"] == agent_id)
            cur = agents.BY_ID[agent_id]
            new_agents = [copy.deepcopy(d) if a["id"] == agent_id else a for a in agents.AGENTS]
            items = [i for i in checklist.ITEMS if i["area"] != cur["area"]] + \
                copy.deepcopy([i for i in DEFAULT_ITEMS if i["area"] == d["area"]])
            _apply(new_agents, items)
        _save()


def references_text(agent):
    out, used = [], 0
    for ref in agent.get("references", []):
        t = ref["text"][:max(0, REF_LIMIT - used)]
        if not t:
            break
        out.append("Reference: %s\n%s" % (ref["name"], t))
        used += len(t)
    return "\n\n".join(out)


load()
