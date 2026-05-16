"use client";

import type { JobRecord } from "@/components/types";

export function StatusBadge({ status }: { status?: JobRecord["status"] | "live" }) {
  const tone =
    status === "completed" || status === "live"
      ? "good"
      : status === "failed"
        ? "bad"
        : "warn";

  return (
    <span className="badge" data-tone={tone}>
      {status ?? "pending"}
    </span>
  );
}

export function EmptyState({
  title,
  body,
}: {
  title: string;
  body: string;
}) {
  return (
    <div className="empty">
      <strong>{title}</strong>
      <p>{body}</p>
    </div>
  );
}

export function formatDate(value?: string) {
  if (!value) {
    return "n/a";
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}
