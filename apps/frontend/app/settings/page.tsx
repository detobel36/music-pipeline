"use client";

import { FormEvent, useEffect, useState } from "react";
import { createCoreClient } from "@/components/api";
import { useAuth } from "@/components/auth-context";
import { PluginSlot } from "@/components/plugin-runtime";
import { RequireAuth } from "@/components/require-auth";
import { useJobs } from "@/components/jobs-context";
import type { UserRecord } from "@/components/types";

export default function SettingsPage() {
  const { session, refreshUser } = useAuth();
  const { plugins } = useJobs();
  const [user, setUser] = useState<UserRecord | null>(null);
  const [settings, setSettings] = useState("{}");
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!session) {
      return;
    }

    refreshUser().then((response) => {
      if (response) {
        setUser(response);
        setSettings(JSON.stringify(response.settings ?? {}, null, 2));
      }
    });
  }, [refreshUser, session]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session) {
      return;
    }

    try {
      const parsed = JSON.parse(settings) as Record<string, unknown>;
      const client = createCoreClient(session.access_token);
      const response = await client.POST("/users/{id}/settings", {
        params: { path: { id: session.user_id } },
        body: { settings: parsed },
      });

      if (response.error || !response.data) {
        throw new Error("Settings update failed");
      }

      setUser(response.data);
      setMessage("Settings saved");
    } catch (caught) {
      setMessage(caught instanceof Error ? caught.message : "Settings update failed");
    }
  }

  return (
    <RequireAuth>
      <section className="hero">
        <span className="eyebrow">Settings</span>
        <h2>User settings plus plugin-defined extensions.</h2>
        <p>The core frontend only edits the JSON settings payload exposed by Core API.</p>
      </section>

      <section className="grid two">
        <article className="panel stack">
          <h3>{user?.id ?? session?.user_id}</h3>
          <form className="stack" onSubmit={onSubmit}>
            <textarea className="textarea" value={settings} onChange={(event) => setSettings(event.target.value)} />
            {message ? <p className="meta">{message}</p> : null}
            <button className="button" type="submit">
              Save settings
            </button>
          </form>
        </article>
        <article className="panel stack">
          <h3>Runtime plugin settings</h3>
          <p>Each plugin can mount its own settings panel without modifying this repository.</p>
        </article>
      </section>

      {plugins.length ? (
        <section className="grid two" style={{ marginTop: 24 }}>
          {plugins.map((plugin) => (
            <PluginSlot key={plugin.name} plugin={plugin} surface="settings" />
          ))}
        </section>
      ) : null}
    </RequireAuth>
  );
}
