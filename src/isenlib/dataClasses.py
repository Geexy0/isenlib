"""Shared WebAurion page helpers."""

from __future__ import annotations

import datetime
import json
from typing import Optional

import requests
from bs4 import BeautifulSoup

from . import classification
from .menu import payload_of_page, sidebar_update_html, update_viewstate_from_ajax


class DataClasses:
    def __init__(self) -> None:
        pass

    def webAurion(self, url: str, data: dict) -> requests.Response:
        main_page_url = self.baseMainPageUrl
        payload = dict(data)
        payload.update(self.payload)
        self.session.post(main_page_url, data=payload)
        return self.session.get(url)

    def getPayloadOfThePage(self, text: str) -> dict:
        return payload_of_page(text)

    def expand_submenu(self, submenu_id: str) -> BeautifulSoup:
        """AJAX-expand a sidebar submenu and refresh ViewState."""
        data = {
            "javax.faces.partial.ajax": "true",
            "javax.faces.source": "form:j_idt52",
            "javax.faces.partial.execute": "form:j_idt52",
            "javax.faces.partial.render": "form:sidebar",
            "form:j_idt52": "form:j_idt52",
            "webscolaapp.Sidebar.ID_SUBMENU": f"submenu_{submenu_id}",
        }
        data.update(self.payload)
        req = self.session.post(self.baseMainPageUrl, data=data)
        update_viewstate_from_ajax(self.payload, req.text)
        return BeautifulSoup(sidebar_update_html(req.text), "html.parser")

    def soupForPlanning(self, data: dict, id: str) -> BeautifulSoup:
        """Back-compat wrapper used by older call sites."""
        payload = dict(data)
        payload.update(self.payload)
        payload["webscolaapp.Sidebar.ID_SUBMENU"] = "submenu_" + id
        # Ensure remoteCommand fields exist
        payload.setdefault("javax.faces.partial.ajax", "true")
        payload.setdefault("javax.faces.source", "form:j_idt52")
        payload.setdefault("javax.faces.partial.execute", "form:j_idt52")
        payload.setdefault("javax.faces.partial.render", "form:sidebar")
        payload.setdefault("form:j_idt52", "form:j_idt52")
        req = self.session.post(self.baseMainPageUrl, data=payload)
        update_viewstate_from_ajax(self.payload, req.text)
        return BeautifulSoup(sidebar_update_html(req.text), "html.parser")

    def getWorkingTime(
        self,
        req: requests.Response,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        isOtherPlanning: bool = False,
        classe: str = "",
    ) -> classification.PlanningReport:
        payload = self.getPayloadOfThePage(req.text)
        if "form:date_input" not in payload:
            raise Exception("Planning page payload missing form:date_input")

        timestamp = int(
            datetime.datetime.strptime(payload["form:date_input"], "%d/%m/%Y").timestamp()
        )
        start_ms = (
            timestamp * 1000
            if not start_date
            else int(datetime.datetime.strptime(start_date, "%d-%m-%Y").timestamp()) * 1000
        )
        end_ms = (
            (timestamp + 518400) * 1000
            if not end_date
            else int(datetime.datetime.strptime(end_date, "%d-%m-%Y").timestamp()) * 1000
        )

        try:
            idform = list(payload.keys())[list(payload.values()).index("agendaWeek")][:-5]
        except ValueError as exc:
            raise Exception("Could not find agendaWeek widget on planning page") from exc

        offset = payload.get("form:offsetFuseauNavigateur") or "-3600000"
        data = {
            "javax.faces.partial.ajax": "true",
            "javax.faces.source": idform,
            "javax.faces.partial.execute": idform,
            "javax.faces.partial.render": idform,
            idform: idform,
            idform + "_start": str(start_ms),
            idform + "_end": str(end_ms),
            "form:offsetFuseauNavigateur": offset,
        }
        payload.update(data)
        if getattr(self, "language", None):
            payload.update(self.language)

        plan_url = req.url if "Planning" in (req.url or "") else self.planningUrl
        resp = self.session.post(plan_url, data=payload)
        soup = BeautifulSoup(resp.text, "xml")
        planning_node = soup.find("update", {"id": idform})
        if planning_node is None or not planning_node.text:
            raise Exception("Error while parsing the planning")

        try:
            planning = json.loads(planning_node.text)
        except json.JSONDecodeError as exc:
            raise Exception("Error while parsing the planning") from exc

        working_time = []
        for event in planning.get("events", []):
            info = event["title"].split(" - ")
            # Personal planning titles use "08h00 à 09h00 - room - TYPE - ..."
            # Group planning titles use "08h00 - 09h00 - TYPE - subject - ... - room"
            personal_style = (" à " in info[0]) if info else False
            other = isOtherPlanning or not personal_style

            event_data = {
                "id": event["id"],
                "start": event["start"],
                "end": event["end"],
                "class_name": event.get("className", ""),
                "type": info[2] if len(info) > 2 else "",
                "subject": "",
                "description": "",
                "instructors": info[-2] if len(info) > 2 else "",
                "start_time": "",
                "end_time": "",
                "room": "",
                "class_info": classe or "",
            }

            if other:
                event_data["start_time"] = info[0] if info else ""
                event_data["end_time"] = info[1] if len(info) > 1 else ""
                event_data["room"] = info[-1] if info else ""
                if event.get("className") == "DS":
                    event_data["subject"] = ", ".join(info[4:-3]) if len(info) > 7 else ""
                    event_data["description"] = ", ".join(info[4:-3]) if len(info) > 7 else ""
                else:
                    event_data["subject"] = info[3] if len(info) > 3 else ""
                    event_data["description"] = (
                        ", ".join(info[4:-2]) if len(info) > 6 else ""
                    )
                if not classe and info:
                    event_data["class_info"] = ""
            else:
                event_data["start_time"] = info[0].split(" à ")[0]
                event_data["end_time"] = info[0].split(" à ")[1]
                event_data["room"] = info[1] if len(info) > 1 else ""
                event_data["class_info"] = info[-1] if info else ""
                if event.get("className") == "DS":
                    event_data["subject"] = ", ".join(info[4:-3]) if len(info) > 7 else ""
                    event_data["description"] = ", ".join(info[4:-3]) if len(info) > 7 else ""
                else:
                    event_data["subject"] = info[3] if len(info) > 3 else ""
                    event_data["description"] = (
                        ", ".join(info[4:-2]) if len(info) > 6 else ""
                    )

            working_time.append(classification.Event(**event_data))

        return classification.PlanningReport(events=working_time)
