"""Inert structured facts from the visitor text projection."""
import json
import re
from urllib.parse import urlsplit
from .agent_markdown import markdown_document


def structured_data(html, canonical):
    doc = markdown_document(html, canonical)
    collection = bool(re.fullmatch(r'/[a-z][a-z0-9-]{0,29}/(?:tags/[a-z0-9-]{1,30}/)?', urlsplit(canonical).path))
    value = {'@context': 'https://schema.org', '@type': 'CollectionPage' if collection else 'WebPage', 'url': canonical, 'name': doc['title']}
    if doc['description']:
        value['description'] = doc['description']
    encoded = json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    return re.sub(r'[<>&\u2028\u2029]', lambda m: '\\u'+format(ord(m[0]), '04x'), encoded)


def structured_block(html, canonical):
    return '<script type="application/ld+json">'+structured_data(html, canonical)+'</script>'


def structured_view_block(v,canonical,projection=None):
    """Engine facts from approved fields, without HTML or body projection."""
    from urllib.parse import urlsplit
    path=urlsplit(canonical).path
    entry=next((e for e in v.entries if e['page']==path and not e.get('external_url')),None)
    match=re.fullmatch(r'/([a-z][a-z0-9-]{0,29})/(?:tags/([a-z0-9-]{1,30})/)?',path)
    stream=next((s for s in v.site['streams'] if (s.get('path') or s['id'])==match[1]),None) if match else None
    archive=path=='/archive/' and v.site.get('archive',{}).get('enabled')
    name=entry['title'] if entry else v.site['archive']['title'] if archive else (('#'+match[2]+' · ') if match[2] else '')+stream['title'] if stream else v.site['title']
    from server.spec.theme import streams
    article=entry is not None and any(s['id']==entry.get('stream') for s in streams(v.site))
    shown=projection if article and projection and projection.get('entryId')==entry['id'] else None
    description=(entry.get('summary') if shown and shown.get('description') else '') if entry else '' if archive else stream.get('description') if stream else v.site.get('description')
    value={'@context':'https://schema.org','@type':'BlogPosting' if article else 'CollectionPage' if archive or stream else 'WebPage','url':canonical,'name':str(name or '')}
    if article:
        value['headline']=str(entry.get('title') or '')
    if description:
        value['description']=str(description)
    if shown and entry:
        owner=v.site.get('owner_name')
        if shown.get('author') and isinstance(owner,str) and owner.strip():
            value['author']={'@type':'Person','name':owner}
        if shown.get('datePublished') and valid_article_date(entry.get('date')):
            value['datePublished']=entry['date']
        modified=shown.get('dateModified')
        if modified and modified==(v.approved_at or {}).get(entry['id']) and valid_article_stamp(modified):
            value['dateModified']=modified
        if shown.get('image') and isinstance(entry.get('cover'),str):
            from ada_url import URL
            try:
                origin=URL(shown['origin'])
                image=URL(entry['cover'],origin.href)
                if origin.protocol in ('http:','https:') and not origin.username and not origin.password and image.protocol in ('http:','https:') and not image.username and not image.password:
                    value['image']=image.href
            except (ValueError, TypeError):
                pass
    text=json.dumps(value,ensure_ascii=False,separators=(',',':'))
    text=re.sub(r'[<>&\u2028\u2029]',lambda m:'\\u'+format(ord(m[0]),'04x'),text)
    return '<script type="application/ld+json">'+text+'</script>'


def valid_article_date(value):
    from datetime import date
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):
        return False
    try:
        return date.fromisoformat(value).isoformat()==value
    except ValueError:
        return False


def valid_article_stamp(value):
    from datetime import datetime
    if valid_article_date(value):
        return True
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)',value):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False
