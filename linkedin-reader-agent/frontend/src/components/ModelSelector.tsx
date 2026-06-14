import type { ModelInfo } from "../types";

interface Props {
  models: ModelInfo[];
  value: string;
  onChange: (id: string) => void;
}

export function ModelSelector({ models, value, onChange }: Props) {
  const selected = models.find((m) => m.id === value);
  return (
    <label className="model-selector">
      <span className="label">Model</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {models.map((m) => (
          <option key={m.id} value={m.id}>
            {m.label} {m.free ? "· free" : "· paid"}
          </option>
        ))}
      </select>
      {selected && (
        <span className={`badge ${selected.free ? "badge-free" : "badge-paid"}`}>
          {selected.free ? "free" : "paid"}
        </span>
      )}
    </label>
  );
}
