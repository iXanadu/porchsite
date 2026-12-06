"""Rendering a theme held as data ({manifest, pages, partials, static}), as
the Cloudflare edition holds every theme (cloudflare/src/theme.ts render and
staticFile). The views themselves come from server/spec/theme.py, the
line-by-line port, so pages come out byte for byte the same.
"""

import re
from pathlib import Path
from typing import Any

from server.spec import mustache
from server.spec.blocks import palette_css
from server.spec.embeds import body_markdown, finish_embeds, heading_bodies
from server.spec.jsutil import S, short_date, string, trim, u16slice
from server.spec.site import SiteView
from server.spec.theme import advertise_feed, escape, stream_items, streams
from server.spec.xml import xml

from .db import dumps
from .theme_projection import ProjectionWriter, reviewed_projection

# The site kit's analytics beacon, the same bytes as cloudflare/src/beacon.ts.
BEACON_JS = Path(__file__).with_name("beacon.js").read_text(encoding="utf-8")

Theme = dict[str, Any]
Data = dict[str, Any]

STATIC_TYPES = {"css": "text/css; charset=utf-8", "js": "text/javascript; charset=utf-8"}

_writer = mustache.Writer(escape)


def render(t: Theme, page: str, view: dict[str, Any], policy=None,cacheable=True,projection=None) -> str:
    manifest = t.get("manifest") or {}
    if manifest.get("heading_ids") is True or manifest.get("body_h1_as_h2") is True:
        view = heading_bodies(
            view, manifest.get("heading_ids") is True, manifest.get("body_h1_as_h2") is True
        )
    writer=ProjectionWriter(escape,view.get('entry') if projection and projection.get('article') is not None else None,cacheable,_writer._cache) if projection and projection.get('article') is not None and reviewed_projection(t) else None
    rendered=(writer or (_writer if cacheable else mustache.Writer(escape))).render(t["pages"][page],view,t.get("partials") or {})
    if writer is not None and projection.get('article') is not None:
        projection['article'].update(writer.article)
    return finish_embeds(advertise_feed(rendered, view), (policy or {}).get("sources"),
                         (policy or {}).get("origin", ""), view)


def static_file(t: Theme, file: str, palette: str = "") -> dict[str, Any] | None:
    """A theme's static file: {"body": str, "headers": {...}}, or None. The
    site's palette goes after the theme's stylesheet, so its colours win."""
    # The beacon is the kit's, never a theme's own.
    own = BEACON_JS if file == "a.js" else (t.get("static") or {}).get(file)
    if own is None:
        return None
    body = own + palette_css(t["manifest"].get("palettes"), palette) if file == "site.css" else own
    return {
        "body": body,
        "headers": {
            "Content-Type": STATIC_TYPES.get(file.split(".")[-1], "text/plain; charset=utf-8"),
            "Cache-Control": "public, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    }


_ATOM_ENTITIES = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&#34;", "'": "&#39;"}


def _atom_text(value: Any) -> str:
    return xml(string(value), _ATOM_ENTITIES)


def _atom_id(identifier: str, origin: str) -> str:
    if identifier.startswith("//"):
        return origin.partition(":")[0] + ":" + identifier
    if identifier.startswith("/"):
        return origin + identifier
    if identifier.startswith("#"):
        return origin + "/" + identifier
    return identifier


def feed_content_streams(v: SiteView, path: str | None) -> set[str]:
    if path is not None:
        stream = next((item for item in v.site["streams"] if (item.get("path") or item["id"]) == path), None)
        return {stream["id"]} if stream and stream.get("feed_full_content") else set()
    return {stream["id"] for stream in v.site["streams"] if stream.get("feed_full_content")}


def feed(v: SiteView, stream_path: str | None, origin: str, look=None,
         full_content: set[str] | None = None) -> dict[str, Any] | None:
    stream = next((x for x in streams(v.site) if x["path"] == stream_path), None) if stream_path is not None else None
    if stream_path is not None and not stream:
        return None
    items = ([e for e in v.entries if e["stream"] == stream["id"]] if stream else v.entries)[:20]
    handle = f"@{v.site['handle']}" if v.site.get("handle") else ""
    author = handle or v.site.get("owner_name") or v.site["title"]
    subtitle = ""
    if stream:
        if stream["author"]:
            author = f"{stream['author']} for {handle}" if handle else stream["author"]
        subtitle = stream["feed_subtitle"] or stream["byline"]
        if stream["feed_subtitle"] and stream["author"] and stream["byline"]:
            subtitle = f"{subtitle}, {stream['byline']}."
    full_content = feed_content_streams(v, stream_path) if full_content is None else full_content
    manifest = (look or {}).get("manifest") or {}
    latest, latest_key = "1970-01-01T00:00:00.000Z", ""
    entries = []
    for e in items:
        url = e.get("external_url") or f"{origin}{e['url']}"
        metadata = v.feed_metadata.get(e["id"], {})
        identifier = _atom_id(metadata.get("atom_id") or e.get("external_url") or e["url"], origin)
        at = v.approved_at.get(e["id"]) or f"{e['date']}T12:00:00Z"
        at_key = at[:-1] + ".000Z" if len(at) == 20 else at
        if at_key > latest_key:
            latest, latest_key = at, at_key
        published = metadata.get("published_at") or at
        content = ""
        if not e.get("external_url") and e["stream"] in full_content:
            fragment = body_markdown(e["body"], heading_ids=manifest.get("heading_ids") is True,
                                     body_h1_as_h2=manifest.get("body_h1_as_h2") is True)
            base = _atom_text(origin + e["page"])
            content = f'<content type="html" xml:base="{base}">{_atom_text(finish_embeds(fragment))}</content>\n'
        entries.append(
            f'<entry>\n<title>{_atom_text(e["title"])}</title>\n<link href="{_atom_text(url)}"/>\n'
            f"<id>{_atom_text(identifier)}</id>\n<updated>{_atom_text(at)}</updated>\n"
            f"<published>{_atom_text(published)}</published>\n"
            f"<summary>{_atom_text(e.get('summary'))}</summary>\n{content}</entry>\n"
        )
    title = f"{stream['nav_label']} · {v.site['title']}" if stream else v.site["title"]
    archive = _atom_text(origin + (stream["archive_url"] if stream else "/"))
    self_url = _atom_text(origin + (stream["feed_url"] if stream else "/feed.xml"))
    body = (
        '<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"<title>{_atom_text(title)}</title>\n"
        + (f"<subtitle>{_atom_text(subtitle)}</subtitle>\n" if subtitle else "")
        + f'<link href="{self_url}" rel="self"/>\n<link href="{archive}"/>\n<id>{archive}</id>\n'
        f"<updated>{_atom_text(latest)}</updated>\n"
        f"<author><name>{_atom_text(author)}</name></author>\n{''.join(entries)}</feed>\n"
    )
    return {
        "body": body,
        "headers": {
            "Content-Type": "application/atom+xml; charset=utf-8",
            "Cache-Control": "public, max-age=300",
        },
    }


_STRIP = re.compile(r"[#*_`>\[\]()!-]")
_SPACES = re.compile(f"{S}+")


def search_index(v: SiteView, stream_path: str) -> dict[str, Any] | None:
    """What a stream's search box filters in the browser (the classic format)."""
    stream = next((x for x in streams(v.site) if x["path"] == stream_path), None)
    if not stream:
        return None
    rows = [
        {
            "t": e["title"],
            "s": e.get("summary"),
            "g": e.get("tags") if e.get("tags") is not None else [],
            "u": e["url"],
            "d": short_date(e["date"]),
            "l": (stream["link_label"] or "Read") if e.get("external_url") else "",
            "x": bool(e.get("external_url")),
            "b": u16slice(trim(_SPACES.sub(" ", _STRIP.sub(" ", string(e.get("body"))))), 0, 4000),
        }
        for e in stream_items([e for e in v.entries if e["stream"] == stream["id"]], stream)
    ]
    return {
        "body": dumps(rows),
        "headers": {"Content-Type": "application/json", "Cache-Control": "public, max-age=60"},
    }
