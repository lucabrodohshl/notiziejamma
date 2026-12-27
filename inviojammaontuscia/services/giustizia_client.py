"""Access to the public Decisioni e pareri search and documents."""

import logging
import json
import time
from pathlib import Path
import re
from io import BytesIO
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

SEARCH_URL = "https://www.giustizia-amministrativa.it/web/guest/dcsnprr"
NEW_SEARCH_URL = "https://trasparenza.cds.giustizia-amministrativa.it/decisione-e-pareri"
LEGACY_SEARCH_URL = "https://www.giustizia-amministrativa.it/dcsnprr-old"
HTTP_SEARCH_URLS = ("https://www.giustizia-amministrativa.it/web/guest/decisione-e-pareri", SEARCH_URL, LEGACY_SEARCH_URL)
PAGE_SIZE = 60
SEARCH_INTERVAL = 3
RETRY_DELAYS = (60, 120)
NO_RESULTS = re.compile(
    r"\b(?:nessun[oa]? (?:risultat[oi]|provvediment[oi])|"
    r"non (?:sono stati )?trovat[oi] (?:risultati|provvedimenti)|"
    r"(?:trovati\s+0\s+risultati|0\s+risultati(?:\s+trovati)?))\b",
    re.IGNORECASE,
)


class SearchError(RuntimeError):
    """The portal did not return a recognisable search response."""


class PortalAccessError(SearchError):
    def __init__(self, status, url, retry_after=None):
        parsed = urlsplit(url)
        super().__init__(f"HTTP {status} da {parsed.netloc}{parsed.path}")
        self.retry_after = retry_after


def _check_response(response):
    if response.status_code in (403, 429):
        raise PortalAccessError(response.status_code, response.url, response.headers.get("Retry-After"))
    response.raise_for_status()


def _wait(seconds, stop_check):
    deadline = time.monotonic() + seconds
    while True:
        if stop_check and stop_check():
            raise SearchError("Ricerca interrotta dall'utente")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(remaining, 1))


def _find_search_form(soup):
    # Liferay changes the portlet namespace when the search component is replaced.
    for form in soup.find_all("form", action=True):
        field = form.find(["input", "textarea"], attrs={"name": re.compile(r"searchtextProvvedimenti$", re.I)})
        if field:
            return form, field["name"]
        field = form.find("input", attrs={"placeholder": "Cerca per parola chiave", "name": True})
        if field and form.get("action"):
            return form, field["name"]
        for label in form.find_all("label"):
            if "ricerca libera" in label.get_text(" ", strip=True).lower():
                field = form.find(id=label.get("for")) if label.get("for") else label.find("input")
                if field and field.get("name"):
                    return form, field["name"]
    return None, None


def _form_payload(form, search_name, term, year):
    payload = {}
    for field in form.find_all(["input", "select", "textarea"], attrs={"name": True}):
        if field.has_attr("disabled"):
            continue
        field_type = field.get("type", "").lower()
        if field_type in {"submit", "button", "reset", "file"}:
            continue
        if field_type in {"checkbox", "radio"} and not field.has_attr("checked"):
            continue
        if field.name == "select":
            selected = field.find("option", selected=True) or field.find("option")
            value = selected.get("value", selected.get_text(strip=True)) if selected else ""
        else:
            value = field.get("value", "") if field.name == "input" else field.get_text()
        payload[field["name"]] = value

    prefix = search_name[:-len("searchtextProvvedimenti")] if search_name.lower().endswith("searchtextprovvedimenti") else None
    if prefix is not None:
        payload[prefix + "findBtn"] = "true"
        payload[prefix + "numeroProvvedimenti"] = ""
        payload[prefix + "isAdvancedSearch"] = "false"
        if year:
            payload[prefix + "DataYearItem"] = str(year)
        size = form.find("select", attrs={"name": prefix + "pageSize"})
        sizes = [int(option.get("value", "")) for option in size.find_all("option")
                 if option.get("value", "").isdigit()] if size else []
        payload[prefix + "pageSize"] = str(max((n for n in sizes if n <= PAGE_SIZE), default=PAGE_SIZE))
        if prefix + "cur" in payload:
            payload[prefix + "cur"] = "1"
        if prefix + "asSearchMode" in payload:
            payload[prefix + "asSearchMode"] = "provv"
    elif year:
        # Select the decision year by its available options when the field name changes.
        for select in form.find_all("select", attrs={"name": True}):
            option = select.find("option", string=str(year))
            if option:
                payload[select["name"]] = option.get("value", str(year))
                break
        else:
            raise SearchError("Campo anno del provvedimento non trovato")
    payload[search_name] = term
    return payload


def _document_url(element, base_url):
    urls = [element.get("href"), element.get("data-url"), element.get("data-href")]
    urls.extend(re.findall(r"['\"]([^'\"]+)['\"]", element.get("onclick", "")))
    for candidate in urls:
        if not candidate:
            continue
        url = urljoin(base_url, candidate)
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        if parsed.scheme not in {"http", "https"} or not host.endswith(".giustizia-amministrativa.it"):
            continue
        if "visualizza" in parsed.path.lower() or "nomefile=" in parsed.query.lower():
            return url
    return None


def parse_decisions(html, base_url):
    """Extract decision numbers and public document links from either portal."""
    soup = BeautifulSoup(html, "html.parser")
    decisions = {}
    for element in soup.select("a[href], [onclick], [data-url], [data-href]"):
        link = _document_url(element, base_url)
        if not link:
            continue
        filename = parse_qs(urlsplit(link).query).get("nomeFile", [""])[0]
        decision_id = re.match(r"(\d{9})(?:\D|$)", unquote(filename))
        if not decision_id:
            decision_id = re.match(r"(\d{9})\b", element.get_text(" ", strip=True))
        if not decision_id:
            article = element.find_parent("article")
            if article:
                decision_id = re.search(r"numero\s+provv\.?\s*:\s*(\d{9})", article.get_text(" ", strip=True), re.I)
        if decision_id:
            decisions.setdefault(decision_id.group(1), link)
    return list(decisions.items())


def _search_http(session, url, term, year, timeout):
    response = session.get(url, timeout=timeout, verify=False)
    _check_response(response)
    soup = BeautifulSoup(response.content, "html.parser")
    form, search_name = _find_search_form(soup)
    if form is None:
        raise SearchError("Modulo di ricerca classico non trovato")

    payload = _form_payload(form, search_name, term, year)
    action = urljoin(response.url, form["action"])
    headers = {"Referer": response.url}
    if form.get("method", "post").lower() == "get":
        result = session.get(action, params=payload, headers=headers, timeout=timeout, verify=False)
    else:
        result = session.post(action, data=payload, headers=headers, timeout=timeout, verify=False)
    _check_response(result)
    decisions = parse_decisions(result.content, result.url)
    if decisions:
        return decisions
    result_text = BeautifulSoup(result.content, "html.parser").get_text(" ", strip=True)
    if NO_RESULTS.search(result_text):
        return []
    raise SearchError("Risposta della ricerca priva di risultati riconoscibili")


def _search_new_portal(term, year, timeout):
    """The new portal submits its search with JavaScript."""
    try:
        from playwright.sync_api import sync_playwright, Error as PlaywrightError
    except ImportError as exc:
        raise SearchError(
            "Per il nuovo portale installare playwright e Chromium: "
            "python -m pip install playwright; python -m playwright install chromium"
        ) from exc

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(locale="it-IT")
                page.set_default_timeout(timeout * 1000)
                response = page.goto(NEW_SEARCH_URL, wait_until="domcontentloaded", timeout=timeout * 1000)
                if response and response.status in (403, 429):
                    raise PortalAccessError(response.status, response.url, response.headers.get("retry-after"))
                if response and response.status >= 400:
                    raise SearchError(f"HTTP {response.status} aprendo il nuovo portale")
                keyword = page.get_by_placeholder(re.compile(r"cerca per parola chiave", re.I))
                keyword.fill(term)
                if year:
                    year_select = page.locator("select:visible").filter(
                        has=page.locator("option").filter(has_text=re.compile(rf"^\s*{re.escape(str(year))}\s*$"))
                    ).first
                    year_select.select_option(label=str(year))
                page.get_by_role("button", name="Applica", exact=True).click()
                page.wait_for_load_state("networkidle")

                decisions = {}
                seen_pages = set()
                while len(decisions) < PAGE_SIZE:
                    page.wait_for_function(
                        """() => [...document.querySelectorAll('a[href], [onclick], [data-url], [data-href]')]
                            .some(el => /visualizza|nomeFile=/i.test([el.getAttribute('href'), el.getAttribute('onclick'), el.getAttribute('data-url'), el.getAttribute('data-href')].join(' ')))
                            || /nessun[oa]? (risultat[oi]|provvediment[oi])|0\\s+risultati/i.test(document.body.innerText)"""
                    )
                    results = parse_decisions(page.content(), page.url)
                    if not results:
                        if NO_RESULTS.search(page.locator("body").inner_text()):
                            return list(decisions.items())
                        raise SearchError("Risultati presenti ma link ai provvedimenti non riconosciuti")
                    signature = tuple(results)
                    if signature in seen_pages:
                        break
                    seen_pages.add(signature)
                    decisions.update(results)
                    if len(decisions) >= PAGE_SIZE:
                        break
                    next_page = page.locator("a:visible, button:visible").filter(
                        has_text=re.compile(r"^\s*(?:successiv[ao]|avanti|›|»)\s*$", re.I)
                    ).or_(page.locator(
                        '[aria-label*="successiv" i]:visible, [aria-label*="next" i]:visible, a[rel="next"]:visible'
                    )).first
                    if not next_page.count() or not next_page.is_enabled() or next_page.get_attribute("aria-disabled") == "true":
                        break
                    next_page.click()
                    page.wait_for_load_state("networkidle")
                return list(decisions.items())[:PAGE_SIZE]
            finally:
                browser.close()
    except PlaywrightError as exc:
        raise SearchError(f"Errore durante la ricerca nel nuovo portale: {exc}") from exc


def search_decisions(session, term, year, timeout, stop_check=None, search_interval_seconds=SEARCH_INTERVAL):
    """Reuse the working search route and respect temporary portal refusals."""
    state = getattr(session, "_giustizia_search_state", None)
    if not isinstance(state, dict):
        state = {"route": None, "last_search": None}
        session._giustizia_search_state = state

    last = state["last_search"]
    _wait(max(0, search_interval_seconds) if last is not None else 0, stop_check)
    state["last_search"] = time.monotonic()

    def search_route(route):
        if route == "browser":
            return _search_new_portal(term, year, timeout)
        return _search_http(session, route, term, year, timeout)

    if state["route"] is None:
        errors = []
        for route in (*HTTP_SEARCH_URLS, "browser"):
            try:
                decisions = search_route(route)
            except (requests.RequestException, SearchError) as error:
                errors.append(str(error))
            else:
                state["route"] = route
                return decisions
        raise SearchError("; ".join(errors))

    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            return search_route(state["route"])
        except PortalAccessError as error:
            if attempt == len(RETRY_DELAYS):
                raise
            retry_after = int(error.retry_after) if error.retry_after and error.retry_after.isdigit() else 0
            delay = max(RETRY_DELAYS[attempt], retry_after)
            logger.warning("%s. Pausa di %d secondi, poi riprovo '%s'.", error, delay, term)
            _wait(delay, stop_check)
            state["last_search"] = time.monotonic()
        except requests.RequestException as error:
            raise SearchError(str(error)) from error


def load_search_start(data_folder, terms, year):
    path = Path(data_folder) / "search_progress.json"
    if path.exists():
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
            if state.get("year") == str(year) and state.get("next_term") in terms:
                return terms.index(state["next_term"])
        except (ValueError, OSError):
            logger.warning("Impossibile leggere il progresso della ricerca Giustizia")
    return 0


def save_search_progress(data_folder, next_term, year):
    path = Path(data_folder) / "search_progress.json"
    temporary_path = path.with_suffix(".tmp")
    temporary_path.write_text(json.dumps({"year": str(year), "next_term": next_term}), encoding="utf-8")
    temporary_path.replace(path)


def fetch_decision_text(session, url, timeout):
    """Read both HTML and PDF decisions before sending them for processing."""
    try:
        response = session.get(url, timeout=timeout, verify=False)
        response.raise_for_status()
        if response.content.startswith(b"%PDF-") or "application/pdf" in response.headers.get("Content-Type", "").lower():
            from PyPDF2 import PdfReader
            from PyPDF2.errors import PdfReadError
            try:
                reader = PdfReader(BytesIO(response.content))
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
            except PdfReadError as exc:
                raise SearchError(f"PDF non leggibile: {exc}") from exc
        else:
            soup = BeautifulSoup(response.content, "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            text = soup.get_text(" ", strip=True)
            if soup.title and re.search(r"errore|error|access denied", soup.title.get_text(), re.I):
                raise SearchError("Il portale ha restituito una pagina di errore")
        if not text.strip():
            raise SearchError("Documento senza testo estraibile")
        return text.strip()
    except (requests.RequestException, ImportError, SearchError, ValueError) as exc:
        logger.warning("Errore nel download del provvedimento: %s", exc)
        return None
