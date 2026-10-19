"""Provenance from consumed tokens of reviewed packages, never HTML guesses."""
import re
from server.spec import mustache
from server.spec.jsutil import string
from .agent_markdown import project_rendered_card


def reviewed_projection(theme):
    from .themes import built_in
    return any(theme==item for item in built_in().values())


def owner(context,name):
    path=name.split('.')
    while context is not None:
        value=context.view
        if isinstance(value,dict) and path[0] in value:
            for part in path[:-1]:
                value=value.get(part) if isinstance(value,dict) else None
            return (value,path[-1]) if isinstance(value,dict) else None
        context=context.parent
    return None


def role(value):
    if not isinstance(value,dict):
        return None
    if 'status_tone' in value and 'description' in value:
        return 'card'
    if 'cover_src' in value and 'title' in value and 'external' in value:
        return 'entry'
    return None


class ProjectionWriter(mustache.Writer):
    def __init__(self,escape,target=None,cards=False,cacheable=True,template_cache=None):
        super().__init__(escape)
        if cacheable and template_cache is not None:
            self._cache=template_cache
        self.target=target
        self.cards=cards
        self.article={}
        self.active=set()
        self.frames=[]

    def _tokens(self,tokens,context,partials,original):
        value=context.view
        capture=self.cards and role(value) and value is not self.target and id(value) not in self.active
        if capture:
            self.active.add(id(value))
        frame={'body':False}
        self.frames.append(frame)
        try:
            out=[]
            for token in tokens:
                if self.cards and token[0]=='&' and token[1].split('.')[-1]=='body_html':
                    frame['body']=True
                # Keep a single dispatch loop, including recursive sections/partials.
                symbol=token[0]
                if symbol!='name':
                    piece=None
                    if symbol=='#':
                        piece=self._section(token,context,partials,original)
                    elif symbol=='^':
                        piece=self._inverted(token,context,partials,original)
                    elif symbol=='>':
                        piece=self._partial(token,context,partials)
                    elif symbol=='&':
                        raw=context.lookup(token[1])
                        piece=None if raw is None else string(raw)
                    elif symbol=='text':
                        piece=token[1]
                    if piece is not None:
                        out.append(piece)
                    continue
                raw=context.lookup(token[1])
                rendered='' if raw is None else self.escape(string(raw))
                key=token[1].rsplit('.',1)[-1]
                eligible=(self.target is not None and key in ('summary','date_long','date','cover_src')) or (self.cards and key in ('name','description','title','summary'))
                source=owner(context,token[1]) if eligible else None
                if source:
                    obj,key=source
                    prefix=original[:token[2]]
                    visible=prefix.rfind('<')<=prefix.rfind('>')
                    if obj is self.target:
                        if visible and key=='summary' and rendered:
                            self.article['description']=True
                        if visible and key in ('date_long','date') and rendered:
                            self.article['datePublished']=True
                        if key=='cover_src' and re.search(r'<img\b[^>]*\bsrc\s*=\s*["\']$', '<'+prefix.split('<')[-1],re.I) and rendered:
                            self.article['image']=True
                    if self.cards and visible and id(obj) in self.active:
                        kind=role(obj)
                        field=('title' if key=='name' else 'summary' if key=='description' else '') if kind=='card' else ('title' if key=='title' else 'summary' if key=='summary' else '') if kind=='entry' else ''
                        if field:
                            rendered=f'<span data-sk-projection="{field}">{rendered}</span>'
                out.append(rendered)
            result=''.join(out)
            return project_rendered_card(result) if capture and not frame['body'] else result
        finally:
            self.frames.pop()
            if frame['body'] and self.frames:
                self.frames[-1]['body']=True
            if capture:
                self.active.remove(id(value))
