"use client";

import Link from "next/link";
import { RequireAuth } from "@/components/require-auth";
import { PluginSlot } from "@/components/plugin-runtime";
import { useAuth } from "@/components/auth-context";
import { useJobs } from "@/components/jobs-context";
import { EmptyState, StatusBadge } from "@/components/ui";

export default function DashboardPage() {
  const { session } = useAuth();
  const { jobs, plugins } = useJobs();
  const completed = jobs.filter((job) => job.status === "completed").length;
  const processing = jobs.filter((job) => job.status === "processing").length;
  const failed = jobs.filter((job) => job.status === "failed").length;

  return (
    <RequireAuth>
      <section className="hero">
        <span className="eyebrow">Overview</span>
        <div className="split">
          <div>
            <h2>Pipeline dashboard</h2>
            <p>Typed against Core API, streaming events from `/events`, and ready for runtime plugin injection.</p>
          </div>
          <span className="badge pulse" data-tone="good">
            live feed
          </span>
        </div>
      </section>

      <section className="grid three">
        <article className="panel">
          <p className="meta">Current user</p>
          <div className="stat">{session?.user_id}</div>
        </article>
        <article className="panel">
          <p className="meta">Jobs completed</p>
          <div className="stat">{completed}</div>
          <StatusBadge status="completed" />
        </article>
        <article className="panel">
          <p className="meta">Processing now</p>
          <div className="stat">{processing}</div>
          <StatusBadge status={failed ? "failed" : "processing"} />
        </article>
      </section>

      <section className="grid two" style={{ marginTop: 24 }}>
        <article className="panel stack">
          <div className="split">
            <div>
              <h3>Recent jobs</h3>
              <p>Live status merged from list refreshes and event notifications.</p>
            </div>
            <Link className="button-secondary" href="/jobs">
              View all
            </Link>
          </div>
          {jobs.length ? (
            <div className="stack">
              {jobs.slice(0, 5).map((job) => (
                <div key={job.id} className="result-card">
                  <div className="split">
                    <strong>{job.source_ref}</strong>
                    <StatusBadge status={job.status} />
                  </div>
                  <p className="meta">{job.id}</p>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="No jobs yet" body="Start with a YouTube playlist import or search result." />
          )}
        </article>

        <article className="panel stack">
          <div className="split">
            <div>
              <h3>Plugin registry</h3>
              <p>Remote UI modules discovered from Core API.</p>
            </div>
            <Link className="button-secondary" href="/plugins">
              Inspect
            </Link>
          </div>
          <div className="tag-row">
            {plugins.map((plugin) => (
              <span key={plugin.name} className="badge">
                {plugin.name}
              </span>
            ))}
          </div>
          {!plugins.length ? (
            <EmptyState
              title="No plugins registered"
              body="Register plugins through Core API and they can appear here without rebuilding the frontend."
            />
          ) : null}
        </article>
      </section>

      {plugins.length ? (
        <section className="grid two" style={{ marginTop: 24 }}>
          {plugins.map((plugin) => (
            <PluginSlot key={plugin.name} plugin={plugin} surface="dashboard" />
          ))}
        </section>
      ) : null}
    </RequireAuth>
  );
}
