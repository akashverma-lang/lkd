export interface Post {
  id: string;
  author: string;
  headline: string | null;
  text: string;
  posted_at: string | null;
  posted_at_raw: string | null;
  reactions: number;
  url: string;
  source: "public" | "linkedin" | string;
}

export interface ModelInfo {
  id: string;
  label: string;
  free: boolean;
}

export interface SearchFilters {
  date_posted: "past-24h" | "past-week" | "past-month" | "any";
  sort_by: "date" | "relevance";
  content_type: "any" | "posts" | "articles" | "videos";
  max_posts: number;
  from_scope: "anyone" | "following" | "first";
}

export interface Quota {
  searches_used: number;
  searches_cap: number;
  searches_remaining: number;
  posts_used: number;
  posts_cap: number;
  posts_remaining: number;
}

export interface SearchResult {
  digest: string;
  posts: Post[];
  keyword: string;
  from_cache: boolean;
  tier_used: "cache" | "public" | "linkedin";
  quota: Quota;
}

export interface ProgressEvent {
  stage: string;
  detail?: string;
}
