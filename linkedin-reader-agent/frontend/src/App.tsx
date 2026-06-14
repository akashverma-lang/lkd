import { useEffect, useRef, useState } from "react";
import { getModels, getQuota, streamSearch } from "./api";
import { FilterPanel } from "./components/FilterPanel";
import { ModelSelector } from "./components/ModelSelector";
import { ProgressBar } from "./components/ProgressBar";
import { ResultsList } from "./components/ResultsList";
import { SearchBar } from "./components/SearchBar";
import type {
  ModelInfo,
  Post,
  Quota,
  SearchFilters,
  SearchResult,
} from "./types";

const DEFAULT_FILTERS: SearchFilters = {
  date_posted: "any",
  sort_by: "date",
  content_type: "any",
  max_posts: 20,
  from_scope: "anyone",
};

export default function App() {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [model, setModel] = useState("");
  const [quota, setQuota] = useState<Quota | null>(null);
  const [filters, setFilters] = useState<SearchFilters>(DEFAULT_FILTERS);
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState("");
  const [partialPosts, setPartialPosts] = useState<Post[]>([]);
  const [result, setResult] = useState<SearchResult | null>(null);
  const [error, setError] = useState("");
  const cancelRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    getModels()
      .then((list) => {
        setModels(list);
        if (list.length > 0) setModel(list[0].id);
      })
      .catch(() => setError("Backend not reachable. Is uvicorn running on :8000?"));
    getQuota().then(setQuota).catch(() => undefined);
    return () => cancelRef.current?.();
  }, []);

  const handleSearch = (keyword: string) => {
    if (!keyword.trim() || loading) return;
    cancelRef.current?.();
    setLoading(true);
    setError("");
    setResult(null);
    setPartialPosts([]);
    setStage("starting");

    cancelRef.current = streamSearch(keyword.trim(), model, filters, {
      onProgress: (e) => setStage(e.stage),
      onPartial: (posts) =>
        setPartialPosts((prev) => {
          const seen = new Set(prev.map((p) => p.id));
          return [...prev, ...posts.filter((p) => !seen.has(p.id))];
        }),
      onResult: (r) => {
        setResult(r);
        setQuota(r.quota);
        setLoading(false);
        setStage("");
      },
      onFailure: (message) => {
        setError(message);
        setLoading(false);
        setStage("");
      },
    });
  };

  const posts = result?.posts ?? partialPosts;

  return (
    <div className="app">
      <header>
        <h1>LinkedIn reader</h1>
        <p className="subtitle">
          Read-only search over your own LinkedIn content feed
        </p>
      </header>

      <section className="controls">
        <SearchBar onSearch={handleSearch} disabled={loading} />
        <ModelSelector models={models} value={model} onChange={setModel} />
        <FilterPanel
          filters={filters}
          onChange={setFilters}
          maxCap={quota?.posts_remaining ?? 100}
        />
      </section>

      {quota && (
        <p className="quota">
          Daily quota: {quota.searches_remaining} of {quota.searches_cap} live
          searches and {quota.posts_remaining} of {quota.posts_cap} posts
          remaining today.
        </p>
      )}

      {loading && <ProgressBar stage={stage} />}
      {error && <div className="banner banner-error">{error}</div>}

      {result && (
        <div
          className={`banner ${result.from_cache ? "banner-cache" : "banner-live"}`}
        >
          {result.from_cache
            ? "Served entirely from the local cache — no LinkedIn request was made."
            : result.tier_used === "public"
              ? "Includes fresh results from public web search (no login used)."
              : "Includes fresh results fetched live from LinkedIn."}
        </div>
      )}

      <ResultsList digest={result?.digest ?? null} posts={posts} />
    </div>
  );
}
