"""WebAurion / Keycloak login."""

from __future__ import annotations

from typing import Optional

from bs4 import BeautifulSoup

from .config import AppConfig, load_config
from .http import ThrottledSession, build_session


class LoginStudent:
    """ISEN-Ouest authenticated session."""

    def __init__(
        self,
        username: str,
        password: str,
        config: Optional[AppConfig] = None,
        session: Optional[ThrottledSession] = None,
    ) -> None:
        self.config = config or load_config()
        self.session = session or build_session(self.config)
        self.username = username
        self.password = password
        self.page = None
        self.logged_in = self.__login(username, password)

    def __login(self, username: str, password: str) -> bool:
        req = self.session.get("https://web.isen-ouest.fr/webAurion/?portail=false")
        soup = BeautifulSoup(req.text, "html.parser")
        form = soup.find("form")
        if form is None or not form.get("action"):
            return False

        payload = {
            "username": username,
            "password": password,
            "credentialId": "",
        }
        for inp in soup.find_all("input"):
            name = inp.get("name")
            if not name or name in payload or inp.get("type") == "submit":
                continue
            payload[name] = inp.get("value") or ""

        req = self.session.post(form["action"], data=payload)
        self.page = req

        if req.status_code != 200:
            return False

        # Failed Keycloak login stays on the auth page.
        title = ""
        soup2 = BeautifulSoup(req.text, "html.parser")
        if soup2.title and soup2.title.text:
            title = soup2.title.text.strip()
        if "Se connecter" in title or "login-actions" in req.url:
            return False
        if "Page d'accueil" in title or "j_idt" in req.text or "webAurion" in req.url:
            return True
        # Accept landing on WebAurion even if title differs.
        return "isen-ouest.fr" in req.url and "auth3" not in req.url

    def getSession(self):
        return self.session

    def getPage(self):
        return self.page
