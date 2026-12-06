/** Public bytes converge through live rendering, prepared copies and response reuse. */
import {env} from 'cloudflare:workers';
import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import type {Env} from '../src/env';
import {handle} from '../src/routes';
import * as content from '../src/content';
import * as approvals from '../src/approvals';
import * as traffic from '../src/agent-traffic';
import * as read from '../src/public-read';
import * as readers from '../src/read-keys';
import {markdownDocument} from '../src/agent-markdown';
const origin='https://site.example',actor='assistant:test',base={...env,SITE_URL:origin} as unknown as Env,db=base.DB;
beforeEach(async()=>{
 vi.restoreAllMocks();traffic.reset(db);
 const cache=new Map<string,Response>(),key=(r:RequestInfo|URL)=>typeof r==='string'?r:r instanceof URL?r.href:r.url;
 vi.spyOn(caches.default,'match').mockImplementation(async r=>cache.get(key(r))?.clone());
 vi.spyOn(caches.default,'put').mockImplementation(async(r,v)=>{cache.set(key(r),v.clone());});
 const tables=await db.prepare("SELECT name FROM sqlite_master WHERE type='table'").all<{name:string}>();
 for(const {name} of tables.results)if(/^[a-z][a-z_]*$/.test(name)&&!name.startsWith('sqlite_')&&!name.startsWith('d1_'))await db.prepare(`DELETE FROM ${name}`).run();
 await db.prepare('INSERT INTO auth_state(id)VALUES(1)').run();
});
afterEach(()=>vi.restoreAllMocks());
async function seed(){
 const site=await content.createItem(db,actor,'site',{title:'Published site',theme:'personal-homepage',sections:['journal','cards'],owner_name:'Approved owner'},undefined);
 const entry=await content.createItem(db,actor,'entry',{title:'Published entry',date:'2026-10-17',summary:'Visible entry summary',body:'Visible body'},undefined);
 const cards=[];for(const [name,visibility] of [['Public card','public'],['Mention card','mention'],['Private canary','private']] as const)cards.push(await content.createItem(db,actor,'card',{name,description:name+' summary',visibility,link:'https://example.com/card',badge:'Restricted badge',subtitle:'Restricted subtitle'},undefined));
 await approvals.publishNow(db,[site,entry,...cards].map(x=>({id:x.id,version:x.version})),'',origin);return {site,entry};
}
it('keeps the home Markdown copy derived from visitor HTML', async () => {
 await seed();
 const html=await handle(new Request(origin+'/'),base);
 const markdown=await handle(new Request(origin+'/index.md'),base);
 expect(html.status).toBe(200);
 expect(markdown.status).toBe(200);
 const visitorCopy=markdownDocument(await html.text(),origin+'/').markdown;
 expect(visitorCopy).toContain('Public card');
 expect(await markdown.text()).toBe(visitorCopy);
});
for(const mode of ['live','copies','responses'])it('af_article_http convergence and private boundary '+mode,async()=>{
 const {site,entry}=await seed(),settings={...base,PUBLIC_ARTIFACTS:mode==='copies'?'1':'',PUBLIC_RESPONSES:mode==='responses'?'1':''};
 const get=(path:string,headers:Record<string,string>={},method='GET')=>handle(new Request(origin+path,{headers,method}),settings);
 const path='/journal/'+entry.slug+'/',first=await get(path),body=await first.text();
 expect(first.status).toBe(200);
 const ld=JSON.parse(/<script type="application\/ld\+json">([^]*?)<\/script>/.exec(body)![1]);
 expect(ld['@type']).toBe('BlogPosting');expect(ld.headline).toBe('Published entry');expect(ld.datePublished).toBe('2026-10-17');
 const draft=await content.updateItem(db,actor,entry.id,entry.version,{title:'Draft title canary'});expect(draft.version).toBe(2);
 await approvals.request(db,actor,[entry.id],'Pending title change');
 const warm=await get(path);expect(await warm.text()).toBe(body);expect([...warm.headers]).toEqual([...first.headers]);
 const head=await get(path,{},'HEAD');expect(await head.text()).toBe('');expect([...head.headers]).toEqual([...first.headers]);
 const unchanged=await get(path,{'If-None-Match':first.headers.get('ETag')!});expect(unchanged.status).toBe(304);expect(await unchanged.text()).toBe('');
 const facts=await read.facts(db),priorRequest=new Request(origin+path),choice=read.choice(priorRequest,facts)!;
 const priorTag=await read.tag(facts,priorRequest,choice,'prior-article-representation');
 const old=await get(path,{'If-None-Match':priorTag!});expect(old.status).toBe(200);expect(await old.text()).toBe(body);
 const direct=await get('/index.md'),md=await direct.text(),selected=await get('/',{Accept:'text/markdown'});
 expect(await selected.text()).toBe(md);expect(selected.headers.get('ETag')).toBe(direct.headers.get('ETag'));
 expect(md).not.toContain('Private canary');
 const hidden=await content.updateItem(db,actor,site.id,site.version,{private:true});await approvals.publishNow(db,[{id:hidden.id,version:hidden.version}],'',origin);
 const denied=await get(path,{'If-None-Match':first.headers.get('ETag')!});expect(denied.status).toBe(404);expect(denied.headers.has('ETag')).toBe(false);const deniedBody=await denied.text();
 expect(deniedBody).not.toContain('Published entry');
 expect(deniedBody).not.toContain('application/ld+json');
 const credential=await readers.create(db,'Article reader');
 const reader=await get(path,{Authorization:'Bearer '+credential.token}),readerBody=await reader.text();
 expect(reader.status).toBe(200);
 expect(readerBody).toContain('Published entry');
 expect(readerBody).not.toContain('Draft title canary');
 expect(readerBody).not.toContain('application/ld+json');
});
