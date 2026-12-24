/** Names for the shapes of the OpenAPI snapshot. src/api/schema.ts is generated: npm run api:generate */
import type { components, paths } from "./schema.ts";

type Schemas = components["schemas"];
export type Item = Schemas["ItemDetail"];
export type ItemList = Schemas["ItemList"];
export type Overview = Schemas["Overview"];
export type Cover = Schemas["Cover"];
export type Country = Schemas["Country"];
export type Brand = Schemas["Brand"];
export type Entry = Schemas["Entry"];

export type ItemQuery = NonNullable<paths["/api/v1/models"]["get"]["parameters"]["query"]>;
export type SortKey = NonNullable<ItemQuery["sort"]>;

type Verb = "get" | "post" | "put" | "patch" | "delete";
type PathsWith<M extends Verb> = {
  [P in keyof paths]: paths[P] extends Record<M, { responses: unknown }> ? P : never;
}[keyof paths];
type Operation<P extends keyof paths, M extends Verb> = paths[P] extends Record<M, infer O> ? O : never;
type Json<R> = R extends { content: { "application/json": infer T } } ? T : undefined;
/** What an operation answers when it succeeds; undefined for 204. */
export type Answer<P extends keyof paths, M extends Verb> =
  Operation<P, M> extends { responses: infer R } ? { [S in keyof R & (200 | 201 | 204)]: Json<R[S]> }[keyof R & (200 | 201 | 204)] : never;
type Path<O> = O extends { parameters: { path: infer T } } ? { path: T } : { path?: never };
type Query<O> = O extends { parameters: { query: infer T } } ? { query: T } : O extends { parameters: { query?: infer T } } ? { query?: T } : { query?: never };
/** An operation that takes something else than JSON takes the bytes themselves, or a form for multipart. */
type Body<O> = O extends { requestBody: { content: infer C } }
  ? C extends { "application/json": infer T }
    ? { body: T }
    : C extends { "multipart/form-data": unknown }
      ? { body: FormData }
      : { body: Blob }
  : { body?: never };

/** Without the files and the picture: those are for download() and coverUrl(). */
export type ReadPath = {
  [P in PathsWith<"get">]: Operation<P, "get"> extends { responses: { 200: { content: { "application/json": infer T } } } }
    ? unknown extends T
      ? never
      : P
    : never;
}[PathsWith<"get">];
/** What `download` accepts. /exports lists page and page_size in OpenAPI but refuses them (API_SPEC). */
export type ExportQuery = Omit<paths["/api/v1/exports"]["get"]["parameters"]["query"] & object, "page" | "page_size"> & {
  page?: never;
  page_size?: never;
};
export type WriteVerb = Exclude<Verb, "get">;
export type WritePath<M extends WriteVerb> = PathsWith<M>;
export type ReadOptions<P extends ReadPath> = Path<Operation<P, "get">> & Query<Operation<P, "get">> & { signal?: AbortSignal };
export type WriteOptions<P extends keyof paths, M extends WriteVerb> = Path<Operation<P, M>> &
  Query<Operation<P, M>> &
  Body<Operation<P, M>>;
export type ItemCreate = Schemas["ItemCreate"];
export type ItemPatch = Schemas["ItemPatch"];
export type NewTargetItem = Schemas["NewTargetItem"];
export type DuplicateCheck = Schemas["DuplicateCheck"];
export type DuplicateReport = Schemas["DuplicateReport"];
export type MergePreview = Schemas["MergePreview"];
export type CustomizePreview = Schemas["CustomizePreviewResult"];
