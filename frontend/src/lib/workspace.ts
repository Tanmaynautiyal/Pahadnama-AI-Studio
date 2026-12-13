import { api, apiList } from "./api/client";
import { useQuery } from "@tanstack/react-query";
export const resources = {
  topics: "Topic",
  "research-sources": "Source",
  scripts: "Script",
  videos: "Video",
  "media-assets": "Asset",
  "scheduled-posts": "Post",
  "social-accounts": "Account",
  "generation-jobs": "Request",
};
export type Kind = keyof typeof resources;
export type Row = {
  id: number;
  updated_at: string;
  [key: string]: string | number | boolean | null;
};
export const kinds = Object.keys(resources) as Kind[];
export const title = (r: Row) =>
  String(
    r.title ||
      r.original_filename ||
      r.file_path ||
      r.account_name ||
      r.caption ||
      r.job_type ||
      r.url ||
      "Post #" + r.id,
  );
export const stage = (r: Row) => String(r.status || r.platform);
export function useRecords(kind: Kind) {
  return useQuery({
    queryKey: [kind],
    queryFn: async () => {
      const rows: Row[] = [];
      for (let page = 1; ; page++) {
        const result = await apiList<Row>("/" + kind, { page, page_size: 100 });
        rows.push(...result.items);
        if (page >= result.meta.total_pages) break;
      }
      return rows.sort(
        (a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at),
      );
    },
  });
}
export function save(kind: Kind, body: Record<string, unknown>, id?: number) {
  return id
    ? api.patch("/" + kind + "/" + id, body)
    : api.post("/" + kind, body);
}
export function remove(kind: Kind, id: number) {
  return api.delete("/" + kind + "/" + id);
}
export const human = (s: string) =>
  s.charAt(0).toUpperCase() + s.slice(1).replaceAll("_", " ");
export function localDate(d: Date) {
  return new Date(+d - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}
