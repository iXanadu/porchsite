/** Internal renderer provenance. Never a header, stored field or authority grant. */
export type ArticleProjection={entryId:string;origin:string;description?:boolean;author?:boolean;datePublished?:boolean;dateModified?:string;image?:boolean};
const articles=new WeakMap<Response,ArticleProjection>();
export function articleProjection(response:Response):ArticleProjection|undefined {return articles.get(response);}
export function withArticleProjection(response:Response,projection?:ArticleProjection):Response {if(projection)articles.set(response,projection);return response;}
