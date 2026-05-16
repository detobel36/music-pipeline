export type PluginConfig = {
  name: string;
  description: string;
  version?: string;
};

export type PluginPayload = {
  userId: string;
  sourceUrl: string;
  fingerprint?: string;
};
