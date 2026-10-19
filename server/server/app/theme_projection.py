"""Provenance from consumed tokens of reviewed packages, never HTML guesses."""
import re
from server.spec import mustache
from server.spec.jsutil import string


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


class ProjectionWriter(mustache.Writer):
    def __init__(self,escape,target=None,cacheable=True,template_cache=None):
        super().__init__(escape)
        if cacheable and template_cache is not None:
            self._cache=template_cache
        self.target=target
        self.article={}

    def _tokens(self,tokens,context,partials,original):
        out=[]
        for token in tokens:
            symbol=token[0]
            value=None
            if symbol=='#': value=self._section(token,context,partials,original)
            elif symbol=='^': value=self._inverted(token,context,partials,original)
            elif symbol=='>': value=self._partial(token,context,partials)
            elif symbol=='&':
                raw=context.lookup(token[1])
                value=None if raw is None else string(raw)
            elif symbol=='text': value=token[1]
            elif symbol=='name':
                raw=context.lookup(token[1])
                value=None if raw is None else self.escape(string(raw))
                key=token[1].rsplit('.',1)[-1]
                if value and self.target is not None and key in ('summary','date_long','date','cover_src'):
                    source=owner(context,token[1])
                    if source and source[0] is self.target:
                        prefix=original[:token[2]]
                        visible=prefix.rfind('<')<=prefix.rfind('>')
                        if visible and key=='summary': self.article['description']=True
                        if visible and key in ('date_long','date'): self.article['datePublished']=True
                        if key=='cover_src' and re.search(r'<img\b[^>]*\bsrc\s*=\s*["\']$', '<'+prefix.split('<')[-1],re.I): self.article['image']=True
            if value is not None: out.append(value)
        return ''.join(out)
