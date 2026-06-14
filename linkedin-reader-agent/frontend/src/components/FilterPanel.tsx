import type { SearchFilters } from "../types";

interface Props {
  filters: SearchFilters;
  onChange: (filters: SearchFilters) => void;
  maxCap: number;
}

export function FilterPanel({ filters, onChange, maxCap }: Props) {
  const set = <K extends keyof SearchFilters>(key: K, value: SearchFilters[K]) =>
    onChange({ ...filters, [key]: value });

  const sliderMax = Math.max(1, Math.min(100, maxCap));

  return (
    <div className="filter-panel">
      <label>
        <span className="label">Date posted</span>
        <select
          value={filters.date_posted}
          onChange={(e) =>
            set("date_posted", e.target.value as SearchFilters["date_posted"])
          }
        >
          <option value="past-24h">Past 24 hours</option>
          <option value="past-week">Past week</option>
          <option value="past-month">Past month</option>
          <option value="any">Any time</option>
        </select>
      </label>

      <div className="sort-toggle" role="group" aria-label="Sort by">
        <span className="label">Sort by</span>
        <button
          type="button"
          className={filters.sort_by === "date" ? "active" : ""}
          onClick={() => set("sort_by", "date")}
        >
          Latest
        </button>
        <button
          type="button"
          className={filters.sort_by === "relevance" ? "active" : ""}
          onClick={() => set("sort_by", "relevance")}
        >
          Top
        </button>
      </div>

      <label>
        <span className="label">Content type</span>
        <select
          value={filters.content_type}
          onChange={(e) =>
            set("content_type", e.target.value as SearchFilters["content_type"])
          }
        >
          <option value="any">Any</option>
          <option value="posts">Posts</option>
          <option value="articles">Articles</option>
          <option value="videos">Videos</option>
        </select>
      </label>

      <label>
        <span className="label">From</span>
        <select
          value={filters.from_scope}
          onChange={(e) =>
            set("from_scope", e.target.value as SearchFilters["from_scope"])
          }
        >
          <option value="anyone">Anyone</option>
          <option value="following">People you follow</option>
          <option value="first">1st connections</option>
        </select>
      </label>

      <label className="slider">
        <span className="label">Max posts: {filters.max_posts}</span>
        <input
          type="range"
          min={1}
          max={sliderMax}
          value={Math.min(filters.max_posts, sliderMax)}
          onChange={(e) => set("max_posts", Number(e.target.value))}
        />
      </label>
    </div>
  );
}
