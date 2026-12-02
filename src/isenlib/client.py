"""WebAurion client: personal data, school reports, group timetables."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from bs4 import BeautifulSoup

from . import Login, classification, dataClasses
from .config import AppConfig, load_config
from .menu import (
    MenuNode,
    left_menu_ids,
    parse_sidebar_children,
    parse_submit_params,
    payload_of_page,
)


class Client(Login.LoginStudent, dataClasses.DataClasses):
    def __init__(
        self,
        username: str,
        password: str,
        config: Optional[AppConfig] = None,
    ) -> None:
        self.config = config or load_config()
        super().__init__(username, password, config=self.config)

        if not self.logged_in:
            raise Exception("Error while logging in")

        req = self.page
        self.baseMainPageUrl = (
            "https://web.isen-ouest.fr/webAurion/faces/MainMenuPage.xhtml"
        )
        self.planningUrl = "https://web.isen-ouest.fr/webAurion/faces/Planning.xhtml"
        self.choixPlanningUrl = (
            "https://web.isen-ouest.fr/webAurion/faces/ChoixPlanning.xhtml"
        )
        self.choixDonneeUrl = (
            "https://web.isen-ouest.fr/webAurion/faces/ChoixDonnee.xhtml"
        )

        self.payload = self.getPayloadOfThePage(req.text)
        # Prefer French if the language widget exists; do not hard-require an id.
        self.language: Dict[str, str] = {}
        for key, value in list(self.payload.items()):
            if key.endswith("_input") and value == "275805":
                self.language[key] = value

        soup = BeautifulSoup(req.text, "html.parser")
        self.id_leftMenu = left_menu_ids(req.text)

        self.payloadForAbsences = {}
        self.payloadForGrades = {}
        self.payloadForPlanning = {}
        for block in soup.find_all("div", {"class": "DispInline"}):
            link = block.find("a")
            if not link:
                continue
            label = link.get_text(strip=True)
            onclick = link.get("onclick") or ""
            try:
                params = parse_submit_params(onclick)
                # Some shortcuts are addSubmitParam with a single j_idt key
                if not params and "addSubmitParam" in onclick:
                    m = re.search(r"addSubmitParam\('form',(\{.*?\})\)", onclick)
                    if m:
                        params = json.loads(m.group(1).replace("'", '"'))
            except Exception:
                params = {}
            if label == "Dernière note" and params:
                self.payloadForGrades = params
            elif label == "Absences à justifier" and params:
                self.payloadForAbsences = params
            elif label == "Planning" and params:
                self.payloadForPlanning = params

        self.dataOtherPlanning = {
            "javax.faces.partial.ajax": "true",
            "javax.faces.source": "form:j_idt52",
            "javax.faces.partial.execute": "form:j_idt52",
            "javax.faces.partial.render": "form:sidebar",
            "form:j_idt52": "form:j_idt52",
        }
        self.dataOtherPlanning.update(self.payload)

        self.payloadReport: Dict[str, str] = {}
        self.infoReport: Optional[classification.SchoolReport] = None
        self._group_tree: Optional[MenuNode] = None
        self._last_page_kind = "home"

    def ensure_home(self) -> None:
        """Return to the WebAurion home page and refresh ViewState / left menu."""
        req = self.session.get("https://web.isen-ouest.fr/webAurion/?portail=false")
        self.page = req
        self.payload = self.getPayloadOfThePage(req.text)
        self.id_leftMenu = left_menu_ids(req.text)
        self.dataOtherPlanning = {
            "javax.faces.partial.ajax": "true",
            "javax.faces.source": "form:j_idt52",
            "javax.faces.partial.execute": "form:j_idt52",
            "javax.faces.partial.render": "form:sidebar",
            "form:j_idt52": "form:j_idt52",
        }
        self.dataOtherPlanning.update(self.payload)
        self._refresh_home_shortcuts(req.text)

    def _refresh_home_shortcuts(self, home_html: str) -> None:
        soup = BeautifulSoup(home_html, "html.parser")
        for block in soup.find_all("div", {"class": "DispInline"}):
            link = block.find("a")
            if not link:
                continue
            label = link.get_text(strip=True)
            params = parse_submit_params(link.get("onclick"))
            if label == "Dernière note" and params:
                self.payloadForGrades = params
            elif label == "Absences à justifier" and params:
                self.payloadForAbsences = params
            elif label == "Planning" and params:
                self.payloadForPlanning = params

    # --- personal APIs -------------------------------------------------

    def grades(self) -> classification.GradeReport:
        self.ensure_home()
        grade_url = (
            "https://web.isen-ouest.fr/webAurion/faces/LearnerNotationListPage.xhtml"
        )
        page_grade = self.webAurion(grade_url, dict(self.payloadForGrades))
        soup = BeautifulSoup(page_grade.text, "html.parser")
        title = soup.find("title").text.strip() if soup.find("title") else ""
        if title != "Mes notes":
            raise Exception("You are not connected to WebAurion (grades)")

        result = soup.find_all("tr")[1:]
        grades = []
        grade_sum = 0.0
        grade_count = 0
        for tr in result:
            date, code, name, grade, absence, appreciation, instructors = (
                td.text for td in tr.find_all("td")
            )
            if grade not in ("", "-"):
                grade_sum += float(grade)
                grade_count += 1
            grades.append(
                classification.Grade(
                    date=date,
                    code=code,
                    name=name,
                    grade=grade,
                    absence=absence,
                    appreciation=appreciation,
                    instructors=instructors,
                )
            )
        average = round(grade_sum / grade_count, 2) if grade_count else 0
        return classification.GradeReport(grade_average=average, grades=grades)

    def absences(self) -> classification.AbsenceReport:
        absences_url = "https://web.isen-ouest.fr/webAurion/faces/MesAbsences.xhtml"
        absences_page = self.webAurion(absences_url, dict(self.payloadForAbsences))
        soup = BeautifulSoup(absences_page.text, "html.parser")
        title = soup.find("title").text.strip() if soup.find("title") else ""
        if title != "Mes absences":
            raise Exception("You are not connected to WebAurion (absences)")

        check_absences = soup.find_all("tr")[6:]
        bodies = soup.find_all("tbody")
        result = bodies[1].find_all("tr") if len(bodies) > 1 else []
        if (
            len(result) == 1
            and check_absences
            and check_absences[0].find_all("td")[0].text == "Aucune absence."
        ):
            return classification.AbsenceReport(nbAbsences="0", time="0", data=[])

        total = bodies[2].find_all("tr") if len(bodies) > 2 else []
        absences_data = []
        for tr in result:
            tds = tr.find_all("td")
            absences_data.append(
                classification.Absence(
                    date=tds[0].text,
                    reason=tds[1].text,
                    duration=tds[2].text,
                    schedule=tds[3].text,
                    course=tds[4].text,
                    instructor=tds[5].text,
                    subject=tds[6].text,
                )
            )
        nb = total[0].find_all("td")[1].text if total else str(len(absences_data))
        time_total = total[1].find_all("td")[1].text if len(total) > 1 else ""
        return classification.AbsenceReport(
            nbAbsences=nb, time=time_total, data=absences_data
        )

    def planning(
        self, start_date: Optional[str] = None, end_date: Optional[str] = None
    ) -> classification.PlanningReport:
        page_planning = self.webAurion(
            self.planningUrl, dict(self.payloadForPlanning)
        )
        return self.getWorkingTime(
            req=page_planning, start_date=start_date, end_date=end_date
        )

    def getMyClass(self) -> str:
        self.ensure_home()
        information = "Scolarité"
        if information not in self.id_leftMenu:
            raise Exception("Scolarité menu not found")
        soup = self.expand_submenu(self.id_leftMenu[information])
        # Prefer label-based menuid for "Mes inscriptions année en cours"
        params = None
        for li in soup.find_all("li"):
            span = li.find("span", class_="ui-menuitem-text")
            if span and span.get_text(strip=True) == "Mes inscriptions année en cours":
                params = parse_submit_params(li.find("a").get("onclick"))
                break
        if not params:
            raise Exception("Could not find Mes inscriptions année en cours")

        req = self.session.post(
            self.baseMainPageUrl, data={**self.payload, **params}
        )
        self.payload = self.getPayloadOfThePage(req.text)
        soup = BeautifulSoup(req.text, "html.parser")
        row = soup.find("tr", {"class": "CursorInitial"})
        if not row:
            rows = soup.find_all("tr", {"class": "CursorInitial"})
            row = rows[0] if rows else None
        if not row:
            raise Exception("Could not parse class row")
        return row.find_all("td")[0].text

    # --- school reports ------------------------------------------------

    def _open_menu_leaf(self, *labels: str) -> BeautifulSoup:
        """Expand/click a path of sidebar labels starting from a top-level item."""
        if not labels:
            raise ValueError("labels required")
        self.ensure_home()
        top = labels[0]
        if top not in self.id_leftMenu:
            raise Exception(f"Top menu not found: {top}")
        soup = self.expand_submenu(self.id_leftMenu[top])
        for label in labels[1:]:
            node = None
            for li in soup.find_all("li"):
                span = li.find("span", class_="ui-menuitem-text")
                if span and span.get_text(strip=True) == label:
                    node = li
                    break
            if node is None:
                raise Exception(f"Menu label not found: {label}")
            classes = node.get("class") or []
            submenu_id = next(
                (c.split("_", 1)[1] for c in classes if c.startswith("submenu_")),
                None,
            )
            a = node.find("a")
            onclick = a.get("onclick") if a else None
            params = parse_submit_params(onclick)
            # Parent folders: expand even if an empty/non-submit anchor exists.
            if submenu_id and not params:
                soup = self.expand_submenu(submenu_id)
                continue
            if not params:
                raise Exception(f"No submit params for menu label: {label}")
            req = self.session.post(
                self.baseMainPageUrl, data={**self.payload, **params}
            )
            self.payload = self.getPayloadOfThePage(req.text)
            return BeautifulSoup(req.text, "html.parser")
        return soup

    def getSchoolReport(self) -> classification.SchoolReport:
        """List school documents under Scolarité → Mes documents → Mes bulletins."""
        soup = self._open_menu_leaf("Scolarité", "Mes documents", "Mes bulletins")
        self.payloadReport = self.getPayloadOfThePage(str(soup))

        docs: List[classification.SchoolReportData] = []

        # Legacy shape: <select> of PDF options inside a datatable wrapper
        wrapper = soup.find("div", {"class": "ui-datatable-tablewrapper"})
        if wrapper:
            select = wrapper.find("select")
            if select:
                for opt in select.find_all("option"):
                    value = opt.get("value")
                    if not value:
                        continue
                    name = opt.get_text(strip=True)
                    if not name.lower().endswith(".pdf"):
                        name = name.split(".pdf")[0].strip() + ".pdf"
                    docs.append(classification.SchoolReportData(name=name, id=value))

        # Newer ChoixDonnee search UI: rows in datatable body
        if not docs:
            for tr in soup.select("tbody.ui-datatable-data tr"):
                if "ui-datatable-empty-message" in (tr.get("class") or []):
                    continue
                tds = tr.find_all("td")
                if not tds:
                    continue
                name = tds[0].get_text(strip=True) or tr.get_text(" ", strip=True)
                doc_id = tr.get("data-rk") or tr.get("data-ri") or name
                if name and "Aucun enregistrement" not in name:
                    if not name.lower().endswith(".pdf"):
                        name = f"{name}.pdf"
                    docs.append(classification.SchoolReportData(name=name, id=str(doc_id)))

        report = classification.SchoolReport(nbReports=len(docs), data=docs)
        self.infoReport = report
        return report

    # aliases
    def get_school_report(self) -> classification.SchoolReport:
        return self.getSchoolReport()

    def downloadReport(
        self, path: Optional[str] = None, idReport: Optional[str] = None
    ) -> None:
        if not self.payloadReport:
            self.infoReport = self.getSchoolReport()
        if self.infoReport is None or self.infoReport.nbReports == 0:
            raise Exception("The user does not have any report")

        if self.infoReport.nbReports > 1 and path is None and idReport is None:
            for report in self.infoReport.data:
                self.downloadReport(path=report.name, idReport=report.id)
            return

        if path is None and idReport is not None:
            for item in self.infoReport.data:
                if item.id == idReport:
                    path = item.name
                    break
            if path is None:
                raise Exception("The report is not found")

        if idReport is None:
            item = self.infoReport.data[0]
            path = path or item.name
            idReport = item.id

        out = Path(path)
        if not out.is_absolute():
            out = self.config.reports_path() / out
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.suffix.lower() != ".pdf":
            out = out.with_suffix(".pdf")

        # Prefer discovered document input / download controls on ChoixDonnee.
        payload = dict(self.payloadReport)
        # Common legacy pattern
        doc_inputs = [k for k in payload if k.endswith("documents_input")]
        download_btns = [
            k
            for k in payload
            if k.startswith("form:") and k.count("j_idt") >= 1 and payload.get(k) == k
        ]
        if doc_inputs:
            payload[doc_inputs[0]] = idReport
        # Heuristic: set first documents_input-like or selection
        selection_keys = [k for k in payload if k.endswith("_selection")]
        if selection_keys:
            payload[selection_keys[0]] = idReport

        # Try clicking a button that looks like download if present in cached HTML isn't available;
        # fall back to posting known legacy control names when present in payload keys.
        legacy = [
            k for k in payload if k.endswith(":j_idt209") or k.endswith(":j_idt209".lower())
        ]
        posted = False
        for key in list(payload):
            if key.endswith("documents_input"):
                continue
        # Find buttons from payloadReport page isn't stored; use best-effort posts.
        candidates = []
        for k in payload:
            if "document" in k.lower() and not k.endswith("_input"):
                candidates.append(k)
        for k in payload:
            if k.endswith(":j_idt209"):
                candidates.append(k)

        if candidates:
            for btn in candidates:
                data = dict(payload)
                if doc_inputs:
                    data[doc_inputs[0]] = idReport
                data[btn] = btn
                req = self.session.post(self.choixDonneeUrl, data=data)
                if req.status_code == 200 and req.content[:4] == b"%PDF":
                    out.write_bytes(req.content)
                    posted = True
                    break

        if not posted:
            # Last resort: POST with selection only
            data = dict(payload)
            if doc_inputs:
                data[doc_inputs[0]] = idReport
            if selection_keys:
                data[selection_keys[0]] = idReport
            req = self.session.post(self.choixDonneeUrl, data=data)
            if req.content[:4] == b"%PDF":
                out.write_bytes(req.content)
            else:
                raise Exception(
                    "Could not download report PDF (none available or controls changed)"
                )

    def download_report(
        self, path: Optional[str] = None, idReport: Optional[str] = None
    ) -> None:
        return self.downloadReport(path=path, idReport=idReport)

    # --- group planning ------------------------------------------------

    def list_group_planning_tree(
        self, refresh: bool = False, include_old: Optional[bool] = None
    ) -> MenuNode:
        """Discover the full Plannings des groupes tree (cached on the instance)."""
        if self._group_tree is not None and not refresh:
            return self._group_tree

        self.ensure_home()
        include_old = (
            self.config.dump.include_old if include_old is None else include_old
        )
        root_name = "Plannings des groupes"
        if root_name not in self.id_leftMenu:
            raise Exception(f"{root_name} not in left menu")

        root = MenuNode(
            name=root_name,
            path=[root_name],
            submenu_id=self.id_leftMenu[root_name],
        )

        def walk(node: MenuNode) -> None:
            if not node.submenu_id:
                return
            soup = self.expand_submenu(node.submenu_id)
            children = parse_sidebar_children(str(soup), node.path)
            for child in children:
                if (not include_old) and child.name.strip().upper().endswith("OLD"):
                    continue
                if "Plannings OLD" in child.name and not include_old:
                    continue
                node.children.append(child)
                if child.submenu_id and not child.submit_params:
                    walk(child)

        walk(root)
        self._group_tree = root

        cache_dir = self.config.cache_path()
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / "group_tree.json").write_text(
            json.dumps(root.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return root

    def iter_group_leaves(
        self, include_old: Optional[bool] = None
    ) -> List[MenuNode]:
        tree = self.list_group_planning_tree(include_old=include_old)
        leaves: List[MenuNode] = []

        def rec(n: MenuNode) -> None:
            if n.submit_params:
                leaves.append(n)
            for c in n.children:
                rec(c)

        rec(tree)
        return leaves

    def _expand_leaf_parents(self, leaf: MenuNode) -> None:
        path_names = leaf.path
        if not path_names or path_names[0] not in self.id_leftMenu:
            return
        self.expand_submenu(self.id_leftMenu[path_names[0]])
        tree = self.list_group_planning_tree()
        cursor = tree
        for name in path_names[1:-1]:
            nxt = next((c for c in cursor.children if c.name == name), None)
            if nxt is None:
                break
            if nxt.submenu_id:
                self.expand_submenu(nxt.submenu_id)
            cursor = nxt

    def _open_choix_planning(
        self, leaf: MenuNode, *, reset_home: bool = True
    ) -> BeautifulSoup:
        """Open ChoixPlanning for a leaf.

        Always prefer a fresh home ViewState. After Planning.xhtml, posting the
        old ViewState to MainMenuPage.xhtml causes HTTP 500.
        """
        if not leaf.submit_params:
            raise Exception(f"Not a leaf planning node: {leaf.path}")

        def _post_leaf() -> Any:
            return self.session.post(
                self.baseMainPageUrl, data={**self.payload, **leaf.submit_params}
            )

        # After a planning view, never reuse Planning ViewState on MainMenu.
        if reset_home or "Planning" in (getattr(self, "_last_page_kind", "") or ""):
            self.ensure_home()
            self._expand_leaf_parents(leaf)

        try:
            req = _post_leaf()
        except RuntimeError:
            self.ensure_home()
            self._expand_leaf_parents(leaf)
            req = _post_leaf()

        if "ChoixPlanning" not in (req.url or ""):
            self.ensure_home()
            self._expand_leaf_parents(leaf)
            req = _post_leaf()

        self.payload = self.getPayloadOfThePage(req.text)
        self._last_page_kind = "ChoixPlanning"
        if "ChoixPlanning" not in req.url:
            raise Exception(
                f"Expected ChoixPlanning for {leaf.path}, got {req.url}"
            )
        return BeautifulSoup(req.text, "html.parser")

    def list_groups_for_leaf(
        self, leaf: MenuNode, *, reset_home: bool = True
    ) -> List[Dict[str, str]]:
        soup = self._open_choix_planning(leaf, reset_home=reset_home)
        groups = []
        for tr in soup.select("tr[data-rk]"):
            span = tr.find("span", class_="preformatted")
            name = span.get_text(strip=True) if span else tr.get_text(" ", strip=True)
            groups.append({"id": tr.get("data-rk"), "name": name})
        return groups

    def _planning_from_choix(
        self,
        soup: BeautifulSoup,
        group_id: str,
        group_name: str,
        leaf: MenuNode,
        start_date: Optional[str],
        end_date: Optional[str],
    ) -> classification.PlanningReport:
        payload = self.getPayloadOfThePage(str(soup))
        selection = next((k for k in payload if k.endswith("_selection")), None)
        if not selection:
            raise Exception("Could not find group selection field")
        payload[selection] = group_id
        payload[selection.replace("_selection", "_checkbox")] = "on"
        for key in list(payload):
            if key.endswith("_reflowDD") and not payload[key]:
                payload[key] = "0_0"

        voir = None
        for button in soup.find_all("button"):
            if "Voir planning" in button.get_text():
                voir = button.get("name")
                break
        if not voir:
            raise Exception("Could not find 'Voir planning' button")
        payload[voir] = voir

        req = self.session.post(self.choixPlanningUrl, data=payload)
        self.payload = self.getPayloadOfThePage(req.text)
        self._last_page_kind = "Planning"
        return self.getWorkingTime(
            req=req,
            start_date=start_date,
            end_date=end_date,
            isOtherPlanning=True,
            classe=group_name or " / ".join(leaf.path),
        )

    def get_group_planning(
        self,
        leaf: MenuNode,
        group_id: str,
        group_name: str = "",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        *,
        reset_home: bool = True,
        use_cache: bool = True,
        force: bool = False,
    ) -> classification.PlanningReport:
        """Fetch one group timetable, optionally refreshing disk cache.

        use_cache=True + force=False → download live, compare to cache; rewrite
        only if missing or different; return live report.
        force=True → ignore cache equality, redownload, overwrite cache/dumps.
        use_cache=False → live only, do not read/write cache.
        """
        from . import cache_store

        start_date, end_date = (
            (start_date, end_date)
            if start_date and end_date
            else self.resolve_default_dates()
        )
        name = group_name or group_id
        cached_report = None
        if use_cache and group_name:
            cached = cache_store.load_cached(
                self.config, leaf.path, group_name, start_date, end_date
            )
            if cached is not None:
                cached_report = cached[1]

        soup = self._open_choix_planning(leaf, reset_home=reset_home)
        report = self._planning_from_choix(
            soup, group_id, group_name, leaf, start_date, end_date
        )
        if use_cache and (
            force or cached_report is None or not cache_store.plannings_equal(cached_report, report)
        ):
            cache_store.save_cached(
                self.config,
                leaf.path,
                {"id": group_id, "name": group_name or name},
                start_date,
                end_date,
                report,
            )
        return report

    def iter_leaf_group_plannings(
        self,
        leaf: MenuNode,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        skip_group_ids: Optional[set] = None,
        *,
        use_cache: bool = True,
        force: bool = False,
        compare_cache: bool = True,
    ):
        """Open one campus/leaf, then yield (group, planning_or_None, error_or_None).

        Always re-homes between groups to avoid MainMenu ViewState HTTP 500.
        Yields planning=None when skipped via skip_group_ids (presence-only resume).

        compare_cache=True (default): always fetch live; rewrite disk only when
        cache is missing or events differ. skip_group_ids still skips network.
        """
        from . import cache_store

        skip_group_ids = skip_group_ids or set()
        start_date, end_date = (
            (start_date, end_date)
            if start_date and end_date
            else self.resolve_default_dates()
        )
        soup = self._open_choix_planning(leaf, reset_home=True)
        groups = []
        for tr in soup.select("tr[data-rk]"):
            span = tr.find("span", class_="preformatted")
            name = span.get_text(strip=True) if span else tr.get_text(" ", strip=True)
            groups.append({"id": tr.get("data-rk"), "name": name})

        need_reopen = False
        for group in groups:
            if (
                not force
                and (
                    group["id"] in skip_group_ids
                    or group["name"] in skip_group_ids
                )
            ):
                yield group, None, None, "skipped"
                continue
            try:
                if need_reopen:
                    soup = self._open_choix_planning(leaf, reset_home=True)
                report = self._planning_from_choix(
                    soup,
                    group["id"],
                    group["name"],
                    leaf,
                    start_date,
                    end_date,
                )
                need_reopen = True
                status = "new"
                if use_cache:
                    cached_report = None
                    if compare_cache or not force:
                        cached = cache_store.load_cached(
                            self.config,
                            leaf.path,
                            group["name"],
                            start_date,
                            end_date,
                        )
                        if cached is not None:
                            cached_report = cached[1]
                    if (
                        not force
                        and compare_cache
                        and cached_report is not None
                        and cache_store.plannings_equal(cached_report, report)
                    ):
                        status = "unchanged"
                    else:
                        cache_store.save_cached(
                            self.config,
                            leaf.path,
                            group,
                            start_date,
                            end_date,
                            report,
                        )
                        status = "updated" if cached_report is not None else "new"
                yield group, report, None, status
            except Exception as exc:
                need_reopen = True
                yield group, None, str(exc), None

    def resolve_default_dates(self) -> tuple[str, str]:
        dump = self.config.dump
        if dump.start_date and dump.end_date:
            return dump.start_date, dump.end_date
        start = datetime.now()
        end = start + timedelta(days=max(dump.default_range_days, 1))
        return start.strftime("%d-%m-%Y"), end.strftime("%d-%m-%Y")

    # camelCase aliases matching upstream style
    def listGroupPlanningTree(self, refresh: bool = False):
        return self.list_group_planning_tree(refresh=refresh)

    def getGroupPlanning(self, *args, **kwargs):
        return self.get_group_planning(*args, **kwargs)

    def getOtherPlanning(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        path: Optional[List[str]] = None,
        group_name: Optional[str] = None,
        group_id: Optional[str] = None,
        *,
        use_cache: bool = True,
        force: bool = False,
    ) -> classification.PlanningReport:
        """Fetch one group planning by menu path + group name/id (cached by default)."""
        if not path:
            raise ValueError("path is required, e.g. ['Plannings des groupes', 'Plannings Années 1', 'Plannings A1 Caen']")
        leaves = self.iter_group_leaves()
        leaf = next((l for l in leaves if l.path == path or l.path[1:] == path), None)
        if leaf is None:
            # allow matching by final label only if unique
            cands = [l for l in leaves if l.path[-1] == path[-1]]
            if len(cands) == 1:
                leaf = cands[0]
            else:
                raise Exception(f"Leaf not found for path={path}")
        groups = self.list_groups_for_leaf(leaf)
        if group_id:
            g = next((x for x in groups if x["id"] == group_id), None)
        elif group_name:
            g = next((x for x in groups if x["name"] == group_name), None)
        else:
            raise ValueError("group_name or group_id required")
        if not g:
            raise Exception(
                f"Group not found. Available: {[x['name'] for x in groups]}"
            )
        return self.get_group_planning(
            leaf,
            g["id"],
            g["name"],
            start_date=start_date,
            end_date=end_date,
            use_cache=use_cache,
            force=force,
        )

    def redownload_timetables(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        *,
        force: bool = False,
        only_missing: bool = True,
        include_old: Optional[bool] = None,
        campuses: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Redownload group timetables into cache/dumps.

        only_missing=True (default): fetch groups not yet cached.
        force=True: refetch everything and overwrite cache.
        campuses: optional filter (e.g. ['caen', 'brest']).
        """
        from .dump import dump_all_group_plannings

        if force:
            only_missing = False
        return dump_all_group_plannings(
            self,
            start_date=start_date,
            end_date=end_date,
            skip_cached=only_missing and not force,
            include_old=include_old,
            force=force,
            campuses=campuses,
        )
