/** Provenance from tokens consumed by reviewed theme packages, never HTML guesses. */
import Mustache from 'mustache';
import { THEMES } from './themes.gen';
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
export class ProjectionWriter extends Mustache.Writer {
 readonly article:Partial<ArticleProjection>={};
 private frames:string[]=[];
 // Only parsed tokens are shared. Source context and article flags stay per render.
 constructor(private target:Data|undefined,cacheable=true){super();if(cacheable)(this as any).templateCache=Mustache.templateCache;}
 renderTokens(tokens:Token[],context:Mustache.Context,partials:any,originalTemplate:string,config?:any):string {
  this.frames.push(originalTemplate??'');
  try{return super.renderTokens(tokens,context,partials,originalTemplate,config);}
  finally{this.frames.pop();}
 }
 escapedValue(token:Token,context:Mustache.Context,config?:any):string {
  const value=super.escapedValue(token,context,config);
  if(value===undefined||!this.target||!this.frames.length)return value;
  const key=token[1].slice(token[1].lastIndexOf('.')+1);
  if(!['summary','date_long','date','cover_src'].includes(key))return value;
  const source=owner(context,token[1]);if(source?.object!==this.target)return value;
  const template=this.frames[this.frames.length-1],visible=textSlot(template,token[2]);
  if(visible&&source.key==='summary'&&value)this.article.description=true;
  if(visible&&['date_long','date'].includes(source.key)&&value)this.article.datePublished=true;
  if(source.key==='cover_src'&& /<img\b[^>]*\bsrc\s*=\s*["']$/i.test('<'+template.slice(0,token[2]).split('<').at(-1))&&value)this.article.image=true;
  return value;
 }
}
