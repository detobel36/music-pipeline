"use client";

import { PluginSlot } from "@/components/plugin-runtime";
import { RequireAuth } from "@/components/require-auth";
import { useJobs } from "@/components/jobs-context";
import { EmptyState, formatDate } from "@/components/ui";

export default function PluginsPage() {
  const { plugins } = useJobs();

  return (
    <RequireAuth>
      <section className="hero">
        <span className="eyebrow">Plugins</span>
        <h2>Runtime module federation registry</h2>
        <p>The UI discovers plugins from `/plugins` and loads remote bundles on the client at runtime.</p>
      </section>

      {!plugins.length ? (
        <EmptyState
          title="Registry is empty"
          body="Once plugins are registered in Core API, this page can mount their remote UIs without a frontend rebuild."
        />
      ) : (
        <section className="grid two">
          {plugins.map((plugin) => (
            <article key={plugin.name} className="panel stack">
              <div className="split">
                <div>
                  <h3>{plugin.name}</h3>
                  <p>{plugin.description ?? "No description provided."}</p>
                </div>
                <span className="badge">{plugin.version}</span>
              </div>
              <div className="tag-row">
                <span className="badge">{plugin.endpoint ?? "no endpoint"}</span>
                <span className="badge">{formatDate(plugin.registered_at)}</span>
              </div>
              <PluginSlot plugin={plugin} surface="default" />
            </article>
          ))}
        </section>
      )}
    </RequireAuth>
  );
}
