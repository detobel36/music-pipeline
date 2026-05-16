import type { paths } from '@music-pipeline/openapi-client';
import createClient from 'openapi-fetch';

const baseUrl = process.env.NEXT_PUBLIC_CORE_API_URL?.replace(/\/$/, '') ?? 'http://localhost:8000';

export function getCoreApiUrl() {
  return baseUrl;
}

export function createCoreClient(token?: string) {
  return createClient<paths>({
    baseUrl,
    headers: token
      ? {
          Authorization: `Bearer ${token}`,
        }
      : undefined,
  });
}
