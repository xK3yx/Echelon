"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  RefreshCw,
  AlertCircle,
  ArrowLeft,
  Share2,
  Check,
  Download,
} from "lucide-react";
import Link from "next/link";

import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { RecommendationRead, SteerAction } from "@/lib/types";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ThemeToggle } from "@/components/theme-toggle";
import { Vantage } from "@/components/Vantage";
import { TieredResults, isV2 } from "@/components/TieredResults";

// ── Skeleton ──────────────────────────────────────────────────────────────────

function ResultsSkeleton() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-52 w-full rounded-2xl" />
      <div className="grid sm:grid-cols-2 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <Skeleton key={i} className="h-36 rounded-2xl" />
        ))}
      </div>
    </div>
  );
}

// ── Page ──────────────────────────────────────────────────────────────────────

export default function ResultsPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [rerunning, setRerunning] = React.useState(false);
  const [sharing, setSharing] = React.useState(false);
  const [shared, setShared] = React.useState(false);

  const queryClient = useQueryClient();

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["recommendation", id],
    queryFn: () => api.getRecommendation(id),
  });

  const steer = useMutation({
    mutationFn: ({ code, action }: { code: string; action: SteerAction }) =>
      api.steer(id, code, action),
    onSuccess: (fresh: RecommendationRead) => {
      queryClient.setQueryData(["recommendation", id], fresh);
    },
  });
  const onSteer = (code: string, action: SteerAction) =>
    steer.mutate({ code, action });

  const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";
  const pdfHref = data ? `${apiBase}/recommendations/${data.id}/pdf` : "#";

  const handleShare = async () => {
    if (!data || sharing) return;
    setSharing(true);
    try {
      await api.shareRecommendation(id);
      const shareUrl = `${window.location.origin}/r/${id}`;
      await navigator.clipboard.writeText(shareUrl);
      setShared(true);
      setTimeout(() => setShared(false), 3000);
    } catch {
      // clipboard may be denied — still mark public but don't show checkmark
    } finally {
      setSharing(false);
    }
  };

  const handleRerun = async () => {
    if (!data || rerunning) return;
    setRerunning(true);
    try {
      const fresh = await api.createRecommendation(data.profile_id, true);
      router.push(`/results/${fresh.id}`);
    } catch {
      setRerunning(false);
    }
  };

  const current = data && isV2(data.result) ? data.result : null;

  return (
    <div className="min-h-screen bg-background">
      {/* Sticky header */}
      <header className="bg-card border-b border-border sticky top-0 z-10">
        <div className="max-w-3xl mx-auto px-4 py-3 flex items-center justify-between">
          <Link
            href="/profile"
            className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
          >
            <ArrowLeft className="h-4 w-4" />
            New profile
          </Link>
          <span className="text-sm font-semibold text-foreground tracking-tight">
            Echelon
          </span>
          <div className="flex items-center gap-1">
            <ThemeToggle />
            <Button
              variant="outline"
              size="sm"
              asChild
              disabled={!data}
              className="gap-1.5"
            >
              <a href={pdfHref} download aria-label="Download PDF report">
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                PDF
              </a>
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={handleShare}
              disabled={!data || sharing}
              className="gap-1.5"
              title="Copy shareable link to clipboard"
            >
              {shared ? (
                <Check className="h-3.5 w-3.5 text-emerald-500" />
              ) : (
                <Share2 className="h-3.5 w-3.5" />
              )}
              {shared ? "Copied!" : "Share"}
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={handleRerun}
              disabled={!data || rerunning}
              className="gap-1.5"
            >
              <RefreshCw
                className={cn("h-3.5 w-3.5", rerunning && "animate-spin")}
              />
              Re-run
            </Button>
          </div>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-4 py-8">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-foreground">
            Where you could thrive
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Careers placed by O*NET occupational data. Each one shows the
            evidence behind it.
          </p>
        </div>

        {isLoading && <ResultsSkeleton />}

        {isError && (
          <div className="flex flex-col items-center justify-center py-20 gap-3 text-center">
            <AlertCircle className="h-8 w-8 text-destructive" />
            <p className="font-semibold text-foreground">Failed to load results</p>
            <p className="text-sm text-muted-foreground">
              {error instanceof Error ? error.message : "Unknown error"}
            </p>
            <Button
              variant="outline"
              className="mt-2"
              onClick={() => router.push("/profile")}
            >
              Start over
            </Button>
          </div>
        )}

        {data && !current && (
          <p className="text-sm text-muted-foreground">
            These results were made with an earlier version of Echelon and
            cannot be shown. Build a new profile to see them on the O*NET
            engine.
          </p>
        )}

        {current && (
          <>
            {steer.isError && (
              <p role="alert" className="mb-4 text-sm text-destructive">
                {steer.error instanceof Error
                  ? steer.error.message
                  : "Could not update your results."}
              </p>
            )}
            <TieredResults
              result={current}
              recommendationId={data?.id}
              onSteer={onSteer}
              busyCode={steer.isPending ? steer.variables?.code : null}
              showDismissed
            />
          </>
        )}
      </main>

      {/* Vantage chatbot — only mount when we have a recommendation id */}
      {data && <Vantage recommendationId={data.id} />}
    </div>
  );
}
