/**
 * The `focused` state: the career in focus. This is one of the only places
 * coral may appear (the other is Button variant="steer"); the coral grep test
 * in src/test/contrast.test.ts enforces the allowlist.
 */
export const focusedText = "text-coral";
export const focusedEdge = "border-l-[3px] border-l-coral";

/** Class for an element's `focused` state; empty when not focused. */
export function focusedClass(focused: boolean, kind: "text" | "edge" = "text"): string {
  if (!focused) return "";
  return kind === "edge" ? focusedEdge : focusedText;
}
