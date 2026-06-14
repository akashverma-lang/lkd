import type { Post } from "../types";

function relativeTime(post: Post): string {
  if (post.posted_at) {
    const ms = Date.now() - new Date(post.posted_at).getTime();
    const minutes = Math.floor(ms / 60_000);
    if (minutes < 60) return `${Math.max(minutes, 1)}m ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours}h ago`;
    const days = Math.floor(hours / 24);
    if (days < 7) return `${days}d ago`;
    return `${Math.floor(days / 7)}w ago`;
  }
  return post.posted_at_raw ?? "recently";
}

interface Props {
  post: Post;
}

export function PostCard({ post }: Props) {
  return (
    <article className="post-card">
      <div className="post-meta">
        <span className="post-author">{post.author || "Unknown author"}</span>
        <span className="post-time">{relativeTime(post)}</span>
        <span className={`badge badge-source-${post.source}`}>
          {post.source === "public" ? "public web" : "linkedin"}
        </span>
      </div>
      {post.headline && <p className="post-headline">{post.headline}</p>}
      <p className="post-text">{post.text}</p>
      <div className="post-footer">
        <span className="post-reactions">
          {post.reactions > 0 ? `${post.reactions} reactions` : "no reactions yet"}
        </span>
        {post.url && (
          <a href={post.url} target="_blank" rel="noopener noreferrer">
            Open on LinkedIn ↗
          </a>
        )}
      </div>
    </article>
  );
}
