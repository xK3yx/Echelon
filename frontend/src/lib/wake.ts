/**
 * The free backend goes to sleep after 15 quiet minutes. Every request goes through
 * `wakeFetch`, which notices when the server has probably dozed off (no answer for 10
 * minutes) and is taking its time to reply.
 */
const STALE_MS = 10 * 60_000;
const SLOW_MS = 3_000;
const KEY = "echelon.lastAnswer";

let lastAnswer: number | null = null; // for when storage is blocked
let slow = 0;
const listeners = new Set<() => void>();

export function noteAnswer(): void {
  lastAnswer = Date.now();
  try {
    sessionStorage.setItem(KEY, String(lastAnswer));
  } catch {
    // storage blocked: remembered until the page reloads
  }
}

function quietTooLong(): boolean {
  let at = lastAnswer;
  try {
    at = Number(sessionStorage.getItem(KEY)) || null;
  } catch {
    // storage blocked: use what this page has seen
  }
  return at !== null && Date.now() - at > STALE_MS;
}

function addSlow(by: number): void {
  slow += by;
  listeners.forEach((tell) => tell());
}

export function subscribeSlow(tell: () => void): () => void {
  listeners.add(tell);
  return () => void listeners.delete(tell);
}

/** Whether a request is waiting on a server that has probably gone to sleep. */
export const isSlow = (): boolean => slow > 0;

export async function wakeFetch(url: string, init?: RequestInit): Promise<Response> {
  let counted = false;
  const timer = quietTooLong()
    ? setTimeout(() => {
        counted = true;
        addSlow(1);
      }, SLOW_MS)
    : undefined;
  try {
    const res = await fetch(url, init);
    if (res.ok) noteAnswer();
    return res;
  } finally {
    clearTimeout(timer);
    if (counted) addSlow(-1);
  }
}
