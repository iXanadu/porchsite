"""Request-local renderer provenance; never a header, stored field or authority."""

def article_projection(response):
    return getattr(response,'_porchsite_article_projection',None)


def with_article_projection(response,projection=None):
    if projection is not None:
        response._porchsite_article_projection=projection
    return response
