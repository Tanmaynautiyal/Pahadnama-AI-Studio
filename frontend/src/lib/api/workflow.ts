import { api } from "./client";
export type Options = {
  enabled: boolean;
  categories: string[];
  languages: string[];
  times: string[];
  timezone: string;
  template: string;
  limit: number;
  retries: number;
  seconds: number;
  visuals: number[];
};
type Run = {
  id: number;
  day: string;
  plan: Options & { time: string; subject: string; language: string };
  title: string | null;
  state: string;
  attempts: number;
  due: string;
  video_id: number | null;
  error: string | null;
  seen: boolean;
  research: {
    title: string;
    url: string;
    used?: boolean;
    classification?: string;
  }[];
};
type Delivery = {
  id: number;
  state: string;
  details: {
    title: string;
    name: string;
    platform: string;
    due: string;
    caption: string;
  };
  remote?: string;
  container?: string;
  error?: string;
  seen: boolean;
  url?: string;
  published?: string;
};
export type Overview = {
  options: Options;
  categories: string[];
  runs: Run[];
  meta: boolean;
  accounts: { id: number; name: string; expires: string; platform: string }[];
  deliveries: Delivery[];
};
export type ManualPost = {
  id: number;
  video_id: number;
  video_title: string;
  platform: "youtube" | "instagram" | "facebook" | "x";
  account_name: string;
  caption: string;
  status: "draft" | "scheduled" | "published";
  scheduled_for: string | null;
  published_at: string | null;
  external_post_url: string | null;
};
export type ManualPostsResponse = {
  links: Record<string, string>;
  posts: ManualPost[];
};
const root = "/workflow";
export const workflow = {
  overview: (page: number) => api.get<Overview>(root + "/overview", { page }),
  schedule: (data: Options) => api.post(root + "/schedule", data),
  connect: (platform: string, page: string) =>
    api.post<string>(root + "/connect", { platform, page }),
  disconnect: (id: number) => api.delete(root + "/accounts/" + id),
  approve: (data: unknown) => api.post(root + "/approve", data),
  cancel: (id: number) => api.post(root + "/cancel/" + id),
  seen: () => api.post(root + "/seen"),
  manualPosts: () => api.get<ManualPostsResponse>(root + "/manual-posts"),
  createManualPost: (data: unknown) => api.post(root + "/manual-posts", data),
  updateManualPost: (id: number, data: unknown) =>
    api.patch(root + "/manual-posts/" + id, data),
};
let pending: URLSearchParams | undefined;
if (location.pathname === "/oauth/meta") {
  pending = new URLSearchParams(location.search);
  history.replaceState(null, "", "/#/settings");
}
export function finishConsent() {
  if (!pending) return;
  const params = pending;
  pending = undefined;
  if (!params.get("code") || !params.get("state"))
    return Promise.reject(new Error("Meta authorization cancelled."));
  return api.post<string>(root + "/callback", {
    state: params.get("state"),
    code: params.get("code"),
  });
}
