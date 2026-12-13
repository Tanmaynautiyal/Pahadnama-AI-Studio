import { api, apiList } from "./client";
export type Stock = {
  provider: string;
  author: string;
  preview: string;
  url: string;
  license: string;
  key: string;
  kind: string;
};
export type Asset = {
  id: number;
  original_filename: string;
  file_path: string;
  asset_type: string;
  duration_seconds: number | null;
  provenance:
    (Stock & { role: string; rights?: string; attribution: string }) | null;
};
export type Voice = { name: string; commercial: boolean; terms: string };
export type Config = {
  pexels: boolean;
  pixabay: boolean;
  wikimedia?: boolean;
  voices: Record<string, Voice | null>;
  templates: Record<string, number[]>;
};
export type Scene = {
  visual: number;
  caption: string;
  narration: number | null;
  seconds: number;
};
export type Job = {
  id: number;
  title: string;
  progress: number;
  status: string;
  error_message?: string;
  duration_seconds?: number;
  render_spec?: {
    voice?: Voice;
    plan: { template: string };
    credits: Record<string, Asset["provenance"]>;
  };
};
const root = "/production";
export const production = {
  config: () => api.get<Config>(root + "/config"),
  search: (provider: string, kind: string, q: string, page: number) =>
    api.get<{ cache: string; results: Stock[] }>(root + "/search", {
      provider,
      kind,
      q,
      page,
    }),
  import: (cache: string, index: number) =>
    api.post(root + "/import", { cache, index }),
  upload: (data: FormData) => api.post(root + "/upload", data),
  queue: (plan: unknown) => api.post(root + "/render", plan),
  control: (id: number, action: string) =>
    api.post(root + "/jobs/" + id + "/" + action),
  file: (path: string) => api.blob(root + path),
  remove: (kind: string, id: number) => api.delete("/" + kind + "/" + id),
  async all<T>(kind: string) {
    const records: T[] = [];
    for (let page = 1; ; page++) {
      const r = await apiList<T>("/" + kind, { page, page_size: 100 });
      records.unshift(...r.items.reverse());
      if (page >= r.meta.total_pages) return records;
    }
  },
};
