/** Compare real renderer provenance and public copies, including installed fallbacks. */
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {THEMES} from '../src/themes.gen';
import {sampleView} from '../src/themecheck';
import {render,homeView,entryView,archiveView,notFoundView} from '../src/theme';
import {home,entryPage,allArchivePage} from '../src/site';
import {articleProjection} from '../src/public-projection';
import {markdownDocument} from '../src/agent-markdown';
import {structuredViewBlock} from '../src/structured-data';
const root=process.argv[2],origin='https://example.com',now=new Date('2026-10-15T15:30:00Z');
async function main(){
 const out:Record<string,unknown>={};
 for(const [name,t] of Object.entries(THEMES)){
  const sample=JSON.parse(readFileSync(join(root,'themes',name,'sample.json'),'utf8')),v=sampleView(t,sample,now);
  v.site.archive={enabled:true,title:'All entries'};
  const pages:Record<string,unknown>={};
  function page(path:string,kind:string,view:Record<string,any>,e?:Record<string,any>){
   const article=e?{entryId:e.id,origin}:undefined;
   const html=render(t,kind,view,undefined,true,{article});
   const mdhtml=render(t,kind,view,undefined,true,{cards:true});
   pages[path]={html:html.replace('</head>',structuredViewBlock(v,origin+path,article)+'</head>'),markdown:markdownDocument(mdhtml,origin+path).markdown};
  }
  page('/','home',homeView(v,'fixed',origin));
  for(const e of v.entries)if(!e.external_url)page(e.page,'entry',entryView(v,e,'fixed',origin),e);
  for(const s of v.site.streams){
   const path=s.path||s.id,view=archiveView(v,path,'fixed',origin);
   if(view)page('/'+path+'/','archive',view);
   for(const tag of [...new Set(v.entries.filter(e=>e.stream===s.id).flatMap(e=>e.tags??[]))].sort()){
    const view=archiveView(v,path,'fixed',origin,tag);if(view)page('/'+path+'/tags/'+tag+'/','tag',view);
   }
  }
  page('/missing/','not_found',notFoundView(v,'fixed',origin));
  const fallback:Record<string,unknown>={};
  async function plain(path:string,response:Response,md:Response){fallback[path]={html:(await response.text()).replace('</head>',structuredViewBlock(v,origin+path,articleProjection(response))+'</head>'),markdown:markdownDocument(await md.text(),origin+path).markdown};}
  await plain('/',home(v,origin),home(v,origin,true));
  for(const e of v.entries)if(!e.external_url)await plain(e.page,entryPage(v,e.page,origin,origin)!,entryPage(v,e.page,origin,origin)!);
  await plain('/archive/',allArchivePage(v,{sort:'date',stream:'',tag:''},origin),allArchivePage(v,{sort:'date',stream:'',tag:''},origin,true,true));
  out[name]={pages,fallback};
 }
 process.stdout.write(JSON.stringify(out));
}
main().catch(e=>{console.error(e);process.exitCode=1;});
