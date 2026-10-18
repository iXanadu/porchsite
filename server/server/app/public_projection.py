"""Request-local renderer provenance; never a header, stored field or authority."""

def markdown_request(req):
    req.scope['_porchsite_markdown_projection']=True
    return req


def projects_cards(req):
    return req.scope.get('_porchsite_markdown_projection') is True


def article_projection(response):
    return getattr(response,'_porchsite_article_projection',None)


def with_article_projection(response,projection=None):
    if projection is not None:
        response._porchsite_article_projection=projection
    return response
