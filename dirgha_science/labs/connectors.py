"""Live search connectors: Europe PMC and arXiv, stdlib ``urllib`` only.

Both connectors implement the ``SearchConnector`` protocol from
``deepresearch`` (``search(query, max_results) -> list[SourceRecord]``), so
they drop straight into ``DeepResearchLoop`` in place of ``FakeConnector``.

Contracts shared by both:

* HTTP failures, transport errors, and unparseable bodies raise
  :class:`ConnectorError` with a ``status`` attribute (the HTTP status code
  when the server sent one, else ``None``) and a ``url`` attribute.
* An empty result set (no hits) returns ``[]`` -- never an exception.
* Records with empty text are skipped: they cannot support a verbatim
  quote downstream (``archive_sources`` would drop them anyway).

No third-party dependency is used; requests go through
``urllib.request.urlopen`` so tests can monkeypatch it offline.
"""

from __future__ import annotations

import json
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .deepresearch import SourceRecord

__all__ = ["ArxivConnector", "ConnectorError", "EuropePMCConnector"]

EUROPE_PMC_BASE_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest"
ARXIV_BASE_URL = "https://export.arxiv.org"
_USER_AGENT = "dirgha-science-connectors/0.1 (deep-research search)"

# Patch point: tests may replace ``connectors.urlopen`` *or*
# ``urllib.request.urlopen``; ``_open_url`` honours either (see below).
_DEFAULT_URLOPEN = urllib.request.urlopen


class ConnectorError(RuntimeError):
    """A live search request failed (HTTP, transport, or unparsable body)."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        url: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        # Alias matching the vendored EuropePMCError attribute name.
        self.status_code = status
        self.url = url


def _open_url(request: Request, *, timeout: float):
    """Call ``urlopen``, honouring a monkeypatch on either module."""

    patched = urllib.request.urlopen
    if patched is not _DEFAULT_URLOPEN:
        return patched(request, timeout=timeout)
    return urlopen(request, timeout=timeout)


def _clean(value: Any) -> str:
    """Collapse all whitespace runs (titles/abstracts/summaries)."""

    if value is None:
        return ""
    return " ".join(str(value).split())


def _response_status(response: Any) -> int | None:
    for attr in ("status", "code"):
        value = getattr(response, attr, None)
        if isinstance(value, int):
            return value
    getcode = getattr(response, "getcode", None)
    if callable(getcode):
        try:
            value = getcode()
        except Exception:
            return None
        if isinstance(value, int):
            return value
    return None


def _fetch(
    url: str,
    *,
    timeout: float,
    headers: Mapping[str, str],
    source: str,
) -> tuple[bytes, int | None]:
    """GET ``url`` and return ``(body, status)``; failures -> ConnectorError."""

    request = Request(url, headers=dict(headers))
    try:
        response = _open_url(request, timeout=timeout)
    except HTTPError as exc:
        raise ConnectorError(
            f"{source} search failed with HTTP {exc.code} for {url}: "
            f"{getattr(exc, 'reason', None) or exc}",
            status=exc.code,
            url=url,
        ) from exc
    except URLError as exc:
        raise ConnectorError(
            f"{source} search failed for {url}: {exc.reason or exc}",
            status=None,
            url=url,
        ) from exc
    except (TimeoutError, OSError) as exc:
        raise ConnectorError(
            f"{source} search failed for {url}: {exc}",
            status=None,
            url=url,
        ) from exc

    try:
        status = _response_status(response)
        if status is not None and status >= 400:
            raise ConnectorError(
                f"{source} search failed with HTTP {status} for {url}",
                status=status,
                url=url,
            )
        data = response.read()
    except ConnectorError:
        raise
    except (TimeoutError, OSError) as exc:
        raise ConnectorError(
            f"{source} search failed for {url}: {exc}",
            status=None,
            url=url,
        ) from exc
    finally:
        close = getattr(response, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass

    if data is None:
        body = b""
    elif isinstance(data, str):
        body = data.encode("utf-8")
    else:
        body = bytes(data)
    return body, status


def _endpoint_url(base_url: str, suffix: str) -> str:
    """Join ``suffix`` (e.g. ``/search``) without duplicating it."""

    base = str(base_url).rstrip("/")
    if base.endswith(suffix):
        return base
    return base + suffix


def _full_text_url(record: Mapping[str, Any]) -> str:
    """First full-text URL from an Europe PMC record, if the API sent one."""

    def _from_value(value: Any) -> str:
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, Mapping):
            url = value.get("url")
            if isinstance(url, str) and url.strip():
                return url.strip()
        if isinstance(value, list):
            for item in value:
                found = _from_value(item)
                if found:
                    return found
        return ""

    full_text_list = record.get("fullTextUrlList")
    if isinstance(full_text_list, Mapping):
        found = _from_value(full_text_list.get("fullTextUrl"))
        if found:
            return found
    return _from_value(record.get("fullTextUrl"))


def _europepmc_record_url(record: Mapping[str, Any]) -> str:
    """Full-text URL if present, else the Europe PMC id URL for the record."""

    url = _full_text_url(record)
    if url:
        return url
    identifier = record.get("id")
    if identifier is not None and str(identifier).strip():
        source = str(
            record.get("source") or ("PMC" if record.get("pmcid") else "MED")
        ).upper()
        return f"https://europepmc.org/article/{source}/{str(identifier).strip()}"
    pmcid = record.get("pmcid")
    if pmcid is not None and str(pmcid).strip():
        pmcid_text = str(pmcid).strip()
        if not pmcid_text.upper().startswith("PMC"):
            pmcid_text = f"PMC{pmcid_text}"
        return f"https://europepmc.org/article/PMC/{pmcid_text}"
    doi = record.get("doi")
    if isinstance(doi, str) and doi.strip():
        return f"https://doi.org/{doi.strip()}"
    url_value = record.get("url")
    if isinstance(url_value, str) and url_value.strip():
        return url_value.strip()
    return ""


class EuropePMCConnector:
    """Search Europe PMC and return abstracts as SourceRecords.

    ``GET {base_url}/search?query=...&format=json&resultType=core&pageSize=...``
    (``resultType=core`` is what makes the API include ``abstractText`` and
    ``fullTextUrlList``, as in the vendored ``contextdesk`` corpus client).
    """

    def __init__(
        self,
        base_url: str = EUROPE_PMC_BASE_URL,
        timeout: float = 30,
    ) -> None:
        self.base_url = str(base_url)
        self.timeout = timeout

    def search(self, query: str, max_results: int = 5) -> list[SourceRecord]:
        limit = int(max_results)
        if limit <= 0 or not str(query).strip():
            return []
        url = _endpoint_url(self.base_url, "/search") + "?" + urlencode(
            {
                "query": str(query),
                "format": "json",
                "resultType": "core",
                "pageSize": limit,
            }
        )
        body, status = _fetch(
            url,
            timeout=self.timeout,
            headers={"User-Agent": _USER_AGENT, "Accept": "application/json"},
            source="Europe PMC",
        )
        try:
            payload = json.loads(body)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ConnectorError(
                f"Europe PMC search returned invalid JSON for {url}: {exc}",
                status=status,
                url=url,
            ) from exc
        if not isinstance(payload, dict):
            raise ConnectorError(
                f"Europe PMC search returned a non-object JSON payload for {url}",
                status=status,
                url=url,
            )
        result_list = payload.get("resultList") or {}
        if not isinstance(result_list, Mapping):
            raise ConnectorError(
                f"Europe PMC search resultList is not an object for {url}",
                status=status,
                url=url,
            )
        raw_records = result_list.get("result") or []
        if not isinstance(raw_records, list):
            raise ConnectorError(
                f"Europe PMC search resultList.result is not a list for {url}",
                status=status,
                url=url,
            )

        records: list[SourceRecord] = []
        for raw in raw_records:
            if not isinstance(raw, Mapping):
                continue
            text = _clean(raw.get("abstractText"))
            if not text:
                continue
            records.append(
                SourceRecord(
                    url=_europepmc_record_url(raw),
                    title=_clean(raw.get("title")),
                    text=text,
                )
            )
        return records[:limit]


def _local_name(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _entry_child_text(entry: ET.Element, name: str) -> str:
    for child in entry:
        if _local_name(child.tag) == name:
            return _clean("".join(child.itertext()))
    return ""


class ArxivConnector:
    """Search arXiv and return abstracts (``<summary>``) as SourceRecords.

    ``GET {base_url}/api/query?search_query=all:<q>&max_results=<n>``,
    parsed as Atom XML with ``xml.etree`` (namespace-agnostic local names).
    """

    def __init__(
        self,
        base_url: str = ARXIV_BASE_URL,
        timeout: float = 30,
    ) -> None:
        self.base_url = str(base_url)
        self.timeout = timeout

    def search(self, query: str, max_results: int = 5) -> list[SourceRecord]:
        limit = int(max_results)
        if limit <= 0 or not str(query).strip():
            return []
        url = _endpoint_url(self.base_url, "/api/query") + "?" + urlencode(
            {
                "search_query": f"all:{query}",
                "max_results": limit,
            }
        )
        body, status = _fetch(
            url,
            timeout=self.timeout,
            headers={
                "User-Agent": _USER_AGENT,
                "Accept": "application/atom+xml, application/xml",
            },
            source="arXiv",
        )
        try:
            root = ET.fromstring(body)
        except ET.ParseError as exc:
            raise ConnectorError(
                f"arXiv search returned invalid Atom XML for {url}: {exc}",
                status=status,
                url=url,
            ) from exc

        records: list[SourceRecord] = []
        for element in root.iter():
            if _local_name(element.tag) != "entry":
                continue
            text = _entry_child_text(element, "summary")
            if not text:
                continue
            records.append(
                SourceRecord(
                    url=_entry_child_text(element, "id"),
                    title=_entry_child_text(element, "title"),
                    text=text,
                )
            )
        return records[:limit]
