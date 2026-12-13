import { api } from "./client";
export type Provider = "gemini" | "openrouter" | "groq";
export type EnvConfigured = {
  gemini: boolean;
  openrouter: boolean;
  groq: boolean;
  pexels: boolean;
  pixabay: boolean;
  wikimedia: boolean;
  tts_provider: string;
  tts_ready: boolean;
  allow_paid_apis: boolean;
};
export type Config = {
  model: string;
  minute_limit: number;
  daily_limit: number;
  unbilled: boolean;
  fallback: boolean;
};
export type Settings = {
  providers: Partial<Record<Provider, Config>>;
  usage: Partial<
    Record<Provider, { calls: number; tokens: number; retry_at: string | null }>
  >;
  primary: Provider;
  daily: boolean;
  categories: string[];
  languages: string[];
  tasks: string[];
  env_configured?: EnvConfigured;
};
export type Draft = {
  id: number;
  heading: string;
  kind: string;
  language: string;
  body: string;
  reviewed: boolean;
  provider: string;
  model: string;
  created_at: string;
  evidence: {
    classification: string;
    notes: string;
    url: string;
    published: string | null;
    title: string;
  };
};
const post = <T = boolean>(path: string, data: unknown) =>
  api.post<T>("/ai/" + path, data);
export const ai = {
  settings: () => api.get<Settings>("/ai/settings"),
  provider: (data: unknown, save: boolean) =>
    post<{ models: string[] }>(save ? "provider" : "test", data),
  testEnv: (name: Provider) =>
    post<{ models: string[]; source: string }>("test-env/" + name, {}),
  dailyTopics: (data: { category: string; count?: number; provider?: Provider }) =>
    post<{
      provider: string;
      created: { id: number; title: string; category: string }[];
      skipped_duplicates: string[];
    }>("daily-topics", data),
  videoPackage: (data: unknown) =>
    post<{
      script_id: number;
      draft_id: number;
      provider: string;
      language: string;
      template: string;
      aspect_ratio: string;
      title: string;
      description: string;
      instagram_caption: string;
      facebook_caption: string;
      hashtags: string[];
      thumbnail_concept: string;
      hindi_narration: string;
      google_vids_prompt: string;
      scenes: {
        narration: string;
        caption: string;
        visual_query: string;
        storyboard_note: string;
        seconds: number;
      }[];
    }>("video-package", data),
  remove: (name: Provider) => api.delete("/ai/provider/" + name),
  routine: (data: unknown) => post("routine", data),
  generate: (data: unknown) => post<number>("generate", data),
  discover: (data: unknown) => post<number>("discover", data),
  review: (id: number, data: unknown) => post("sources/" + id, data),
  drafts: (offset: number) => api.get<Draft[]>("/ai/drafts", { offset }),
  approve: (id: number, data: unknown) =>
    post("drafts/" + id + "/approve", data),
};
