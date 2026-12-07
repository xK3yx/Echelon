"use client";

import { cn } from "@/lib/utils";

export type ResultsViewMode = "chart" | "list";

const OPTIONS: Array<{ value: ResultsViewMode; label: string }> = [
  { value: "chart", label: "Chart" },
  { value: "list", label: "List" },
];

/** Chart or List. Plain white selection: a toggle marks a view, not a career. */
export function ViewToggle({
  value,
  onChange,
}: {
  value: ResultsViewMode;
  onChange: (next: ResultsViewMode) => void;
}) {
  return (
    <div role="group" aria-label="View" className="flex border border-edge">
      {OPTIONS.map((o) => {
        const on = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={on}
            onClick={() => onChange(o.value)}
            className={cn(
              "h-11 px-4 text-sm sm:h-9",
              on ? "bg-white font-bold text-ground" : "font-medium text-ink-2 hover:text-white",
            )}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}
