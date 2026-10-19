"""Article metadata follows actual renderer consumption; cards remain visible-only."""
import json
import re
from copy import deepcopy
from datetime import datetime,UTC
from pathlib import Path
import pytest
from server.app.themes import built_in
from server.app.themecheck import sample_view
from server.app.theme import render
from server.spec.theme import home_view,entry_view
from server.app.structured_data import structured_view_block
from server.app.agent_markdown import markdown_document,md_text,inline_text
from server.app.theme_projection import reviewed_projection

ROOT=Path(__file__).parents[3]
LOOKS=sorted(built_in())
ORIGIN='https://example.com'
NOW=datetime(2026,10,15,15,30,tzinfo=UTC)


def data(v,e,projection=None):
    return json.loads(structured_view_block(v,ORIGIN+e['page'],projection)[35:-9])


@pytest.mark.parametrize('look',LOOKS)
def test_af_jsonld_visible_fields_renderer_provenance(look):
    t=built_in()[look]
    v=sample_view(t,json.loads((ROOT/'themes'/look/'sample.json').read_text()),NOW)
    v.site['owner_name']='Visible owner'
    for e in v.entries:
        if e.get('external_url'): continue
        e['cover']='/media/'+'a'*32+'.jpg'
        v.approved_at[e['id']]='2026-10-14T12:00:00Z'
        projection={'entryId':e['id'],'origin':ORIGIN}
        view=entry_view(v,e,'fixed',ORIGIN)
        html=render(t,'entry',view,projection={'article':projection})
        assert html==render(t,'entry',view)
        assert 'data-sk-projection' not in html
        ld=data(v,e,projection)
        assert ld['@type']=='BlogPosting' and ld['headline']==e['title']
        assert 'dateModified' not in ld and 'author' not in ld
        if look in ('product-page','playbook'): assert 'datePublished' not in ld
        assert ld.get('image')==(ORIGIN+e['cover'] if 'src="'+e['cover']+'"' in html else None)
        unproved=data(v,e)
        assert 'datePublished' not in unproved and 'image' not in unproved


@pytest.mark.parametrize('look',LOOKS)
def test_af_markdown_card_items_rendered_boundaries(look):
    t=built_in()[look]
    v=sample_view(t,json.loads((ROOT/'themes'/look/'sample.json').read_text()),NOW)
    html=render(t,'home',home_view(v,'fixed',ORIGIN),projection={'cards':True})
    md=markdown_document(html,ORIGIN+'/')['markdown']
    for card in v.cards:
        if card['name'].replace('&','&amp;') not in html: continue
        label=md_text(inline_text(card['name']))
        assert any(line.startswith('- ['+label+'](<') or line.startswith('- '+label+':') for line in md.split('\n')),(look,card['name'])


def test_af_jsonld_visible_fields_installed_markup_cannot_grant_metadata():
    t=deepcopy(built_in()['product-page'])
    t['pages']['entry']=t['pages']['entry'].replace('<h1>','<p hidden>{{site.owner_name}} {{entry.date_long}}</p><h1>')
    assert not reviewed_projection(t)
    v=sample_view(t,json.loads((ROOT/'themes/product-page/sample.json').read_text()),NOW)
    e=next(e for e in v.entries if not e.get('external_url'))
    projection={'entryId':e['id'],'origin':ORIGIN}
    render(t,'entry',entry_view(v,e,'fixed',ORIGIN),projection={'article':projection})
    ld=data(v,e,projection)
    assert all(k not in ld for k in ('author','datePublished','image'))


def test_af_jsonld_visible_fields_script_delimiters_and_invalid_date():
    t=built_in()['product-page']
    v=sample_view(t,json.loads((ROOT/'themes/product-page/sample.json').read_text()),NOW)
    e=next(e for e in v.entries if not e.get('external_url'))
    e['title']='</script><script>bad()</script>&\u2028'
    e['date']='2026-02-31'
    block=structured_view_block(v,ORIGIN+e['page'],{'entryId':e['id'],'origin':ORIGIN,'datePublished':True})
    assert len(re.findall('<script',block))==1 and 'bad()</script>' not in block
    ld=json.loads(block[35:-9])
    assert ld['headline']==e['title'] and 'datePublished' not in ld


FIXTURE=json.loads((ROOT/'spec/fixtures/article-projection.json').read_text())


@pytest.mark.parametrize('card',FIXTURE['cards'],ids=lambda c:c['name'])
def test_af_markdown_card_items_shared(card):
    from server.app.agent_markdown import project_rendered_card
    container='ul' if card.get('list') else 'main'
    md=markdown_document('<'+container+'>'+project_rendered_card(card['html'])+'</'+container+'>',ORIGIN,False)['markdown']
    assert [line for line in md.split('\n') if line.startswith('- ')]==[card['line']]
    for field in card.get('extra',[]): assert field in md
    for field in card.get('absent',[]): assert field not in md
    assert 'data-sk-projection' not in md


def test_af_jsonld_visible_fields_fallback_footer_is_not_article_author_evidence():
    from server.app.builtin import entry_page
    from server.app.public_projection import article_projection
    v=sample_view(built_in()['product-page'],json.loads((ROOT/'themes/product-page/sample.json').read_text()),NOW)
    e=next(e for e in v.entries if not e.get('external_url'))
    v.site['owner_name']='Visible footer owner'
    response=entry_page(v,e['page'],ORIGIN,ORIGIN)
    assert 'Visible footer owner' in response.body.decode()
    ld=data(v,e,article_projection(response))
    assert ld['@type']=='BlogPosting' and ld['headline']==e['title']
    assert 'author' not in ld and 'dateModified' not in ld
    assert ld['datePublished']==e['date']


def test_article_projection_reuses_parsed_templates_and_isolates_uncached_render(monkeypatch):
    from server.spec import mustache
    t=built_in()['services-page']
    v=sample_view(t,json.loads((ROOT/'themes/services-page/sample.json').read_text()),NOW)
    e=next(e for e in v.entries if not e.get('external_url'))
    view=entry_view(v,e,'fixed',ORIGIN)
    expected=render(t,'entry',view)
    parse=mustache.parse
    misses=[]
    def counted(template,*args):
        misses.append(template)
        return parse(template,*args)
    monkeypatch.setattr(mustache,'parse',counted)
    warm={'entryId':e['id'],'origin':ORIGIN}
    isolated={'entryId':e['id'],'origin':ORIGIN}
    assert render(t,'entry',view,projection={'article':warm})==expected
    assert not misses
    assert render(t,'entry',view,cacheable=False,projection={'article':isolated})==expected
    assert misses and warm==isolated
