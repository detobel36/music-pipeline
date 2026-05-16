"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-context";
import { useJobs } from "@/components/jobs-context";
import type { PluginRecord } from "@/components/types";

type PluginContext = {
  userId: string;
  token: string;
  apiBaseUrl: string;
  refreshJobs: () => Promise<void>;
  refreshPlugins: () => Promise<void>;
};

type PluginModule = {
  DashboardWidget?: React.ComponentType<{ plugin: PluginRecord; context: PluginContext }>;
  ImportPanel?: React.ComponentType<{ plugin: PluginRecord; context: PluginContext }>;
  SettingsPanel?: React.ComponentType<{ plugin: PluginRecord; context: PluginContext }>;
  default?: React.ComponentType<{ plugin: PluginRecord; context: PluginContext }>;
};

type Container = {
  init: (scope: unknown) => Promise<void> | void;
  get: (module: string) => Promise<() => PluginModule>;
};

declare global {
  interface Window {
    __webpack_share_scopes__?: { default: unknown };
    __webpack_init_sharing__?: (scope: "default") => Promise<void>;
    [key: string]: unknown;
  }
}

function sanitizeScope(name: string) {
  return `plugin_${name.replace(/[^a-zA-Z0-9_]/g, "_")}`;
}

function resolveRemote(endpoint: string, pluginName: string) {
  const url = new URL(endpoint);
  const scope = url.searchParams.get("scope") ?? sanitizeScope(pluginName);
  const module = url.searchParams.get("module") ?? "./frontend";
  const remoteEntry = endpoint.endsWith(".js")
    ? endpoint
    : new URL("remoteEntry.js", endpoint.endsWith("/") ? endpoint : `${endpoint}/`).toString();

  return { remoteEntry, scope, module };
}

async function loadScript(remoteEntry: string) {
  await new Promise<void>((resolve, reject) => {
    const existing = document.querySelector(`script[data-remote="${remoteEntry}"]`);
    if (existing) {
      resolve();
      return;
    }

    const script = document.createElement("script");
    script.src = remoteEntry;
    script.async = true;
    script.dataset.remote = remoteEntry;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`Failed to load ${remoteEntry}`));
    document.head.appendChild(script);
  });
}

async function loadRemoteModule(plugin: PluginRecord) {
  if (!plugin.endpoint) {
    throw new Error("Plugin endpoint is missing");
  }

  const { remoteEntry, scope, module } = resolveRemote(plugin.endpoint, plugin.name);
  await loadScript(remoteEntry);

  if (window.__webpack_init_sharing__) {
    await window.__webpack_init_sharing__("default");
  }

  const container = window[scope] as Container | undefined;
  if (!container) {
    throw new Error(`Container ${scope} is not available on window`);
  }

  if (window.__webpack_share_scopes__) {
    await container.init(window.__webpack_share_scopes__.default);
  }

  const factory = await container.get(module);
  return factory();
}

export function PluginSlot({
  plugin,
  surface,
}: {
  plugin: PluginRecord;
  surface: "dashboard" | "import" | "settings" | "default";
}) {
  const { session } = useAuth();
  const { refreshJobs, refreshPlugins } = useJobs();
  const [module, setModule] = useState<PluginModule | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    loadRemoteModule(plugin)
      .then((loaded) => {
        if (!cancelled) {
          setModule(loaded);
          setError(null);
        }
      })
      .catch((caught) => {
        if (!cancelled) {
          setError(caught instanceof Error ? caught.message : "Plugin load failed");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [plugin]);

  if (!session) {
    return null;
  }

  const context: PluginContext = {
    userId: session.user_id,
    token: session.access_token,
    apiBaseUrl: process.env.NEXT_PUBLIC_CORE_API_URL ?? "http://localhost:8000",
    refreshJobs,
    refreshPlugins,
  };

  const Component =
    (surface === "dashboard" ? module?.DashboardWidget : null) ??
    (surface === "import" ? module?.ImportPanel : null) ??
    (surface === "settings" ? module?.SettingsPanel : null) ??
    module?.default;

  return (
    <div className="plugin-slot panel">
      <div className="split">
        <div>
          <h4>{plugin.name}</h4>
          <p>{plugin.description ?? "Runtime-loaded plugin UI."}</p>
        </div>
        <span className="badge" data-tone={error ? "bad" : "good"}>
          {error ? "load failed" : "remote"}
        </span>
      </div>
      {Component ? <Component plugin={plugin} context={context} /> : null}
      {!Component && !error ? <p className="meta">No compatible component exported for {surface}.</p> : null}
      {error ? <p className="meta">{error}</p> : null}
    </div>
  );
}
