"""Sidebar menu helpers for WebAurion (label-based, no hardcoded campus map)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from bs4 import BeautifulSoup, Tag


@dataclass
class MenuNode:
    name: str
    path: List[str]
    submenu_id: Optional[str] = None
    item_id: Optional[str] = None
    menuid: Optional[str] = None
    submit_params: Dict[str, str] = field(default_factory=dict)
    children: List["MenuNode"] = field(default_factory=list)

    @property
    def is_leaf(self) -> bool:
        return bool(self.submit_params) and not self.submenu_id

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "path": self.path,
            "submenu_id": self.submenu_id,
            "item_id": self.item_id,
            "menuid": self.menuid,
            "submit_params": self.submit_params,
            "children": [c.to_dict() for c in self.children],
        }


def payload_of_page(text: str) -> Dict[str, str]:
    soup = BeautifulSoup(text, "html.parser")
    out: Dict[str, str] = {}
    for inp in soup.find_all("input"):
        name = inp.get("name")
        if name:
            out[name] = inp.get("value") or ""
    return out


def parse_submit_params(onclick: Optional[str]) -> Dict[str, str]:
    if not onclick:
        return {}
    m = re.search(r"addSubmitParam\('form',(\{.*?\})\)", onclick)
    if not m:
        return {}
    raw = m.group(1).replace("'", '"')
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return {str(k): str(v) for k, v in data.items()}


def left_menu_ids(home_html: str) -> Dict[str, str]:
    soup = BeautifulSoup(home_html, "html.parser")
    left = soup.find("div", {"class": "ui-slidemenu-content"})
    out: Dict[str, str] = {}
    if not left:
        return out
    for li in left.find_all("li"):
        span = li.find("span", {"class": "ui-menuitem-text"})
        if not span:
            continue
        classes = li.get("class") or []
        submenu_id = None
        for c in classes:
            if c.startswith("submenu_"):
                submenu_id = c.split("_", 1)[1]
                break
        if submenu_id:
            out[span.get_text(strip=True)] = submenu_id
    return out


def _direct_child_items(parent_li: Tag) -> List[Tag]:
    child_ul = parent_li.find("ul", recursive=False)
    if not child_ul:
        return []
    return [li for li in child_ul.find_all("li", recursive=False)]


def parse_sidebar_children(sidebar_html: str, parent_path: List[str]) -> List[MenuNode]:
    soup = BeautifulSoup(sidebar_html, "html.parser")
    parent_li = None
    if parent_path:
        for li in soup.find_all("li"):
            span = li.find("span", class_="ui-menuitem-text")
            if not span:
                continue
            if span.get_text(strip=True) != parent_path[-1]:
                continue
            classes = li.get("class") or []
            if "enfants-entierement-charges" in classes or any(
                c.startswith("submenu_") for c in classes
            ):
                parent_li = li
                if "enfants-entierement-charges" in classes:
                    break

    if parent_li is None:
        parent_li = soup.find("li", class_="enfants-entierement-charges")

    nodes: List[MenuNode] = []
    if parent_li is None:
        return nodes

    for li in _direct_child_items(parent_li):
        span = li.find("span", class_="ui-menuitem-text")
        if not span:
            continue
        name = span.get_text(strip=True)
        classes = li.get("class") or []
        submenu_id = None
        for c in classes:
            if c.startswith("submenu_"):
                submenu_id = c.split("_", 1)[1]
                break
        if submenu_id in (None, "null"):
            submenu_id = None

        a = li.find("a")
        onclick = a.get("onclick") if a else None
        item_id = None
        if a:
            for c in a.get("class") or []:
                if c.startswith("item_"):
                    item_id = c.split("_", 1)[1]
        params = parse_submit_params(onclick)
        nodes.append(
            MenuNode(
                name=name,
                path=parent_path + [name],
                submenu_id=submenu_id,
                item_id=item_id,
                menuid=params.get("form:sidebar_menuid"),
                submit_params=params,
            )
        )
    return nodes


def update_viewstate_from_ajax(payload: Dict[str, str], ajax_xml: str) -> None:
    xml = BeautifulSoup(ajax_xml, "xml")
    vs = xml.find("update", {"id": "j_id1:javax.faces.ViewState"})
    if vs and vs.text:
        payload["javax.faces.ViewState"] = vs.text


def sidebar_update_html(ajax_xml: str) -> str:
    xml = BeautifulSoup(ajax_xml, "xml")
    upd = xml.find("update", {"id": "form:sidebar"})
    return upd.text if upd else ""
