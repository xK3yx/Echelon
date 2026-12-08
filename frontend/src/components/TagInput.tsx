"use client";

import * as React from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

interface TagInputProps {
  value: string[];
  onChange: (value: string[]) => void;
  suggestions?: string[];
  placeholder?: string;
  /** The text box's id, for a visible `<label htmlFor>`. */
  id?: string;
  /** Helper or error text ids for the text box. */
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
  className?: string;
}

/** Lets a form commit text that was typed but not yet added with Enter or comma. */
export interface TagInputHandle {
  /** Adds the pending text as a tag (if any) and returns the resulting list. */
  commitPending: () => string[];
}

/**
 * Free-text tags with suggestions. In the night world: a Control-edge field on the ground,
 * chips outlined in white (selected things are white, never the focus accent), suggestions on
 * Panel. Enter or comma adds; Backspace on an empty box removes the last chip.
 */
export const TagInput = React.forwardRef<TagInputHandle, TagInputProps>(function TagInput(
  {
    value,
    onChange,
    suggestions = [],
    placeholder = "Type and press Enter…",
    id,
    "aria-describedby": describedBy,
    "aria-invalid": invalid,
    className,
  },
  ref,
) {
  const [input, setInput] = React.useState("");
  const [open, setOpen] = React.useState(false);
  const inputRef = React.useRef<HTMLInputElement>(null);
  const listId = React.useId();
  const [active, setActive] = React.useState(0);

  const filtered = input
    ? suggestions
        .filter(
          (s) =>
            s.toLowerCase().includes(input.toLowerCase()) && !value.includes(s),
        )
        .slice(0, 8)
    : [];
  const showList = open && filtered.length > 0;
  const activeIndex = Math.min(active, Math.max(filtered.length - 1, 0));
  const optionId = (i: number) => `${listId}-option-${i}`;

  const add = (tag: string) => {
    const trimmed = tag.trim();
    if (trimmed && !value.includes(trimmed)) {
      onChange([...value, trimmed]);
    }
    setInput("");
    setOpen(false);
    setActive(0);
  };

  React.useImperativeHandle(
    ref,
    () => ({
      commitPending: () => {
        const trimmed = input.trim();
        if (!trimmed || value.includes(trimmed)) {
          setInput("");
          return value;
        }
        const next = [...value, trimmed];
        onChange(next);
        setInput("");
        setOpen(false);
        return next;
      },
    }),
    [input, value, onChange],
  );

  const remove = (tag: string) => {
    onChange(value.filter((v) => v !== tag));
    inputRef.current?.focus();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if ((e.key === "ArrowDown" || e.key === "ArrowUp") && filtered.length > 0) {
      e.preventDefault();
      setOpen(true);
      const step = e.key === "ArrowDown" ? 1 : -1;
      setActive((activeIndex + step + filtered.length) % filtered.length);
    } else if ((e.key === "Enter" || e.key === ",") && !e.nativeEvent.isComposing) {
      e.preventDefault();
      if (filtered.length > 0) {
        add(filtered[activeIndex]);
      } else if (input.trim()) {
        add(input);
      }
    } else if (e.key === "Backspace" && !input && value.length > 0) {
      remove(value[value.length - 1]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div className={cn("relative", className)}>
      <div
        className="flex min-h-11 cursor-text flex-wrap items-center gap-2 border border-edge p-1.5 focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-white"
        onClick={() => inputRef.current?.focus()}
      >
        {value.length > 0 && (
          <ul aria-label="Skills added" className="contents">
            {value.map((tag) => (
              <li key={tag} className="contents">
                <button
                  type="button"
                  aria-label={`Remove ${tag}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    remove(tag);
                  }}
                  className="inline-flex min-h-11 items-center gap-1.5 border border-white px-3 text-[14px] text-white hover:bg-panel user-content"
                >
                  {tag}
                  <X className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
        <input
          ref={inputRef}
          id={id}
          value={input}
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={showList}
          aria-controls={showList ? listId : undefined}
          aria-activedescendant={showList ? optionId(activeIndex) : undefined}
          aria-describedby={describedBy}
          aria-invalid={invalid || undefined}
          autoComplete="off"
          onChange={(e) => {
            setInput(e.target.value);
            setActive(0);
            setOpen(true);
          }}
          onKeyDown={handleKeyDown}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          placeholder={value.length === 0 ? placeholder : ""}
          className="min-h-11 min-w-[140px] flex-1 bg-transparent px-1.5 text-[15px] text-ink outline-none placeholder:text-ink-2 focus-visible:outline-none"
        />
      </div>

      {showList && (
        <ul
          id={listId}
          role="listbox"
          aria-label="Suggested skills"
          className="absolute z-20 mt-1 max-h-60 w-full overflow-y-auto border border-edge bg-panel"
        >
          {filtered.map((s, i) => (
            <li
              key={s}
              id={optionId(i)}
              role="option"
              aria-selected={i === activeIndex}
              onMouseDown={(e) => {
                e.preventDefault();
                add(s);
              }}
              className={cn(
                "flex min-h-11 cursor-pointer items-center px-3 text-[15px] text-ink hover:bg-ground hover:text-white",
                i === activeIndex && "text-white",
              )}
            >
              {s}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
});
