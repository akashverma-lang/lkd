const STAGES = [
  "parsing query",
  "checking cache",
  "tier 1: public web search",
  "fetching page 1",
  "extracting posts",
  "summarizing",
];

interface Props {
  stage: string;
}

export function ProgressBar({ stage }: Props) {
  const index = STAGES.indexOf(stage);
  const percent = index >= 0 ? ((index + 1) / STAGES.length) * 100 : 5;

  return (
    <div className="progress" aria-live="polite">
      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${percent}%` }} />
      </div>
      <span className="progress-label">{stage || "working"}…</span>
    </div>
  );
}
