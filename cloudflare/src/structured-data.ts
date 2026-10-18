/** Inert structured facts from the same visitor projection as the text copy. */
import { markdownDocument } from './agent-markdown';
import { streams } from './theme';
import type {ArticleProjection} from './public-projection';
export function structuredData(html:string,canonical:string):string {
  const doc=markdownDocument(html,canonical),path=new URL(canonical).pathname;
  const collection=/^\/[a-z][a-z0-9-]{0,29}\/(?:tags\/[a-z0-9-]{1,30}\/)?$/.test(path);
  const value:Record<string,string>={'@context':'https://schema.org','@type':collection?'CollectionPage':'WebPage',url:canonical,name:doc.title};
  if(doc.description)value.description=doc.description;
  return JSON.stringify(value).replace(/[<>&\u2028\u2029]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
}
export function structuredBlock(html:string,canonical:string):string {
  return `<script type="application/ld+json">${structuredData(html,canonical)}</script>`;
}

/** Engine facts from approved fields; does not parse HTML or expand bodies. */
export function structuredViewBlock(v:import('./site').SiteView,canonical:string,projection?:ArticleProjection):string {
 const path=new URL(canonical).pathname;
 const entry=v.entries.find(e=>e.page===path&&!e.external_url);
 const match=/^\/([a-z][a-z0-9-]{0,29})\/(?:tags\/([a-z0-9-]{1,30})\/)?$/.exec(path);
 const stream=match?(v.site.streams as Record<string,any>[]).find(s=>(s.path||s.id)===match[1]):undefined;
 const archive=path==='/archive/'&&v.site.archive?.enabled;
 const name=entry?entry.title:archive?v.site.archive.title:stream?`${match?.[2]?'#'+match[2]+' · ':''}${stream.title}`:v.site.title;
 const article=!!entry&&streams(v.site).some(s=>s.id===entry.stream);
 const shown=article&&projection?.entryId===entry.id?projection:undefined;
 const description=entry?(shown?.description?entry.summary:''):archive?'':stream?stream.description:v.site.description;
 const value:Record<string,unknown>={'@context':'https://schema.org','@type':article?'BlogPosting':archive||stream?'CollectionPage':'WebPage',url:canonical,name:String(name??'')};
 if(article)value.headline=String(entry!.title??'');
 if(description)value.description=String(description);
 if(shown&&entry){
  if(shown.author&&typeof v.site.owner_name==='string'&&v.site.owner_name.trim())value.author={'@type':'Person',name:v.site.owner_name};
  if(shown.datePublished&&validArticleDate(entry.date))value.datePublished=entry.date;
  if(shown.dateModified&&shown.dateModified===v.approved_at?.[entry.id]&&validArticleStamp(shown.dateModified))value.dateModified=shown.dateModified;
  if(shown.image&&typeof entry.cover==='string'){
   try{const origin=new URL(shown.origin),image=new URL(entry.cover,origin);if(['http:','https:'].includes(origin.protocol)&&!origin.username&&!origin.password&&['http:','https:'].includes(image.protocol)&&!image.username&&!image.password)value.image=image.href;}catch{/* unavailable image omitted */}
  }
 }
 return `<script type="application/ld+json">${JSON.stringify(value).replace(/[<>&\u2028\u2029]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'))}</script>`;
}

export function validArticleDate(value:unknown):boolean {
 if(typeof value!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(value)||Number(value.slice(0,4))===0)return false;
 const stamp=new Date(value+'T00:00:00.000Z');return !Number.isNaN(stamp.getTime())&&stamp.toISOString().slice(0,10)===value;
}
function validArticleStamp(value:string):boolean {
 return validArticleDate(value)||validArticleDate(value.slice(0,10))&&/^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)$/.test(value)&&!Number.isNaN(Date.parse(value));
}
