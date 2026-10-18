/** Mechanical text projection of visitor HTML. No fetching or agent directions. */
import { decodeHTML, decodeHTMLAttribute } from 'entities';
type Node = { tag:string; attrs:Record<string,string>; children:Node[]; text:string; ranges?:[number,number][] };
const VOID = new Set('area base br col embed hr img input link meta param source track wbr'.split(' '));
const OMIT = new Set('script style nav form button input select textarea svg canvas iframe object template noscript'.split(' '));
const trim = (s:string) => s.replace(/^[ \t\r\n\f]+|[ \t\r\n\f]+$/g,'');
export const inlineText = (s:string) => trim(s.replace(/[ \t\r\n\f]+/g,' '));
// Escape syntax, not ordinary prose punctuation (including domain dots).
const BLOCK = new Set('p div dl dt dd section article aside figure figcaption header footer summary tr h1 h2 h3 h4 h5 h6 pre ul ol blockquote table hr'.split(' '));
const blockText=(s:string,protectedRanges:[number,number][]=[])=>{
 // Generated code may contain line breaks; its contents are never prose.
 const ranges=[...protectedRanges,...[...s.matchAll(/\\[\s\S]|(`+)[\s\S]*?\1/g)].filter(m=>m[1]).map(m=>[m.index!,m.index!+m[0].length])];
 const protectedAt=(at:number)=>ranges.some(([a,b])=>at>=a&&at<b);
 return s.replace(/^( {0,3})(?:(#{1,6}(?= |$)|[-+](?= |$)|(?:- *){3,}$|=+ *$)|(\d{1,9})([.)])(?= |$))/gm,(m,space,mark,number,punct,at)=>protectedAt(at)?m:space+(number?number+'\\'+punct:'\\'+mark));
};
export const mdText = (s:string) => s.replace(/[\\`*\[\]|]|_+/g,(m,at)=>m[0]==='_'&&/[A-Za-z0-9]/.test(s[at-1]??'')&&/[A-Za-z0-9]/.test(s[at+m.length]??'')?m:m.replace(/./g,'\\$&')).replace(/~{2,}/g,m=>m.replace(/~/g,'\\~')).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

function hidden(n:Node):boolean {
  return OMIT.has(n.tag) || Object.hasOwn(n.attrs,'hidden') || n.attrs['aria-hidden']==='true' ||
    /(?:^|\s)sk-owner-link(?:\s|$)/.test(n.attrs.class??'') || /(?:display\s*:\s*none|visibility\s*:\s*hidden)/i.test(n.attrs.style??'');
}
export function parseDocument(html:string):Node {
  const root:Node={tag:'root',attrs:{},children:[],text:''}, stack=[root];
  const tokens=html.match(/<!--[\s\S]*?-->|<![^>]*>|<\/?[a-zA-Z][^>"']*(?:(?:"[^"]*"|'[^']*')[^>"']*)*>|[^<]+|</g)??[];
  for(const token of tokens) {
    if(token.startsWith('<!--')||token.startsWith('<!'))continue;
    const top=stack[stack.length-1].tag;
    if(['script','style','textarea'].includes(top)&&!new RegExp('^</'+top+'\\s*>$','i').test(token))continue;
    const end=/^<\/([a-zA-Z][\w:-]*)[^>]*>$/.exec(token);
    if(end){const tag=end[1].toLowerCase();for(let i=stack.length-1;i>0;i--)if(stack[i].tag===tag){stack.length=i;break;}continue;}
    const start=/^<([a-zA-Z][\w:-]*)([\s\S]*?)\/?\s*>$/.exec(token);
    if(start){const n:Node={tag:start[1].toLowerCase(),attrs:Object.create(null),children:[],text:''};
      for(const m of start[2].matchAll(/([^\s=<>/]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g))
        if(!Object.hasOwn(n.attrs,m[1].toLowerCase()))n.attrs[m[1].toLowerCase()]=decodeHTMLAttribute(m[2]??m[3]??m[4]??'');
      stack[stack.length-1].children.push(n);if(!VOID.has(n.tag)&&!token.endsWith('/>'))stack.push(n);
    }else stack[stack.length-1].children.push({tag:'',attrs:{},children:[],text:decodeHTML(token)});
  }
  return root;
}
function find(n:Node,tag:string, visible=true):Node|undefined {
  if(visible&&hidden(n))return;
  if(n.tag===tag)return n;
  for(const child of n.children){const found=find(child,tag,visible);if(found)return found;}
}
function children(n:Node,render:(child:Node)=>string,markdown=false):string {
  let result='',previous:Node|undefined;const protectedRanges:[number,number][]=[];
  // Direct text distinguishes mixed prose from an element-only label group.
  const group=!n.children.some(c=>!c.tag&&!!inlineText(c.text));
  for(const child of n.children) {
    const value=render(child);if(!value)continue;
    if(group&&previous?.tag&&child.tag&&/[^ \t\r\n\f]$/.test(result)&&/^[^ \t\r\n\f]/.test(value))result+=' ';
    if(markdown&&((result.endsWith('!')&&value.startsWith('['))||(result.endsWith('~')&&value.startsWith('~')))){
      let slashes=0;for(let i=result.length-2;i>=0&&result[i]==='\\';i--)slashes++;
      if(slashes%2===0)result=result.slice(0,-1)+'\\'+result.slice(-1);
    }
    const start=result.length;result+=value;
    if(markdown&&(BLOCK.has(child.tag)||['main','body','root','li','code'].includes(child.tag)))protectedRanges.push([start,result.length]);
    else if(markdown&&!['a','strong','b','em','i'].includes(child.tag))for(const [a,b] of child.ranges??[])protectedRanges.push([start+a,start+b]);
    previous=child;
  }
  if(markdown)n.ranges=protectedRanges;
  return markdown&&(BLOCK.has(n.tag)||['main','body','root','li'].includes(n.tag))?blockText(result,protectedRanges):result;
}
function text(n:Node):string {return hidden(n)?'':n.text+children(n,text);}
export function agentURL(value:string,base:string):string {
  try{const u=new URL(value,base);if(!['https:','http:','mailto:','tel:'].includes(u.protocol)||u.username||u.password)return '';return u.href.replace(/[<>()]/g,c=>`%${c.charCodeAt(0).toString(16).toUpperCase()}`);}catch{return '';}
}
// Only rectangular visible tables with an explicit header have a pipe form.
function tableInline(n:Node):boolean {
  return hidden(n)||(!['table','pre','p','div','ul','ol','li','blockquote','section','article','h1','h2','h3','h4','h5','h6'].includes(n.tag)&&n.children.every(tableInline));
}
function tableRows(n:Node):Node[][]|null {
  const rows:Node[][]=[];
  if(n.children.filter(c=>c.tag==='caption'&&!hidden(c)).length>1)return null;
  for(const child of n.children) {
    if(hidden(child))continue;
    if(!['tr','thead','tbody','tfoot','caption'].includes(child.tag)&&(child.tag||inlineText(text(child))))return null;
    if(['thead','tbody','tfoot'].includes(child.tag)&&child.children.some(c=>!hidden(c)&&c.tag!=='tr'&&(c.tag||inlineText(text(c)))))return null;
    const candidates=child.tag==='tr'?[child]:['thead','tbody','tfoot'].includes(child.tag)?child.children.filter(c=>c.tag==='tr'&&!hidden(c)):[];
    for(const row of candidates) {
      if(row.children.some(c=>!hidden(c)&&!['th','td'].includes(c.tag)&&(c.tag||inlineText(text(c)))))return null;
      const cells=row.children.filter(c=>['th','td'].includes(c.tag)&&!hidden(c));
      if(cells.some(c=>(c.attrs.colspan??'1')!=='1'||(c.attrs.rowspan??'1')!=='1'||!c.children.every(tableInline)))return null;
      rows.push(cells);
    }
  }
  if(!rows.length||!rows[0].length||rows[0].length>64||rows.length*rows[0].length>4096||rows[0].some(c=>c.tag!=='th')||rows.some(r=>r.length!==rows[0].length))return null;
  return rows;
}
const codeSpan=(content:string,table=false)=>{const ticks='`'.repeat(Math.max(1,...[...content.matchAll(/`+/g)].map(m=>m[0].length+1)));return table&&/^ +$/.test(content)?ticks+content+ticks:`${ticks} ${content} ${ticks}`;};


/** Search sees the same visible document, never markup, URLs or owner controls. */
export function visibleDocumentText(html:string):string {
  const tree=parseDocument(html),body=find(tree,'body')??tree,main=find(body,'main')??body;
  const blocks=new Set('address article aside blockquote br caption dd div dl dt figcaption figure footer h1 h2 h3 h4 h5 h6 header hr li main ol p pre section table td th tr ul'.split(' '));
  const read=(n:Node):string=>{if(hidden(n))return '';if(n.tag==='img')return inlineText(n.attrs.alt??'');const value=n.text+children(n,read);return blocks.has(n.tag)?' '+value+' ':value;};
  const footer=find(body,'footer');return inlineText(read(main)+(footer&&!find(main,'footer')?' '+read(footer):''));
}
export function markdownDocument(html:string,canonical:string,identity=true):{title:string;description:string;markdown:string} {
  const tree=parseDocument(html),body=find(tree,'body')??tree,main=find(body,'main')??body;
  const titleNode=find(main,'h1'), title=inlineText(text(titleNode??find(tree,'title',false)??{tag:'',attrs:{},children:[],text:''}));
  let description='';
  const meta=(n:Node)=>{if(n.tag==='meta'&&n.attrs.name?.toLowerCase()==='description')description=inlineText(n.attrs.content??'');n.children.forEach(meta);};meta(tree);
  if(description&&!inlineText(text(body)).includes(description))description='';
  function render(n:Node,depth=0,inTable=false):string {
    if(depth>128||hidden(n)||n===titleNode)return '';
    if(!n.tag)return mdText(n.text.replace(/[ \t\r\n\f]+/g,' '));
    const inner=()=>children(n,c=>render(c,depth+1,inTable),true);
    if(n.tag==='head'||(main===body&&n.tag==='header'))return '';
    if(n.tag==='pre'){const content=text(n).replace(/\r\n?/g,'\n').replace(/\n$/,'');const ticks='`'.repeat(Math.max(3,...[...content.matchAll(/`+/g)].map(m=>m[0].length+1)));const lang=/(?:^|\s)language-([a-zA-Z0-9_+-]{1,32})(?:\s|$)/.exec(find(n,'code')?.attrs.class??'')?.[1]??'';return `\n\n${ticks}${lang}\n${content}\n${ticks}\n\n`;}
    if(n.tag==='code'){const content=text(n);return inTable?content.replace(/\r\n?|\n/g,' ').split('|').map(c=>c?codeSpan(c,true):'').join('\\|'):codeSpan(content);}
    if(n.tag==='img'){let url=agentURL(n.attrs.src??'',canonical);if(inTable)url=url.replace(/\|/g,'%7C');return url?`![${mdText(inlineText(n.attrs.alt??''))}](<${url}>)`:'';}
    if(n.tag==='a'){const label=trim(inner())||mdText(inlineText(n.attrs['aria-label']??''));let url=agentURL(n.attrs.href??'',canonical);if(inTable)url=url.replace(/\|/g,'%7C');return url?`[${label||mdText(url)}](<${url}>)`:label;}
    if(n.tag==='br')return '\n';
    if(n.tag==='hr')return '\n\n---\n\n';
    if(/^h[1-6]$/.test(n.tag))return `\n\n${'#'.repeat(Number(n.tag[1]))} ${trim(inner())}\n\n`;
    if(['strong','b','em','i'].includes(n.tag)){const value=inner(),mark=['strong','b'].includes(n.tag)?'**':'*';return value?mark+value+mark:'';}
    if(n.tag==='blockquote')return '\n\n'+trim(inner()).split('\n').map(line=>'> '+line).join('\n')+'\n\n';
    if(['ul','ol'].includes(n.tag))return '\n\n'+n.children.filter(c=>c.tag==='li'&&!hidden(c)).map((c,i)=>`${n.tag==='ol'?`${i+1}.`:'-'} ${trim(render(c,depth+1,inTable)).replace(/\n/g,'\n  ')}`).join('\n')+'\n\n';
    if(n.tag==='table') {
      const rows=tableRows(n);
      if(rows) {
        const cell=(c:Node)=>trim(children(c,x=>render(x,depth+2,true),true).replace(/[\r\n\f]+/g,' '));
        const row=(cells:Node[])=>'| '+cells.map(cell).join(' | ')+' |';
        const rules=rows[0].map(c=>({left:':---',center:':---:',right:'---:'}[c.attrs.align]??'---'));
        const caption=n.children.find(c=>c.tag==='caption'&&!hidden(c));
        return '\n\n'+(caption?trim(render(caption,depth+1))+'\n\n':'')+row(rows[0])+'\n| '+rules.join(' | ')+' |'+rows.slice(1).map(r=>'\n'+row(r)).join('')+'\n\n';
      }
    }
    const value=inner();
    return ['p','div','dl','dt','dd','section','article','aside','figure','figcaption','header','footer','summary','tr'].includes(n.tag)?`\n\n${trim(value)}\n\n`:n.tag==='td'||n.tag==='th'?value+' | ':value;
  }
  const footer=find(body,'footer'), extra=footer&&!find(main,'footer')?render(footer):'';
  const content=trim((description&&!inlineText(text(main)).includes(description)?blockText(mdText(description))+'\n\n':'')+render(main)+extra).replace(/[ \t]+\n/g,'\n').replace(/\n{3,}/g,'\n\n');
  return {title,description,markdown:(title?'# '+mdText(title)+'\n\n':'')+(identity?'<'+agentURL(canonical,canonical)+'>\n\n':'')+content+'\n'};
}

/** Only renderer-owned fragments with token-owned markers reach this call. */
export function projectRenderedCard(html:string):string {
 const root=parseDocument(html),titles:Node[]=[],summaries:Node[]=[],links:Node[]=[];
 const walk=(n:Node)=>{if(hidden(n))return;if(n.attrs['data-sk-projection']==='title')titles.push(n);if(n.attrs['data-sk-projection']==='summary')summaries.push(n);if(n.tag==='a'&&n.attrs.href)links.push(n);n.children.forEach(walk);};walk(root);
 if(titles.length!==1||summaries.length>1)return html;
 const title=titles[0],summary=summaries[0],contains=(n:Node,target:Node):boolean=>n===target||n.children.some(c=>contains(c,target));
 const titleLink=links.find(n=>contains(n,title)),href=titleLink?.attrs.href??([...new Set(links.map(n=>n.attrs.href))].length===1?links[0]?.attrs.href:undefined);
 const escape=(s:string)=>s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&#34;',"'":'&#39;'}[c]!));
 const serialize=(n:Node,omit=false):string=>{
  if(hidden(n)||omit&&(n===title||n===summary))return '';
  if(!n.tag)return escape(n.text);
  if(n.tag==='img')return `<img src="${escape(n.attrs.src??'')}" alt="${escape(n.attrs.alt??'')}">`;
  const inner=n.children.map(c=>serialize(c,omit)).join('');
  if(n.tag==='a'&&n.attrs.href&&n.attrs.href!==href)return `<a href="${escape(n.attrs.href)}">${inner}</a>`;
  if(['root','a','ul','ol','li'].includes(n.tag))return inner+' ';
  if(n.tag==='br')return '<br>';
  const tag=/^h[1-6]$/.test(n.tag)?'span':n.tag;return `<${tag}>${inner}</${tag}>`;
 };
 const label=escape(inlineText(text(title))),lead=href?`<a href="${escape(href)}">${label}</a>`:label;
 const description=summary?': '+escape(inlineText(text(summary))):'';
 const item=`<li>${lead}${description}<div>${serialize(root,true)}</div></li>`;
 return root.children.filter(n=>n.tag||inlineText(n.text)).every(n=>n.tag==='li')?item:`<ul>${item}</ul>`;
}
