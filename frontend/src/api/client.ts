/**
 * The only place that talks to the server: same origin, /api/v1, one request per call.
 * Nothing here repeats a request. A failed read can be repeated by the user; a failed write only
 * after its outcome is known (see useWrite).
 */
import { answersWrite, isRecord, serverError } from "./answers.ts";
import { ApiError, INVALID_RESPONSE, NETWORK_ERROR, type Outcome } from "./errors.ts";
import type { Answer, ExportQuery, ReadOptions, ReadPath, WriteOptions, WritePath, WriteVerb } from "./types.ts";

const READ_TIMEOUT_MS = 30_000;
/** Longer than the server lets a write run, so that a slow answer is not taken for a lost one. */
const WRITE_TIMEOUT_MS = 180_000;

type QueryValue = string | number | boolean | null | undefined | readonly (string | number)[];

/** Lists become repeated parameters (tuner=A&tuner=B). Unset values are left out. */
export function buildUrl(path: string, parts: { path?: unknown; query?: unknown }): string {
  const values = (parts.path ?? {}) as Record<string, string | number>;
  const filled = path.replace(/\{(\w+)\}/g, (_, name: string) => {
    const value = values[name];
    if (value === undefined) throw new Error(`missing path parameter ${name}`);
    return encodeURIComponent(value);
  });
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries((parts.query ?? {}) as Record<string, QueryValue>)) {
    if (value === null || value === undefined) continue;
    for (const one of Array.isArray(value) ? (value as (string | number)[]) : [value as string | number | boolean])
      search.append(name, String(one));
  }
  const query = search.toString();
  return query ? `${filled}?${query}` : filled;
}

/** Only a refusal in the server's own words means that a write changed nothing. Any other failure may have. */
function errorFrom(status: number, body: unknown, write: string | undefined): ApiError {
  const said = serverError(status, body, write);
  const outcome: Outcome = write !== undefined && !said?.refused ? "unknown" : "not_committed";
  return new ApiError(said?.code ?? INVALID_RESPONSE, status, outcome, said?.details ?? {});
}

interface Sent {
  /** Verb and path of the contract; not set for a read. */
  write?: string;
  method: string;
  url: string;
  accept: string;
  body?: Blob | FormData | string;
  signal?: AbortSignal | undefined;
}

/** Give back a successful response. A cancelled read rejects with the reason of its signal, not with an ApiError. */
async function send({ write, method, url, accept, body, signal }: Sent): Promise<Response> {
  const writes = method !== "GET";
  const headers: Record<string, string> = { Accept: accept };
  if (typeof body === "string") headers["Content-Type"] = "application/json";
  else if (body instanceof Blob) headers["Content-Type"] = body.type;
  const timeout = AbortSignal.timeout(writes ? WRITE_TIMEOUT_MS : READ_TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      credentials: "same-origin",
      redirect: "error",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      ...(body === undefined ? {} : { body }),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    // The request may have arrived even though the answer did not.
    throw new ApiError(NETWORK_ERROR, 0, writes ? "unknown" : "not_committed");
  }
  if (response.ok) return response;
  const answer: unknown = await response.json().catch(() => null);
  signal?.throwIfAborted();
  throw errorFrom(response.status, answer, write);
}

/** The JSON of an answer; undefined when it has none or it cannot be read. */
async function content(response: Response, signal?: AbortSignal): Promise<unknown> {
  if (response.status === 204) return undefined;
  try {
    return await response.json();
  } catch (error) {
    if (signal?.aborted) throw error;
    return undefined;
  }
}

export async function read<P extends ReadPath>(path: P, options: ReadOptions<P>): Promise<Answer<P, "get">> {
  const { signal } = options;
  const response = await send({ method: "GET", url: buildUrl(path, options), accept: "application/json", signal });
  const answer = await content(response, signal);
  if (response.status !== 200 || !isRecord(answer) || Object.keys(answer).length === 0) throw new ApiError(INVALID_RESPONSE, response.status, "not_committed");
  return answer as Answer<P, "get">;
}

/**
 * The reference routes of V1.1 touch only lookups and a rebuildable cache, never
 * the collection, so a failure leaves nothing in doubt. Undefined for an answer without content.
 */
export async function reference(method: "GET" | "POST" | "PUT", path: string, body?: unknown, signal?: AbortSignal): Promise<unknown> {
  const response = await send({
    method,
    url: `/api/v1/reference${path}`,
    accept: "application/json",
    signal,
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  const answer = await content(response, signal);
  if (response.status !== 204 && !isRecord(answer)) throw new ApiError(INVALID_RESPONSE, response.status, "not_committed");
  return answer;
}

/** There is no signal on purpose: a write that was sent can only be waited for. */
export async function write<M extends WriteVerb, P extends WritePath<M>>(
  method: M,
  path: P,
  options: WriteOptions<P, M>,
): Promise<Answer<P, M>> {
  const { body } = options as { body?: unknown };
  const encoded = body === undefined || body instanceof Blob || body instanceof FormData ? body : JSON.stringify(body);
  const response = await send({
    write: `${method} ${path}`,
    method: method.toUpperCase(),
    url: buildUrl(path, options),
    accept: "application/json",
    ...(encoded === undefined ? {} : { body: encoded }),
  });
  const answer = await content(response);
  // A success that is not the one of this write says nothing about the data: it has to be read.
  const readable = response.status === 204 ? undefined : (answer ?? null);
  if (!answersWrite(`${method} ${path}`, response.status, readable)) throw new ApiError(INVALID_RESPONSE, response.status, "unknown");
  return answer as Answer<P, M>;
}

export interface Download {
  blob: Blob;
  filename: string;
  headers: Headers;
}

function filenameFrom(disposition: string | null): string {
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition ?? "")?.[1];
  const plain = /filename="?([^";]+)"?/i.exec(disposition ?? "")?.[1];
  try {
    return encoded ? decodeURIComponent(encoded) : (plain ?? "download");
  } catch {
    return plain ?? "download";
  }
}

export async function download(
  ...[path, options = {}]:
    | [path: "/api/v1/exports", options: { query: ExportQuery; signal?: AbortSignal }]
    | [path: "/api/v1/imports/template", options?: { query?: never; signal?: AbortSignal }]
): Promise<Download> {
  const response = await send({ method: "GET", url: buildUrl(path, options), accept: "*/*", signal: options.signal });
  return {
    blob: await response.blob(),
    filename: filenameFrom(response.headers.get("Content-Disposition")),
    headers: response.headers,
  };
}

/** Hand a file that was fetched to the browser to save. */
export function saveFile({ blob, filename }: Pick<Download, "blob" | "filename">): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  // The browser has read the address by the next task; the file itself is kept until it is saved.
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

/** The digest makes the address change with the picture (AMD-09). */
export function coverUrl(id: string, digest: string): string {
  return buildUrl("/api/v1/models/{model_id}/cover", { path: { model_id: id }, query: { v: digest } });
}
