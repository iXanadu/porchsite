import {it,expect} from 'vitest';
import Mustache from 'mustache';
import {THEMES} from '../src/themes.gen';
import {sampleView} from '../src/themecheck';
import {render,homeView,entryView} from '../src/theme';
import {structuredViewBlock} from '../src/structured-data';
import {markdownDocument,mdText,inlineText} from '../src/agent-markdown';
import {entryPage} from '../src/site';
import {articleProjection} from '../src/public-projection';
import {reviewedProjection} from '../src/theme-projection';
import sample0 from '../../themes/catalogue-page/sample.json';
import sample1 from '../../themes/event-page/sample.json';
import sample2 from '../../themes/group-page/sample.json';
import sample3 from '../../themes/link-page/sample.json';
import sample4 from '../../themes/listing-page/sample.json';
import sample5 from '../../themes/local-business/sample.json';
import sample6 from '../../themes/menu-page/sample.json';
import sample7 from '../../themes/personal-homepage/sample.json';
import sample8 from '../../themes/playbook/sample.json';
import sample9 from '../../themes/portfolio/sample.json';
import sample10 from '../../themes/product-page/sample.json';
import sample11 from '../../themes/services-page/sample.json';
const samples={'catalogue-page':sample0,'event-page':sample1,'group-page':sample2,'link-page':sample3,'listing-page':sample4,'local-business':sample5,'menu-page':sample6,'personal-homepage':sample7,'playbook':sample8,'portfolio':sample9,'product-page':sample10,'services-page':sample11};

const origin='https://example.com',now=new Date('2026-10-15T15:30:00Z');
const data=(v:any,e:any,projection?:any)=>JSON.parse(structuredViewBlock(v,origin+e.page,projection).slice(35,-9));
for(const [look,sample] of Object.entries(samples))it('af_jsonld_visible_fields renderer provenance '+look,()=>{
 const t=THEMES[look],v=sampleView(t,sample,now);
 v.site.owner_name='Visible owner';
 for(const e of v.entries.filter(e=>!e.external_url)){
  e.cover='/media/'+'a'.repeat(32)+'.jpg';(v.approved_at??={})[e.id]='2026-10-14T12:00:00Z';
  const projection={entryId:e.id,origin},view=entryView(v,e,'fixed',origin);
  const html=render(t,'entry',view,undefined,true,{article:projection});
  expect(html).toBe(render(t,'entry',view));
  expect(html).not.toContain('data-sk-projection');
  const ld=data(v,e,projection);
  expect(ld['@type']).toBe('BlogPosting');expect(ld.headline).toBe(e.title);
  expect(ld).not.toHaveProperty('dateModified');expect(ld).not.toHaveProperty('author');
  if(look==='product-page'||look==='playbook')expect(ld).not.toHaveProperty('datePublished');
  expect(ld.image).toBe(html.includes('src="'+e.cover+'"')?origin+e.cover:undefined);
  const unproved=data(v,e);expect(unproved).not.toHaveProperty('datePublished');expect(unproved).not.toHaveProperty('image');
 }
});
for(const [look,sample] of Object.entries(samples))it('af_markdown_card_items rendered boundaries '+look,()=>{
 const t=THEMES[look],v=sampleView(t,sample,now),view=homeView(v,'fixed',origin);
 const html=render(t,'home',view,undefined,true,{cards:true});
 const md=markdownDocument(html,origin+'/').markdown;
 for(const card of v.cards){
  // Some samples intentionally omit a group from their home page.
  if(!html.includes(card.name.replace(/&/g,'&amp;')))continue;
  const label=mdText(inlineText(card.name));
  expect(md.split('\n').some(line=>line.startsWith('- ['+label+'](<')||line.startsWith('- '+label+':')),look+': '+card.name).toBe(true);
 }
});
it('af_jsonld_visible_fields installed markup cannot grant metadata by coincidence',()=>{
 const t=structuredClone(THEMES['product-page']);
 t.pages.entry=t.pages.entry.replace('<h1>','<p hidden>{{site.owner_name}} {{entry.date_long}}</p><h1>');
 expect(reviewedProjection(t)).toBe(false);
 const v=sampleView(t,sample10,now),e=v.entries.find(e=>!e.external_url)!,projection={entryId:e.id,origin};
 render(t,'entry',entryView(v,e,'fixed',origin),undefined,true,{article:projection});
 const ld=data(v,e,projection);expect(ld).not.toHaveProperty('author');expect(ld).not.toHaveProperty('datePublished');expect(ld).not.toHaveProperty('image');
});
it('af_jsonld_visible_fields script delimiters and hidden precision remain inert',()=>{
 const v=sampleView(THEMES['product-page'],sample10,now),e=v.entries.find(e=>!e.external_url)!;
 e.title='</script><script>bad()</script>&\u2028';e.date='2026-02-31';
 const block=structuredViewBlock(v,origin+e.page,{entryId:e.id,origin,datePublished:true});
 expect(block.match(/<script/g)).toHaveLength(1);expect(block).not.toContain('bad()</script>');
 const ld=JSON.parse(block.slice(35,-9));expect(ld.headline).toBe(e.title);expect(ld).not.toHaveProperty('datePublished');
});

import fixture from '../../spec/fixtures/article-projection.json';
import {projectRenderedCard} from '../src/agent-markdown';
for(const card of fixture.cards)it('af_markdown_card_items shared '+card.name,()=>{
 const container='list' in card&&card.list?'ul':'main';
 const md=markdownDocument('<'+container+'>'+projectRenderedCard(card.html)+'</'+container+'>',origin,false).markdown;
 expect(md.split('\n').filter(line=>line.startsWith('- '))).toEqual([card.line]);
 for(const field of card.extra??[])expect(md).toContain(field);
 for(const field of card.absent??[])expect(md).not.toContain(field);
 expect(md).not.toContain('data-sk-projection');
});


it('af_jsonld_visible_fields fallback footer is not article author evidence',async()=>{
 const v=sampleView(THEMES['product-page'],sample10,now),e=v.entries.find(e=>!e.external_url)!;
 v.site.owner_name='Visible footer owner';
 const response=entryPage(v,e.page,origin,origin)!;
 expect(await response.text()).toContain('Visible footer owner');
 const ld=data(v,e,articleProjection(response));
 expect(ld['@type']).toBe('BlogPosting');expect(ld.headline).toBe(e.title);
 expect(ld).not.toHaveProperty('author');expect(ld).not.toHaveProperty('dateModified');
 expect(ld.datePublished).toBe(e.date);
});

it('article projection reuses parsed templates and keeps uncached renders isolated',()=>{
 const t=THEMES['services-page'],v=sampleView(t,sample11,now),e=v.entries.find(e=>!e.external_url)!;
 const view=entryView(v,e,'fixed',origin),expected=render(t,'entry',view),parse=Mustache.Writer.prototype.parse;
 let misses=0;
 Mustache.Writer.prototype.parse=function(template,tags){
  const key=template+':'+(tags||Mustache.tags).join(':');
  if((this as any).templateCache?.get(key)===undefined)misses++;
  return parse.call(this,template,tags);
 };
 try{
  const warm={entryId:e.id,origin},isolated={entryId:e.id,origin};
  expect(render(t,'entry',view,undefined,true,{article:warm})).toBe(expected);
  expect(misses).toBe(0);
  expect(render(t,'entry',view,undefined,false,{article:isolated})).toBe(expected);
  expect(misses).toBeGreaterThan(0);expect(isolated).toEqual(warm);
 }finally{Mustache.Writer.prototype.parse=parse;}
});
