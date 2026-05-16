"use client";

import { RequireAuth } from "@/components/require-auth";
import { useJobs } from "@/components/jobs-context";
import { EmptyState, StatusBadge, formatDate } from "@/components/ui";

export default function JobsPage() {
  const { jobs, isLoading } = useJobs();

  return (
    <RequireAuth>
      <section className="hero">
        <span className="eyebrow">Jobs</span>
        <div className="split">
          <div>
            <h2>Real-time job monitoring</h2>
            <p>Job state refreshes whenever the event stream emits changes.</p>
          </div>
          <span className="badge pulse" data-tone="good">
            streaming
          </span>
        </div>
      </section>

      <section className="panel">
        {isLoading ? <p className="meta">Loading jobs...</p> : null}
        {!jobs.length && !isLoading ? (
          <EmptyState title="No jobs found" body="Imports and plugin-driven ingestion requests will show up here." />
        ) : null}
        {jobs.length ? (
          <table className="table">
            <thead>
              <tr>
                <th>Source</th>
                <th>Status</th>
                <th>Created</th>
                <th>Plugin</th>
                <th>Fingerprint</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.id}>
                  <td>
                    <strong>{job.source_ref}</strong>
                    <div className="meta">{job.id}</div>
                  </td>
                  <td>
                    <StatusBadge status={job.status} />
                  </td>
                  <td>{formatDate(job.created_at)}</td>
                  <td>{job.plugin_name ?? "core"}</td>
                  <td>{job.fingerprint}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
      </section>
    </RequireAuth>
  );
}
