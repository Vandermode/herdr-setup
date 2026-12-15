"""Insert Reader's workspace controls without replacing custom layout changes."""
from copy import deepcopy


def nodes(item):
    yield item
    for child in item.get("children", []):
        yield from nodes(child)


def add_workspace_tools(custom, template):
    ids = {item.get("id"): item for item in nodes(custom)}
    lists = ids.get("sidebar-lists")
    if not lists or lists.get("type") != "column":
        return False
    changed = False
    if "workspace-tools" not in ids:
        block = next(item for item in nodes(template) if item.get("id") == "workspace-tools")
        lists["children"].append(deepcopy(block))
        changed = True
    links = custom.get("link_handlers", [])
    if "file-preview" in links and "workspace-tools" not in links:
        links.append("workspace-tools")
        changed = True
    return changed


def bind_dictate(keys, combo):
    if not any(combo in group for group in keys.values() if isinstance(group, dict)):
        keys.setdefault("layout:main-powr", {})[combo] = "workspace-tools.dictate"
        return True
    return False
