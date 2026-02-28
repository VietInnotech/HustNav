/**
 * SearchBar — bilingual search with debounced input and ranked results.
 *
 * Implements FR-01 (Unified Search) for the public web channel.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import type { SearchResultItem } from "../api";
import { useSearch } from "../hooks/useApi";
import { useI18n } from "../i18n";

interface SearchBarProps {
  onSelect: (item: SearchResultItem) => void;
}

export function SearchBar({ onSelect }: SearchBarProps) {
  const { t, lang } = useI18n();
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const timerRef = useRef<ReturnType<typeof setTimeout>>(undefined);

  // Debounce search input
  useEffect(() => {
    timerRef.current = setTimeout(() => {
      setDebouncedQuery(query.trim());
    }, 300);
    return () => clearTimeout(timerRef.current);
  }, [query]);

  const { data, isLoading, isError } = useSearch(debouncedQuery);

  const handleClear = useCallback(() => {
    setQuery("");
    setDebouncedQuery("");
  }, []);

  return (
    <div>
      <div className="search-container">
        <div className="search-input-wrapper">
          <input
            type="text"
            className="search-input"
            placeholder={t("search.placeholder")}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            autoFocus
          />
          {query && (
            <button
              className="search-clear"
              onClick={handleClear}
              aria-label="Clear"
            >
              ✕
            </button>
          )}
        </div>
        {!debouncedQuery && <p className="search-hint">{t("search.hint")}</p>}
      </div>

      <div className="search-results">
        {isLoading && debouncedQuery && (
          <div className="empty-state">
            <span className="loading-spinner" />
          </div>
        )}

        {isError && (
          <div className="error-state">
            <p>{t("error.api")}</p>
          </div>
        )}

        {data && data.results.length === 0 && debouncedQuery && (
          <div className="empty-state">
            <p>{t("search.no_results")}</p>
            <p>{t("search.hint")}</p>
          </div>
        )}

        {data?.results.map((item) => (
          <SearchResultRow
            key={`${item.entity_type}-${item.entity_id}`}
            item={item}
            lang={lang}
            onClick={() => onSelect(item)}
            typeLabel={t(
              `search.${item.entity_type}` as Parameters<typeof t>[0],
            )}
          />
        ))}
      </div>
    </div>
  );
}

function SearchResultRow({
  item,
  lang,
  onClick,
  typeLabel,
}: {
  item: SearchResultItem;
  lang: "vi" | "en";
  onClick: () => void;
  typeLabel: string;
}) {
  const secondary =
    item.label_secondary && item.label_secondary !== item.label
      ? item.label_secondary
      : null;

  const context: string[] = [];
  if (item.building_name) context.push(item.building_name);
  if (item.floor_level != null) context.push(`F${item.floor_level}`);

  return (
    <div
      className="search-result-item"
      onClick={onClick}
      role="button"
      tabIndex={0}
    >
      <span className={`result-type-badge ${item.entity_type}`}>
        {typeLabel}
      </span>
      <div className="result-info">
        <div className="result-label">{item.label}</div>
        {secondary && <div className="result-secondary">{secondary}</div>}
        {context.length > 0 && (
          <div className="result-context">{context.join(" · ")}</div>
        )}
      </div>
    </div>
  );
}
