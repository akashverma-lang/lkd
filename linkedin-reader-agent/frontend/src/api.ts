import type {
  ModelInfo,
  Post,
  ProgressEvent,
  Quota,
  SearchFilters,
  SearchResult,
} from "./types";

const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API}${path}`);
  if (!res.ok) throw new Error(`${path} failed: ${res.status}`);
  return res.json() as Promise<T>;
}

export const getModels = () => getJson<ModelInfo[]>("/models");
export const getQuota = () => getJson<Quota>("/quota");

export interface StreamHandlers {
  onProgress: (event: ProgressEvent) => void;
  onPartial: (posts: Post[], source: string) => void;
  onResult: (result: SearchResult) => void;
  onFailure: (message: string) => void;
}

/** Open the SSE search stream. Returns a cancel function. */
export function streamSearch(
  keyword: string,
  model: string,
  filters: SearchFilters,
  handlers: StreamHandlers
): () => void {
  const qs = new URLSearchParams({
    keyword,
    model,
    date_posted: filters.date_posted,
    sort_by: filters.sort_by,
    content_type: filters.content_type,
    max_posts: String(filters.max_posts),
    from_scope: filters.from_scope,
  });
  const source = new EventSource(`${API}/search/stream?${qs}`);

  source.addEventListener("progress", (e) =>
    handlers.onProgress(JSON.parse((e as MessageEvent).data))
  );
  source.addEventListener("partial", (e) => {
    const data = JSON.parse((e as MessageEvent).data);
    handlers.onPartial(data.posts, data.source);
  });
  source.addEventListener("result", (e) => {
    handlers.onResult(JSON.parse((e as MessageEvent).data));
    source.close();
  });
  source.addEventListener("failure", (e) => {
    handlers.onFailure(JSON.parse((e as MessageEvent).data).message);
    source.close();
  });
  source.onerror = () => {
    if (source.readyState === EventSource.CLOSED) return;
    handlers.onFailure("Connection to the backend was lost.");
    source.close();
  };

  return () => source.close();
}
