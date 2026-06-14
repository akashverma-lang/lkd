import type { Post } from "../types";
import { PostCard } from "./PostCard";

interface Props {
  digest: string | null;
  posts: Post[];
}

export function ResultsList({ digest, posts }: Props) {
  if (!digest && posts.length === 0) return null;

  return (
    <section className="results">
      {digest && (
        <div className="digest">
          <h2>Digest</h2>
          <p>{digest}</p>
        </div>
      )}
      <div className="post-list">
        {posts.map((post) => (
          <PostCard key={post.id} post={post} />
        ))}
      </div>
    </section>
  );
}
