"""Renderer provenance, visible article facts and mechanical card copies."""
import json
import sys
from pathlib import Path
from datetime import datetime,UTC
from server.app.themes import built_in
from server.app.themecheck import sample_view
from server.app.theme import render
from server.spec.theme import home_view,entry_view,archive_view,not_found_view
from server.app.builtin import home,entry_page,all_archive_page
from server.app.public_projection import article_projection
from server.app.agent_markdown import markdown_document
from server.app.structured_data import structured_view_block
root=Path(sys.argv[1])
origin='https://example.com'
now=datetime(2026,10,15,15,30,tzinfo=UTC)
out={}
for name,t in built_in().items():
    sample=json.loads((root/'themes'/name/'sample.json').read_text())
    v=sample_view(t,sample,now)
    v.site['archive']={'enabled':True,'title':'All entries'}
    pages={}
    def page(path,kind,view,e=None):
        article={'entryId':e['id'],'origin':origin} if e else None
        html=render(t,kind,view,projection={'article':article})
        mdhtml=render(t,kind,view,projection={'cards':True})
        pages[path]={'html':html.replace('</head>',structured_view_block(v,origin+path,article)+'</head>'),'markdown':markdown_document(mdhtml,origin+path)['markdown']}
    page('/','home',home_view(v,'fixed',origin))
    for e in v.entries:
        if not e.get('external_url'): page(e['page'],'entry',entry_view(v,e,'fixed',origin),e)
    for s in v.site['streams']:
        path=s.get('path') or s['id']
        view=archive_view(v,path,'fixed',origin)
        if view: page('/'+path+'/','archive',view)
        for tag in sorted({tag for e in v.entries if e['stream']==s['id'] for tag in e.get('tags',[])}):
            view=archive_view(v,path,'fixed',origin,tag)
            if view: page('/'+path+'/tags/'+tag+'/','tag',view)
    page('/missing/','not_found',not_found_view(v,'fixed',origin))
    fallback={}
    def plain(path,response,md):
        fallback[path]={'html':response.body.decode().replace('</head>',structured_view_block(v,origin+path,article_projection(response))+'</head>'),'markdown':markdown_document(md.body.decode(),origin+path)['markdown']}
    plain('/',home(v,origin),home(v,origin,True))
    for e in v.entries:
        if not e.get('external_url'): plain(e['page'],entry_page(v,e['page'],origin,origin),entry_page(v,e['page'],origin,origin))
    plain('/archive/',all_archive_page(v,{'sort':'date','stream':'','tag':''},origin),all_archive_page(v,{'sort':'date','stream':'','tag':''},origin,True,True))
    out[name]={'pages':pages,'fallback':fallback}
print(json.dumps(out,ensure_ascii=False,separators=(',',':')),end='')
