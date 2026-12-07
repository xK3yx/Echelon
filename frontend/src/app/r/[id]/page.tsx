"use client";

import * as React from "react";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle } from "lucide-react";
import Link from "next/link";

import { api } from "@/lib/api";
import { Skeleton } from "@/components/ui/skeleton";
import { TieredResults, isV2 } from "@/components/TieredResults";

// ── Page ──────────────────────────────────────────────────────────────────────

export default function PublicSharePage() {
  // The route segment is the share id, not the recommendation id.
  const { id: shareId } = useParams<{ id: string }>();

  const { data, isLoading, isError } = useQuery({
    queryKey: ["public-recommendation", shareId],
    queryFn: () => api.getPublicRecommendation(shareId),
  });

  const current = data && isV2(data.result) ? data.result : null;

  return (
    <div className="min-h-screen bg-background">
      <header className="bg-card border-b border-border">
        <div className="max-w-3xl mx-auto px-4 py-3 flex items-center justify-between">
          <span className="text-sm font-semibold text-foreground tracking-tight">Echelon</span>
          <Link
            href="/profile"
            className="text-xs text-muted-foreground hover:text-foreground transition-colors"
          >
            Try it yourself →
          </Link>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="focus:outline-none max-w-3xl mx-auto px-4 py-8">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-foreground">Where they could thrive</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Someone shared their Echelon results with you.{" "}
            <Link href="/profile" className="text-primary hover:underline">
              Run your own analysis →
            </Link>
          </p>
        </div>

        {isLoading && (
          <div className="space-y-4">
            <Skeleton className="h-52 w-full rounded-2xl" />
            <div className="grid sm:grid-cols-2 gap-4">
              {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-36 rounded-2xl" />)}
            </div>
          </div>
        )}

        {isError && (
          <div className="flex flex-col items-center justify-center py-20 gap-3 text-center">
            <AlertCircle className="h-8 w-8 text-destructive" />
            <p className="font-semibold text-foreground">This link is no longer available</p>
            <p className="text-sm text-muted-foreground">
              The share link may have expired or been removed.
            </p>
            <Link href="/profile" className="text-sm text-primary hover:underline mt-2">
              Run your own analysis →
            </Link>
          </div>
        )}

        {data && !current && (
          <p className="text-sm text-muted-foreground">
            This analysis was made with an earlier version of Echelon and
            cannot be shown.
          </p>
        )}

        {current && (
          <div className="space-y-6">
            <TieredResults result={current} />
            <p className="text-xs text-muted-foreground text-center">
              Echelon is a portfolio project, not career advice.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
