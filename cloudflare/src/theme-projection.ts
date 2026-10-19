/** Provenance from tokens consumed by reviewed theme packages, never HTML guesses. */
import Mustache from 'mustache';
import { THEMES } from './themes.gen';
import { projectRenderedCard } from './agent-markdown';
import type { Theme } from './themes';
import type { ArticleProjection } from './public-projection';
const same=(a:unknown,b:unknown):boolean=>{
 if(a===b)return true;
 if(!a||!b||typeof a!=='object'||typeof b!=='object')return false;
 const aa=a as Record<string,unknown>,bb=b as Record<string,unknown>,keys=Object.keys(aa);
 return keys.length===Object.keys(bb).length&&keys.every(k=>Object.hasOwn(bb,k)&&same(aa[k],bb[k]));
};
export function reviewedProjection(t:Theme):boolean {
 return Object.values(THEMES).some(b=>same(t,b));
}
type Data=Record<string,any>;
type Token=any[];
function owner(context:Mustache.Context,name:string):{object:Data;key:string}|undefined {
 const path=name.split('.');
 for(let c:Mustache.Context|undefined=context;c;c=c.parent){
  if(!c.view||typeof c.view!=='object'||!Object.hasOwn(c.view,path[0]))continue;
  let object=c.view;for(const part of path.slice(0,-1))object=object?.[part];
  if(object&&typeof object==='object')return {object,key:path[path.length-1]};return;
 }
}
function textSlot(template:string,at:number):boolean {const prefix=template.slice(0,at);return prefix.lastIndexOf('<')<=prefix.lastIndexOf('>');}
function role(value:unknown):'card'|'entry'|undefined {
 if(!value||typeof value!=='object')return;
 if(Object.hasOwn(value,'status_tone')&&Object.hasOwn(value,'description'))return 'card';
 if(Object.hasOwn(value,'cover_src')&&Object.hasOwn(value,'title')&&Object.hasOwn(value,'external'))return 'entry';
}
export class ProjectionWriter extends Mustache.Writer {
 readonly article:Partial<ArticleProjection>={};
 private active=new Set<object>();
 private frames:{source:string;body:boolean}[]=[];
 // Share startup's parsed templates, never request-specific provenance.
 constructor(private target:Data|undefined,private cards:boolean,cacheable=true){super();if(cacheable)(this as any).templateCache=Mustache.templateCache;}
 renderTokens(tokens:Token[],context:Mustache.Context,partials:any,originalTemplate:string,config?:any):string {
  const value=context.view,capture=this.cards&&role(value)&&value!==this.target&&!this.active.has(value);
  if(capture)this.active.add(value);
  const frame={source:originalTemplate??'',body:false};this.frames.push(frame);
  try{
   let result=super.renderTokens(tokens,context,partials,originalTemplate,config);
   if(capture&&!frame.body)result=projectRenderedCard(result);
   return result;
  }finally{
   this.frames.pop();if(frame.body&&this.frames.length)this.frames[this.frames.length-1].body=true;
   if(capture)this.active.delete(value);
  }
 }
 unescapedValue(token:Token,context:Mustache.Context):string {
  if(this.cards&&token[1].split('.').at(-1)==='body_html'&&this.frames.length)this.frames[this.frames.length-1].body=true;
  return super.unescapedValue(token,context);
 }
 escapedValue(token:Token,context:Mustache.Context,config?:any):string {
  const value=super.escapedValue(token,context,config),frame=this.frames[this.frames.length-1];
  if(!frame||value===undefined)return value;
  // Only consumed fields that can supply provenance need a second context lookup.
  const key=token[1].slice(token[1].lastIndexOf('.')+1);
  if(!((this.target&&['summary','date_long','date','cover_src'].includes(key))||(this.cards&&['name','description','title','summary'].includes(key))))return value;
  const source=owner(context,token[1]);if(!source)return value;
  const visible=textSlot(frame.source,token[2]);
  if(source.object===this.target){
   if(visible&&source.key==='summary'&&value)this.article.description=true;
   if(visible&&['date_long','date'].includes(source.key)&&value)this.article.datePublished=true;
   if(source.key==='cover_src'&& /<img\b[^>]*\bsrc\s*=\s*["']$/i.test('<'+frame.source.slice(0,token[2]).split('<').at(-1))&&value)this.article.image=true;
  }
  if(this.cards&&visible&&this.active.has(source.object)){
   const kind=role(source.object),field=kind==='card'?(source.key==='name'?'title':source.key==='description'?'summary':''):kind==='entry'?(source.key==='title'?'title':source.key==='summary'?'summary':''):'';
   if(field)return `<span data-sk-projection="${field}">${value}</span>`;
  }
  return value;
 }
}
