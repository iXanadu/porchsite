"""Public article responses exclude private and draft fields."""
import json
import re
from dataclasses import replace
import pytest
from server.app import content,approvals,agent_traffic,public_read,read_keys
from server.app.agent_markdown import markdown_document
from .test_agent_map import request
from .conftest import TABLES
ORIGIN='https://site.example'
ACTOR='assistant:test'


@pytest.fixture(autouse=True)
async def clear(db):
    agent_traffic.reset(db)
    await db.execute(f'TRUNCATE {TABLES} RESTART IDENTITY')


async def seed(db):
    site=await content.create_item(db,ACTOR,'site',{'title':'Published site','theme':'personal-homepage','sections':['journal','cards'],'owner_name':'Approved owner'},None)
    entry=await content.create_item(db,ACTOR,'entry',{'title':'Published entry','date':'2026-10-17','summary':'Visible entry summary','body':'Visible body'},None)
    cards=[]
    for name,visibility in [('Public card','public'),('Mention card','mention'),('Private canary','private')]:
        cards.append(await content.create_item(db,ACTOR,'card',{'name':name,'description':name+' summary','visibility':visibility,'link':'https://example.com/card','badge':'Restricted badge','subtitle':'Restricted subtitle'},None))
    await approvals.publish_now(db,[{'id':x['id'],'version':x['version']} for x in [site,entry,*cards]],'',ORIGIN)
    return site,entry


async def test_home_markdown_copy_is_derived_from_visitor_html(db,http,app):
    await seed(db)
    app.settings=replace(app.settings,site_url=ORIGIN)
    html=await http.get('/')
    markdown=await http.get('/index.md')
    assert html.status_code==200 and markdown.status_code==200
    visitor_copy=markdown_document(html.text,ORIGIN+'/')['markdown']
    assert 'Public card' in visitor_copy
    assert markdown.text==visitor_copy


@pytest.mark.parametrize('mode',['live','copies','responses'])
async def test_af_article_http_convergence_and_private_boundary(db,http,app,mode):
    site,entry=await seed(db)
    app.settings=replace(app.settings,site_url=ORIGIN,public_artifacts=mode=='copies',public_responses=mode=='responses')
    async def get(path,**kwargs):
        r=await http.get(path,**kwargs)
        if app._response_store is not None:
            await app._response_store.drain()
        return r
    path='/journal/'+entry['slug']+'/'
    first=await get(path)
    assert first.status_code==200
    ld=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',first.text,re.S)[1])
    assert ld['@type']=='BlogPosting' and ld['headline']=='Published entry' and ld['datePublished']=='2026-10-17'
    draft=await content.update_item(db,ACTOR,entry['id'],entry['version'],{'title':'Draft title canary'})
    assert draft['version']==2
    await approvals.request(db,ACTOR,[entry['id']],'Pending title change')
    warm=await get(path)
    assert warm.content==first.content and warm.headers==first.headers
    head=await http.head(path)
    assert head.content==b'' and head.headers==first.headers
    unchanged=await get(path,headers={'If-None-Match':first.headers['etag']})
    assert unchanged.status_code==304 and unchanged.content==b''
    facts=await public_read.facts(db)
    prior_request=request(path)
    choice=public_read.choice(prior_request,facts)
    prior_tag=public_read.tag(facts,prior_request,choice,'prior-article-representation')
    old=await get(path,headers={'If-None-Match':prior_tag})
    assert old.status_code==200 and old.content==first.content
    direct=await get('/index.md')
    selected=await get('/',headers={'Accept':'text/markdown'})
    assert selected.content==direct.content and selected.headers['etag']==direct.headers['etag']
    md=direct.text
    assert 'Private canary' not in md
    hidden=await content.update_item(db,ACTOR,site['id'],site['version'],{'private':True})
    await approvals.publish_now(db,[{'id':hidden['id'],'version':hidden['version']}],'',ORIGIN)
    denied=await get(path,headers={'If-None-Match':first.headers['etag']})
    assert denied.status_code==404 and 'etag' not in denied.headers and 'Published entry' not in denied.text
    assert 'application/ld+json' not in denied.text
    credential=await read_keys.create(db,'Article reader')
    reader=await get(path,headers={'Authorization':'Bearer '+credential['token']})
    assert reader.status_code==200 and 'Published entry' in reader.text
    assert 'Draft title canary' not in reader.text and 'application/ld+json' not in reader.text
