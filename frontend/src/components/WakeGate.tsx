"use client";

import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { API_BASE } from "@/lib/api";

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

  if (landing || state === "awake") return <>{children}</>;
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
