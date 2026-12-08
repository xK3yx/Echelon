"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";

/**
 * The evidence panel's whole share of Routes (R7): the headline ("Usually: Bachelor's ·
 * Master's", no shares) and a "Routes in" link to the detail page. Nothing else from Routes.
 */
export function RoutesHeadline({
  code,
  href,
  before,
}: {
  code: string;
  href: string;
  /** Links set on the same row, before "Routes in" (the panel's "Open <career>"). */
  before?: React.ReactNode;
}) {
  const { data } = useQuery({
    queryKey: ["routes", code],
    queryFn: () => api.getRoutes(code),
    staleTime: Infinity,
  });
  const levels = data && !data.empty ? data.levels : [];

  return (
    <div className="space-y-2">
      {levels.length > 0 && (
        <p className="text-[15px] text-ink">
          Usually:{" "}
          {levels.map((l, i) => (
            <React.Fragment key={l.bucket}>
              {i > 0 && " · "}
              <i className="font-serif text-[16px] text-white">{l.bucket}</i>
            </React.Fragment>
          ))}
        </p>
      )}
      <p className="flex flex-wrap gap-x-6 gap-y-1">
        {before}
        <Link
          href={`${href}#routes-in`}
          className="text-[15px] text-ink underline underline-offset-4 hover:text-white"
        >
          Routes in
        </Link>
      </p>
    </div>
  );
}
