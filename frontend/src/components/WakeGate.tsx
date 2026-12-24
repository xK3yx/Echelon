"use client";

import { usePathname } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { Button } from "@/components/ui/button";
import { API_BASE } from "@/lib/api";
import { isSlow, noteAnswer, subscribeSlow } from "@/lib/wake";

const NOTICE_AFTER_MS = 3_000;
const RETRY_MS = 3_000;
const GIVE_UP_MS = 90_000;
const SEEN_KEY = "echelon.awake";

type State = "checking" | "waking" | "failed" | "awake";

function seenAwake(): boolean {
  try {
    return sessionStorage.getItem(SEEN_KEY) === "1";
  } catch {
    return false; // storage blocked: ping again
  }
}

function rememberAwake(): void {
  try {
    sessionStorage.setItem(SEEN_KEY, "1");
  } catch {
    // storage blocked: the next full load pings again
  }
}

/** Shown over the page when a request is waiting on a server that has dozed off again. */
function SlowNotice() {
  const slow = useSyncExternalStore(subscribeSlow, isSlow, () => false);
  return (
    <div
      role="status"
      className="pointer-events-none fixed inset-x-0 top-[calc(0.75rem+env(safe-area-inset-top))] z-50 flex justify-center px-4"
    >
      {slow && (
        <p className="max-w-[44ch] border border-edge bg-panel px-4 py-3 text-center text-[15px] leading-snug text-ink">
          The free server is waking up. This can take a minute.
        </p>
      )}
    </div>
  );
}

/**
 * The free backend sleeps when idle. Pages that need it wait until it answers, and say so
 * if that takes more than a few seconds. The landing page needs no server, so it is never
 * covered; opening it starts the wake-up early.
 */
export function WakeGate({ children }: { children: React.ReactNode }) {
  const landing = usePathname() === "/";
  const [state, setState] = useState<State>("checking");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (seenAwake()) {
      setState("awake");
      return;
    }
    let done = false;
    const stop = () => {
      done = true;
      clearInterval(retry);
      clearTimeout(notice);
      clearTimeout(giveUp);
    };
    const ping = () => {
      fetch(`${API_BASE}/health`, { cache: "no-store" })
        .then((res) => {
          if (done || !res.ok) return;
          stop();
          rememberAwake();
          noteAnswer();
          setState("awake");
        })
        .catch(() => {}); // not up yet: the next ping tries again
    };
    const retry = setInterval(ping, RETRY_MS);
    const notice = setTimeout(() => setState("waking"), NOTICE_AFTER_MS);
    const giveUp = setTimeout(() => {
      stop();
      setState("failed");
    }, GIVE_UP_MS);
    ping();
    return stop;
  }, [attempt]);

  // The notice sits beside the page, never around it, so nothing typed is lost.
  if (landing || state === "awake") {
    return (
      <>
        {children}
        <SlowNotice />
      </>
    );
  }
  if (state === "checking") return null;

  return (
    <main
      id="main-content"
      className="flex min-h-screen flex-col items-center justify-center gap-4 px-6 text-center"
    >
      <span
        aria-hidden="true"
        className={`h-2.5 w-2.5 rounded-full bg-white ${state === "waking" ? "motion-safe:animate-pulse" : "opacity-40"}`}
      />
      <div role="status" className="flex flex-col items-center gap-4">
        <h1 className="text-balance font-serif text-3xl font-semibold text-white">
          {state === "waking" ? "Waking up the server." : "The server hasn’t answered."}
        </h1>
        <p className="max-w-[44ch] leading-relaxed text-ink">
          {state === "waking"
            ? "The free plan sleeps when nobody’s using it; this takes up to a minute."
            : "It may still be starting. Try again in a moment."}
        </p>
      </div>
      {state === "failed" && (
        <Button
          onClick={() => {
            setState("waking");
            setAttempt((n) => n + 1);
          }}
        >
          Try again
        </Button>
      )}
    </main>
  );
}
