'use client';

import { createCoreClient } from '@/components/api';
import { useAuth } from '@/components/auth-context';
import { useJobs } from '@/components/jobs-context';
import { PluginSlot } from '@/components/plugin-runtime';
import { RequireAuth } from '@/components/require-auth';
import { SubmitEvent, useState } from 'react';

export default function ImportPage() {
  const { session } = useAuth();
  const { refreshJobs, plugins } = useJobs();
  const [url, setUrl] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session) {
      return;
    }

    setSubmitting(true);
    setMessage(null);

    try {
      const client = createCoreClient(session.access_token);
      const response = await client.POST('/import/youtube', {
        body: {
          user_id: session.user_id,
          url,
          metadata: { imported_from: 'frontend', mode: 'playlist' },
        },
      });

      if (response.error || !response.data) {
        throw new Error('Import request failed');
      }

      setMessage(`Queued job ${response.data.job.id}`);
      setUrl('');
      await refreshJobs();
    } catch (caught) {
      setMessage(caught instanceof Error ? caught.message : 'Import failed');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <RequireAuth>
      <section className="hero">
        <span className="eyebrow">YouTube Import</span>
        <h2>Queue a playlist or track URL for ingestion.</h2>
        <p>
          The frontend sends a typed `/import/youtube` request and lets the worker pipeline decide execution details.
        </p>
      </section>

      <section className="grid two">
        <article className="panel stack">
          <h3>Playlist import</h3>
          <form className="stack" onSubmit={onSubmit}>
            <input
              className="input"
              placeholder="https://www.youtube.com/playlist?list=..."
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              required
            />
            <button className="button" type="submit" disabled={submitting}>
              {submitting ? 'Queueing...' : 'Queue import'}
            </button>
          </form>
          {message ? <p className="meta">{message}</p> : null}
        </article>

        <article className="panel stack">
          <h3>Plugin import surfaces</h3>
          <p>Plugins can expose remote import panels at runtime through module federation.</p>
        </article>
      </section>

      {plugins.length ? (
        <section className="grid two" style={{ marginTop: 24 }}>
          {plugins.map((plugin) => (
            <PluginSlot key={plugin.name} plugin={plugin} surface="import" />
          ))}
        </section>
      ) : null}
    </RequireAuth>
  );
}
