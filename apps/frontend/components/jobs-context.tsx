"use client";

import { createContext, useContext, useEffect, useRef, useState } from "react";
import { createCoreClient, getCoreApiUrl } from "@/components/api";
import { useAuth } from "@/components/auth-context";
import type { JobRecord, PluginRecord } from "@/components/types";

type JobsContextValue = {
  jobs: JobRecord[];
  plugins: PluginRecord[];
  isLoading: boolean;
  refreshJobs: () => Promise<void>;
  refreshPlugins: () => Promise<void>;
};

const JobsContext = createContext<JobsContextValue | null>(null);

function sortJobs(jobs: JobRecord[]) {
  return [...jobs].sort((left, right) =>
    (right.created_at ?? "").localeCompare(left.created_at ?? ""),
  );
}

export function JobsProvider({ children }: Readonly<{ children: React.ReactNode }>) {
  const { session, isReady } = useAuth();
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [plugins, setPlugins] = useState<PluginRecord[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const eventSourceRef = useRef<EventSource | null>(null);

  async function refreshJobs() {
    if (!session) {
      setJobs([]);
      return;
    }

    const client = createCoreClient(session.access_token);
    const response = await client.GET("/users/{id}/jobs", {
      params: { path: { id: session.user_id } },
    });

    setJobs(sortJobs(response.data ?? []));
  }

  async function refreshPlugins() {
    const client = createCoreClient();
    const response = await client.GET("/plugins");
    setPlugins(response.data?.plugins ?? []);
  }

  useEffect(() => {
    if (!isReady) {
      return;
    }

    if (!session) {
      setJobs([]);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    Promise.all([refreshJobs(), refreshPlugins()]).finally(() => setIsLoading(false));
  }, [isReady, session?.access_token, session?.user_id]);

  useEffect(() => {
    if (!session) {
      eventSourceRef.current?.close();
      eventSourceRef.current = null;
      return;
    }

    const source = new EventSource(`${getCoreApiUrl()}/events`);
    const sync = () => {
      void refreshJobs();
      void refreshPlugins();
    };

    source.onmessage = sync;
    source.addEventListener("job.created", sync);
    source.addEventListener("job.updated", sync);
    source.addEventListener("job.claimed", sync);
    source.addEventListener("job.completed", sync);
    source.addEventListener("job.failed", sync);
    source.addEventListener("job.skipped", sync);
    source.addEventListener("plugin.registered", sync);
    eventSourceRef.current = source;

    return () => source.close();
  }, [session?.access_token, session?.user_id]);

  return (
    <JobsContext.Provider value={{ jobs, plugins, isLoading, refreshJobs, refreshPlugins }}>
      {children}
    </JobsContext.Provider>
  );
}

export function useJobs() {
  const context = useContext(JobsContext);
  if (!context) {
    throw new Error("useJobs must be used inside JobsProvider");
  }
  return context;
}
