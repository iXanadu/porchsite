"""Published reader projections only: no staged item or owner route loader."""
import base64
from datetime import UTC, datetime
import hashlib
import json
import re
from urllib.parse import parse_qsl, urlencode, urlsplit
from ada_url import URL
from server.spec import theme as views
from . import site, themes, theme, builtin, check as checker
from .content import validate
from .stream_settings import checked_settings
from server.spec.archive import archive_filter as _archive_filter
from .agent_markdown import markdown_document
from .public_http import markdown_path, page_path
from .read_unicode import read_normalize
from .db import dumps
from .errors import ApiError
from .read_keys import INSTRUCTIONS, restricted


WORD_SPACE = r'[\u0009-\u000d\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+'

def _trim_query(value):
    return re.sub(r'^'+WORD_SPACE+'|'+WORD_SPACE+'$', '', value)

def _archive(pairs):
    try:
        return _archive_filter(pairs)
    except ValueError:
        _invalid('Invalid archive filters.')


def _digest(value):
    return hashlib.sha256(dumps(value).encode()).hexdigest()


def _invalid(message='Invalid published read arguments.'):
    raise ApiError(400, 'invalid', message)


def _missing():
    raise ApiError(404, 'not_found', 'No published page at that address.')


def _valid_text(value):
    return isinstance(value, str) and not any(0xd800 <= ord(c) <= 0xdfff for c in value)


def _normalize(value):
    return value.lower() if value.isascii() else read_normalize(value)


def _origin(principal):
    raw = principal.get('origin')
    if not isinstance(raw, str):
        _invalid('Site origin is unavailable.')
    try:
        url = URL(raw)
        if url.protocol not in ('https:', 'http:') or url.username or url.password or url.pathname != '/' or url.search or url.hash:
            _invalid('Site origin is unavailable.')
        return url.origin
    except ValueError:
        _invalid('Site origin is unavailable.')


def _timestamp(value):
    if not isinstance(value, str):
        _invalid('Invalid since timestamp.')
    match = re.fullmatch(r'([0-9]{4}-[0-9]{2}-[0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]+))?[Zz]', value)
    if not match or int(match[1][:4]) == 0 or int(match[4]) > 60:
        _invalid('Invalid since timestamp.')
    second = '59' if match[4] == '60' else match[4]
    base = match[1]+'T'+match[2]+':'+match[3]+':'+second
    try:
        datetime.fromisoformat(base+'+00:00')
    except ValueError:
        _invalid('Invalid since timestamp.')
    if match[4] == '60' and (match[2] != '23' or match[3] != '59'):
        _invalid('Invalid since timestamp.')
    fraction = (match[5] or '').rstrip('0')
    return match[1]+'T'+match[2]+':'+match[3]+':'+match[4]+('.'+fraction if fraction else '')+'Z'


def _after(value, bound):
    a, b = _timestamp(value), _timestamp(bound)
    if a[:19] != b[:19]:
        return a[:19] > b[:19]
    fa, fb = a[19:-1].removeprefix('.'), b[19:-1].removeprefix('.')
    width = max(len(fa), len(fb))
    return fa.ljust(width, '0') > fb.ljust(width, '0')


def _maximum(values):
    found = ''
    for value in values:
        if value and (not found or _after(value, found)):
            found = value
    return found


def _limit(args):
    value = args.get('limit', 20)
    if type(value) is not int or not 1 <= value <= 50:
        _invalid('Limit must be between 1 and 50.')
    return value


def _filters(args):
    stream, tag = args.get('stream', ''), args.get('tag', '')
    since = _timestamp(args['since']) if 'since' in args else ''
    if not isinstance(stream, str) or ('stream' in args and not re.fullmatch(r'[a-z][a-z0-9-]{0,29}', stream)) or not isinstance(tag, str) or ('tag' in args and not re.fullmatch(r'[a-z0-9-]{1,30}', tag)):
        _invalid('Invalid published page filters.')
    return dict(stream=stream, tag=tag, since=since)


def _path(value):
    if not _valid_text(value) or len(value.encode()) > 2048 or not value.startswith('/') or value.startswith('//') or re.search(r'[\\#\x00-\x20\x7f]', value):
        _invalid('Invalid published page path.')
    pieces = value.split('?')
    raw = pieces[0]
    if len(pieces) > 2 or '%' in raw or ':' in raw or any(s in ('.', '..') for s in raw.split('/')):
        _invalid('Invalid published page path.')
    base = markdown_path(raw) or raw
    query = ''
    if len(pieces) > 1:
        if base != '/archive/':
            _invalid('Invalid archive filters.')
        selected = _archive(parse_qsl(pieces[1], keep_blank_values=True))
        out = []
        if selected['sort'] != 'date':
            out.append(('sort', selected['sort']))
        for name in ('stream', 'tag'):
            if selected[name]:
                out.append((name, selected[name]))
        query = '?'+urlencode(out) if out else ''
    return base, base+query


def _encode(cursor):
    return 'ag2_'+base64.urlsafe_b64encode(dumps(cursor).encode()).decode().rstrip('=')


def _cursor(value=None):
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > 2048 or not re.fullmatch(r'ag2_[A-Za-z0-9_-]+', value):
        _invalid('Invalid cursor.')
    try:
        payload = value[4:]
        cursor = json.loads(base64.urlsafe_b64decode(payload+'='*((4-len(payload)%4)%4)))
        if not isinstance(cursor, dict) or len(cursor) != 5 or type(cursor.get('v')) is not int or cursor['v'] not in (1, 2) or not isinstance(cursor.get('last'), str) or re.search(r'[\\%#?\x00-\x20\x7f]', cursor['last']) or not page_path(cursor['last']) or not all(isinstance(cursor.get(k), str) and re.fullmatch(r'[a-f0-9]{64}', cursor[k]) for k in ('filter', 'corpus', 'principal')):
            _invalid('Invalid cursor.')
        ordered = dict(v=cursor['v'], last=cursor['last'], filter=cursor['filter'], corpus=cursor['corpus'], principal=cursor['principal'])
        if _encode(ordered) != value:
            _invalid('Invalid cursor.')
        return ordered
    except (ValueError, UnicodeError, TypeError, KeyError):
        _invalid('Invalid cursor.')


def _binding(principal):
    return _digest(['published_read', principal.get('readKeyId'), principal.get('ownerEpoch')] if restricted(principal) else ['writer', principal.get('clientId') or '', principal.get('client') or ''])


def _clock():
    return datetime.now(UTC)


async def _snapshot(db, principal):
    origin = _origin(principal)
    v = await site.live_view(db)
    v.now = _clock()
    t = await themes.load(db, str(v.site['theme']))
    installed = await db.fetchval('SELECT installed_at FROM themes WHERE name=$1', str(v.site['theme'])) or ''
    ids = {e['id'] for e in v.entries}
    stamp = _digest([origin, v.site, v.entries, v.cards, v.notes, v.approved_at, v.updated, list(v.hero_size), {k: value for k, value in v.share_cards.items() if k in ids}, t, installed])
    return dict(origin=origin, v=v, t=t, stamp=stamp, at=v.now.timestamp()*1000, by_path={e['page']: e for e in v.entries})


async def _document(s, path):
    v, t, origin = s['v'], s['t'], s['origin']
    base, _ = _path(path)
    if not v.approved_at.get('site') or not page_path(base):
        return None
    release, policy = site.release_of(v), dict(sources=v.site.get('embed_sources'), origin=origin)
    e = s['by_path'].get(base)
    html = None
    if base == '/archive/' and v.site.get('archive', {}).get('enabled'):
        html = builtin.all_archive_page(v, _archive(parse_qsl(urlsplit(path).query, keep_blank_values=True)), origin, bool(t)).body.decode()
    elif base == '/':
        html = theme.render(t, 'home', views.home_view(v, release, origin), policy) if t else builtin.home(v, origin).body.decode()
    elif e and not e.get('external_url'):
        html = theme.render(t, 'entry', views.entry_view(v, e, release, origin), policy) if t else builtin.entry_page(v, base, origin).body.decode()
    elif t:
        match = re.fullmatch(r'/([a-z][a-z0-9-]{0,29})/(?:tags/([a-z0-9-]{1,30})/)?', base)
        if match:
            view = views.archive_view(v, match[1], release, origin, match[2])
            if view:
                html = theme.render(t, 'tag' if match[2] else 'archive', view, policy)
    if html is None:
        return None
    canonical = origin+path
    doc = markdown_document(html, canonical)
    return dict(path=path, canonical_url=canonical, title=doc['title'], markdown=doc['markdown'], tags=list(e['tags']) if e else [], **({'date': str(e['date'])} if e else {}))


async def _unchanged(db, s, principal):
    current = await _snapshot(db, principal)
    return int(_clock().timestamp()//60) == int(s['at']//60000) and current['stamp'] == s['stamp']


_METADATA_SQL = """
    SELECT 'site' AS kind, 'site' AS key, json_build_object(
        'title', l.data::json->'title', 'theme', l.data::json->'theme',
        'streams', l.data::json->'streams', 'entries_title', l.data::json->'entries_title',
        'archive', l.data::json->'archive')::text AS value, l.published_at
    FROM live l WHERE l.item_id='site'
    UNION ALL SELECT 'settings', '', s.settings, ''
    FROM live l JOIN site_stream_settings s ON s.version=l.version AND s.approved=1
    WHERE l.item_id='site'
    UNION ALL SELECT 'look', name, NULL, installed_at FROM themes
    UNION ALL SELECT 'entry', l.slug, json_build_array(l.data::json->'title', l.data::json->'summary',
        l.data::json->'tags', l.data::json->'stream', COALESCE(l.data::json->>'external_url','')!='', l.item_id)::text,
        l.published_at
    FROM live l WHERE l.kind='entry' AND l.data::json->>'status' IS DISTINCT FROM 'draft'
    UNION ALL SELECT 'date', item_id, NULL, published_at FROM live
    WHERE kind='card' AND data::json->>'visibility' IS DISTINCT FROM 'private'
    UNION ALL SELECT 'date', item_id, NULL, published_at FROM (
        SELECT l.item_id, l.published_at FROM live l LEFT JOIN items i ON i.id=l.item_id
        WHERE l.kind='note' ORDER BY (l.data::json->>'date') COLLATE "C" DESC,
            COALESCE(i.created_at,'') COLLATE "C" DESC, l.item_id COLLATE "C" LIMIT 12
    ) notes
"""


async def _metadata(db):
    rows = await db.fetch(_METADATA_SQL)
    site_row = next((row for row in rows if row['kind'] == 'site'), None)
    if site_row is None:
        return '', {}, []
    site_date = site_row['published_at']
    data = {k: v for k, v in json.loads(site_row['value']).items() if v is not None}
    settings = next((row for row in rows if row['kind'] == 'settings'), None)
    if settings:
        try:
            data.update(checked_settings(json.loads(settings['value'])))
        except (ValueError, TypeError):
            raise ApiError(422, 'invalid', 'Stored stream settings do not validate.') from None
    approved = validate('site', data)
    title, look = approved['title'], approved['theme']
    looks = {row['key']: row['published_at'] for row in rows if row['kind'] == 'look'}
    installed = looks.get(look, '')
    archive_look = themes.is_built_in(look) or themes.ALIASES.get(look, look) in looks
    streams = {stream['id']: stream for stream in approved['streams']}
    default_stream = approved['streams'][0]
    dates = [('site', site_date)]
    entries = []
    for row in rows:
        if row['kind'] == 'date':
            dates.append((row['key'], row['published_at']))
        if row['kind'] != 'entry':
            continue
        label, summary, tags, stream_id, external, item_id = json.loads(row['value'])
        dates.append((item_id, row['published_at']))
        stream = streams.get(stream_id, default_stream)
        path = '/' + (stream['path'] or stream['id']) + '/' + str(row['key']) + '/'
        if not page_path(path):
            continue
        tags = tags or []
        entries.append(dict(path=path, title=label or '', changed_at=_maximum([site_date, row['published_at'], installed]),
                            stream=stream['id'], tags=tags, external=external, fields=[label or '', summary or '', *tags, stream['title']]))
    newest = _maximum([*(at for _, at in sorted(dates)), installed])
    pages = {}

    def add(path, label):
        pages[path] = dict(path=path, title=label, changed_at=newest)

    add('/', title)
    if approved['archive']['enabled']:
        add('/archive/', approved['archive']['title'])
    if archive_look:
        for stream in streams.values():
            add('/' + (stream['path'] or stream['id']) + '/', stream['title'])
        for entry in entries:
            stream = streams[entry['stream']]
            for tag in entry['tags']:
                add('/' + (stream['path'] or stream['id']) + '/tags/' + tag + '/', tag)
    return title, pages, sorted(entries, key=lambda entry: entry['path'])


def _match(fields, terms):
    text = _normalize(' '.join(fields))
    if all(term in text for term in terms):
        return next(field for field in fields if any(term in _normalize(field) for term in terms))
    return None


def _corpus_digest(pages, entries):
    return _digest([sorted(pages.items()), [
        [e['path'], e['changed_at'], e['external'], e['stream'], e['fields']] for e in entries
    ]])


def _stale():
    return ApiError(409, 'cursor_stale', 'Published pages changed. Start a new listing.')


async def _slice(db, args, principal, search_query=None):
    limit = _limit(args)
    filters = _filters(args) if search_query is None else None
    cursor = _cursor(args['cursor']) if 'cursor' in args else None
    if 'cursor' in args and args['cursor'] is None:
        _invalid('Invalid cursor.')
    query = ['pages_list', filters] if filters is not None else ['search', search_query]
    filter_digest, principal_digest = _digest(query), _binding(principal)
    if cursor and (cursor['filter'] != filter_digest or cursor['principal'] != principal_digest):
        _invalid('Invalid cursor.')
    if cursor and cursor['v'] == 1:
        raise _stale()
    _origin(principal)
    terms = re.split(WORD_SPACE, search_query) if search_query is not None else None
    for _ in range(1 if cursor else 2):
        title, pages, entries = await _metadata(db)
        generation = _corpus_digest(pages, entries)
        if cursor and cursor['corpus'] != generation:
            raise _stale()
        hits = {}
        if filters is None or not any(filters.values()):
            for path, page in pages.items():
                excerpt = _match([page['title']], terms) if terms else None
                if terms is None or excerpt is not None:
                    hits[path] = (page, excerpt)
        for entry in entries:
            path = entry['path']
            if filters is not None:
                if (entry['external'] or filters['stream'] and entry['stream'] != filters['stream']
                    or filters['tag'] and filters['tag'] not in entry['tags']
                    or filters['since'] and not _after(entry['changed_at'], filters['since'])):
                    continue
                hits[path] = (entry, None)
            else:
                excerpt = _match(entry['fields'], terms)
                if excerpt is None:
                    continue
                if not entry['external']:
                    hits[path] = (entry, excerpt)
                archive = path[:path.index('/', 1)+1]
                for parent in ['/archive/', archive, *(archive+'tags/'+tag+'/' for tag in entry['tags'])]:
                    if parent in pages:
                        hits.setdefault(parent, (pages[parent], excerpt))
        if cursor and cursor['last'] not in hits:
            _invalid('Invalid cursor.')
        paths = sorted(path for path in hits if not cursor or path > cursor['last'])
        selected = [hits[path] for path in paths[:limit]]
        next_cursor = _encode(dict(v=2, last=paths[limit-1], filter=filter_digest, corpus=generation,
                                   principal=principal_digest)) if len(paths) > limit else None
        _, current_pages, current_entries = await _metadata(db)
        if _corpus_digest(current_pages, current_entries) == generation:
            return title, selected, next_cursor
        if cursor:
            raise _stale()
    raise ApiError(409, 'content_changed', 'Published pages changed. Try again.')


def _listed_pages(selected):
    return [{key: page[key] for key in ('path', 'title', 'changed_at')} for page, _ in selected]


async def pages_list(db, args, principal):
    _, selected, next_cursor = await _slice(db, args, principal)
    return dict(pages=_listed_pages(selected), next_cursor=next_cursor)


async def search(db, args, principal):
    value = args.get('query')
    if not _valid_text(value):
        _invalid('Query must contain 1 to 200 Unicode scalar values.')
    trimmed = _trim_query(value)
    query = ' '.join(re.split(WORD_SPACE, _normalize(trimmed)))
    if not query or len(trimmed) > 200:
        _invalid('Query must contain 1 to 200 Unicode scalar values.')
    _, selected, next_cursor = await _slice(db, args, principal, query)
    return dict(results=[dict(path=page['path'], title=page['title'], excerpt=excerpt[:240])
                         for page, excerpt in selected], next_cursor=next_cursor)


async def page_get(db, args, principal):
    _, path = _path(args.get('path'))
    for _ in range(2):
        s = await _snapshot(db, principal)
        doc = await _document(s, path)
        if doc is None:
            _missing()
        if await _unchanged(db, s, principal):
            return {k: doc[k] for k in ('path', 'canonical_url', 'title', 'date', 'tags', 'markdown') if k in doc}
    raise ApiError(409, 'content_changed', 'Published pages changed. Try again.')


async def state(db, args, principal=None):
    if args.get('full') is True or 'ids' in args:
        raise ApiError(403, 'unauthorized', 'Only the published page listing is available.')
    title, selected, next_cursor = await _slice(db, {}, principal or {})
    guide = dict(scope='published_read', tools=['site_state', 'site_check', 'page_get', 'pages_list', 'search'], description=INSTRUCTIONS)
    revision = 'published-read-'+_digest(guide)
    included = (args.get('guide') or {}).get('known_revision') != revision
    return dict(scope='published_read', site={'title': title}, pages=_listed_pages(selected), next_cursor=next_cursor, **({'read_guide': guide} if included else {}), **({'guide': dict(revision=revision, included=included)} if 'guide' in args else {}))


async def check(db, args, origin):
    v = await site.live_view(db)
    text = dumps({'site': v.site, 'entries': v.entries, 'cards': v.cards, 'notes': v.notes})
    names = {r['name'] for r in await db.fetch('SELECT name FROM media') if '/media/'+r['name'] in text}
    return checker.check_site_deep(v, names, await themes.load(db, str(v.site['theme'])), origin) if args.get('deep') else checker.check_site(v, names)
