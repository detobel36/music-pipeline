"use client";

import { FormEvent, useState } from "react";
import { createCoreClient } from "@/components/api";
import { useAuth } from "@/components/auth-context";
import { RequireAuth } from "@/components/require-auth";
import { useJobs } from "@/components/jobs-context";
import type { SearchItem } from "@/components/types";

export default function SearchPage() {
  const { session } = useAuth();
  const { refreshJobs } = useJobs();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchItem[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function runSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setMessage(null);

    try {
      const client = createCoreClient();
      const response = await client.POST("/search/youtube", {
        body: { query, limit: 12 },
      });

      if (response.error || !response.data) {
        throw new Error("Search failed");
      }

      setResults(response.data.results ?? []);
    } catch (caught) {
      setMessage(caught instanceof Error ? caught.message : "Search failed");
    } finally {
      setLoading(false);
    }
  }

  async function importResult(result: SearchItem) {
    if (!session) {
      return;
    }

    setMessage(`Queueing ${result.title}...`);
    const client = createCoreClient(session.access_token);
    const response = await client.POST("/import/youtube", {
      body: {
        user_id: session.user_id,
        url: result.url,
        metadata: {
          imported_from: "search",
          title: result.title,
          search_id: result.id,
        },
      },
    });

    if (response.error || !response.data) {
      setMessage("Import failed");
      return;
    }

    setMessage(`Queued job ${response.data.job.id}`);
    await refreshJobs();
  }

  return (
    <RequireAuth>
      <section className="hero">
        <span className="eyebrow">Search</span>
        <h2>Search YouTube and queue results directly.</h2>
        <p>All request and response payloads come from the generated OpenAPI types.</p>
      </section>

      <section className="panel stack">
        <form className="toolbar" onSubmit={runSearch}>
          <input
            className="input"
            placeholder="Search for tracks, albums, mixes..."
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            required
          />
          <button className="button" type="submit" disabled={loading}>
            {loading ? "Searching..." : "Search"}
          </button>
        </form>
        {message ? <p className="meta">{message}</p> : null}
      </section>

      <section className="grid two" style={{ marginTop: 24 }}>
        {results.map((result) => (
          <article key={result.id} className="result-card stack">
            <div className="split">
              <strong>{result.title}</strong>
              <button className="button-secondary" type="button" onClick={() => importResult(result)}>
                Queue
              </button>
            </div>
            <a className="meta" href={result.url} target="_blank" rel="noreferrer">
              {result.url}
            </a>
          </article>
        ))}
      </section>
    </RequireAuth>
  );
}
