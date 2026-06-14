import { useState } from "react";

interface Props {
  onSearch: (keyword: string) => void;
  disabled: boolean;
}

export function SearchBar({ onSearch, disabled }: Props) {
  const [value, setValue] = useState("");

  return (
    <form
      className="search-bar"
      onSubmit={(e) => {
        e.preventDefault();
        onSearch(value);
      }}
    >
      <input
        type="text"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder='Search posts, e.g. "Generative AI"'
        aria-label="Search keyword"
      />
      <button type="submit" disabled={disabled || !value.trim()}>
        {disabled ? "Searching…" : "Search"}
      </button>
    </form>
  );
}
