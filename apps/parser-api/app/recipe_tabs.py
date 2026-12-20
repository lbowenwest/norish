"""Read instructions from recipe panels that are already in the page HTML."""

from __future__ import annotations

import re
from copy import copy

from bs4 import BeautifulSoup, NavigableString, Tag


METHOD_LABELS = {"directions", "instructions", "method", "preparation"}
STEP_LABEL = re.compile(r"step\s+([1-9][0-9]{0,2})", re.IGNORECASE)
DISPLAY = re.compile(r"(?:^|;)\s*display\s*:\s*([a-z-]+)\s*(?:!important\s*)?(?:;|$)", re.I)


def _label(tag: Tag) -> str:
    return tag.get_text(" ", strip=True).casefold()


def _step_text(tag: Tag, marker: str | None = None) -> str:
    # Preserve punctuation next to inline markup and separate blocks within one step.
    content = copy(tag)
    if marker is not None:
        leading = next((text for text in content.strings if text.strip()), None)
        if leading is None or " ".join(leading.split()) != marker:
            return ""
        leading.extract()

    for block in content.find_all(["br", "div", "li", "p", "h1", "h2", "h3", "h4", "h5", "h6"]):
        block.insert_before(" ")
        block.insert_after(" ")
    return " ".join(content.get_text().split())


def _is_method_note(text: NavigableString, panel: Tag) -> bool:
    paragraph = text.find_parent("p")
    return bool(
        paragraph is not None
        and any(parent is panel for parent in paragraph.parents)
        and paragraph.get_text().strip().casefold().startswith(("tip:", "note:"))
    )


def _linked_steps(panels: dict[str, Tag | None], tab: Tag) -> list[str]:
    group = tab.find_parent(attrs={"role": "tablist"})
    if group is None:
        return []

    ingredients_tabs = [
        peer
        for peer in group.find_all(attrs={"role": "tab"})
        if _label(peer) == "ingredients" and peer.find_parent(attrs={"role": "tablist"}) is group
    ]
    if len(ingredients_tabs) != 1:
        return []

    panel = panels.get(str(tab.get("aria-controls", "")))
    ingredients = panels.get(str(ingredients_tabs[0].get("aria-controls", "")))
    if panel is None or ingredients is None or ingredients is panel:
        return []

    ordered_list = panel.find("ol")
    if ordered_list is not None and not any(
        text.strip() and text.strip().casefold() not in METHOD_LABELS
        for text in panel.strings
        if not any(parent is ordered_list for parent in text.parents)
        if not _is_method_note(text, panel)
    ):
        steps = []
        for number, item in enumerate(ordered_list.find_all("li", recursive=False), start=1):
            leading = next((text for text in item.strings if text.strip()), "")
            marker = " ".join(leading.split())
            match = STEP_LABEL.fullmatch(marker)
            steps.append(_step_text(item, marker if match and int(match[1]) == number else None))
        if steps and all(steps):
            return steps

    return [step for _, step in _numbered_steps(panel)]


def _numbered_steps(panel: Tag) -> list[tuple[Tag, str]]:
    labels = panel.find_all(
        string=lambda text: type(text) is NavigableString and STEP_LABEL.fullmatch(text.strip())
    )
    steps: list[tuple[Tag, str]] = []
    previous_row = None
    for number, label in enumerate(labels, start=1):
        marker = " ".join(label.split())
        if int(marker.split()[-1]) != number:
            return []

        # The nearest ancestor with more text holds this label and its step body.
        for row in label.parents:
            if row is panel or row is previous_row:
                return []
            if " ".join(row.get_text(" ", strip=True).split()) == marker:
                if row.name == "li":
                    return []
                continue
            if previous_row is not None and any(parent is previous_row for parent in row.parents):
                return []
            text = _step_text(row, marker)
            if not text:
                return []
            steps.append((row, text))
            previous_row = row
            break

    return steps


def _visibility(panel: Tag) -> bool | None:
    if panel.has_attr("hidden") or panel.get("aria-hidden") == "true":
        return False

    style = DISPLAY.search(str(panel.get("style", "")))
    display = style[1] if style else panel.get("display")
    if isinstance(display, str) and display:
        return display.casefold() != "none"
    return True if panel.get("aria-hidden") == "false" else None


def _matches_ingredients(
    panel: Tag, ingredients: set[str], steps: list[tuple[Tag, str]]
) -> bool:
    # A direction can quote the ingredients it uses. Match ingredient text outside step rows.
    rows = {id(row) for row, _ in steps}
    strings = (
        text for text in panel.strings if not any(id(parent) in rows for parent in text.parents)
    )
    normalized = " " + " ".join(" ".join(strings).casefold().split()) + " "
    return sum(f" {line} " in normalized for line in ingredients) >= min(2, len(ingredients))


def _adjacent_steps(controls: Tag, ingredients: set[str]) -> list[str]:
    tabs = controls.find_all(recursive=False)
    if not ingredients or len(tabs) != 2 or "ingredients" not in {_label(tab) for tab in tabs}:
        return []

    # Without a tab-to-panel link, recognize the initial Ingredients view with
    # two populated sibling panels and a numbered Method in the collapsed panel.
    panels = []
    leading_empty = False
    for panel in controls.find_next_siblings():
        if panel.get_text(strip=True):
            panels.append(panel)
        elif len(panels) < 2:
            if panels or panel.get("role") == "tabpanel" or _visibility(panel) is not None:
                return []
            leading_empty = True

    if len(panels) != 2:
        return []

    first, second = (_visibility(panel) for panel in panels)
    if (first is False) == (second is False):
        return []
    # If an empty element precedes the panels, both need visibility markers to identify that pair.
    if leading_empty and (first is None or second is None):
        return []

    method, ingredient_panel = panels if first is False else panels[::-1]
    steps = _numbered_steps(method)
    if len(steps) < 2 or _matches_ingredients(method, ingredients, steps):
        return []
    if not _matches_ingredients(ingredient_panel, ingredients, _numbered_steps(ingredient_panel)):
        return []

    return [step for _, step in steps]


def extract_tab_steps(soup: BeautifulSoup, ingredient_lines: list[str]) -> list[str]:
    """Return ordered steps when a recipe's Ingredients and Method controls identify them."""
    ingredients = {
        " ".join(line.casefold().split())
        for line in ingredient_lines
        if isinstance(line, str) and line.strip()
    }
    panels: dict[str, Tag | None] = {}
    for tag in soup.find_all(id=True):
        panel_id = str(tag["id"])
        if panel_id:
            panels[panel_id] = (
                tag if panel_id not in panels and tag.get("role") == "tabpanel" else None
            )

    candidates: set[tuple[str, ...]] = set()
    for label in soup.find_all(string=lambda text: text.strip().casefold() in METHOD_LABELS):
        node = label.parent
        tab = node if node.get("role") == "tab" else node.find_parent(attrs={"role": "tab"})
        if tab is not None and _label(tab) in METHOD_LABELS:
            steps = _linked_steps(panels, tab)
        elif _label(node) in METHOD_LABELS and node.parent is not None:
            steps = _adjacent_steps(node.parent, ingredients)
        else:
            continue

        if steps:
            candidates.add(tuple(steps))
        if len(candidates) > 1:
            return []

    return list(candidates.pop()) if candidates else []
