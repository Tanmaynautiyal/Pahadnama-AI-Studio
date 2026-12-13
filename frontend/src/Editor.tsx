import { human, localDate } from "./lib/workspace";
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "./components/ui/button";
import { Field, Input, Textarea, Select } from "./components/ui/input";
import {
  type Kind,
  type Row,
  useRecords,
  save,
  remove,
  title,
  resources,
} from "./lib/workspace";
import { useAuth } from "./stores/session";

const fields: Record<Kind, string[]> = {
  topics: ["title", "description", "status"],
  "research-sources": ["topic_id", "title", "url", "content"],
  scripts: ["topic_id", "title", "body", "status"],
  videos: ["script_id", "title"],
  "media-assets": ["asset_type", "original_filename", "file_path"],
  "scheduled-posts": [
    "video_id",
    "social_account_id",
    "scheduled_for",
    "caption",
  ],
  "social-accounts": ["platform", "account_name"],
  "generation-jobs": ["job_type", "payload"],
};
const relations: Record<string, Kind> = {
  topic_id: "topics",
  video_id: "videos",
  script_id: "scripts",
  social_account_id: "social-accounts",
};
const options: Record<string, string[]> = {
  topics: ["idea", "researching", "ready", "archived"],
  scripts: ["draft", "review", "approved"],
  asset_type: ["image", "video", "audio", "document"],
  platform: ["youtube", "instagram", "facebook", "x"],
  job_type: ["research", "script", "tts", "video_render"],
  "scheduled-posts": ["draft", "scheduled"],
};
const names: Record<string, string> = {
  topic_id: "Topic",
  video_id: "Video",
  script_id: "Script",
  social_account_id: "Social account",
  body: "Script text",
  scheduled_for: "Publish time (local)",
  file_path: "Existing file path or URL",
  payload: "Instructions",
  original_filename: "File name",
  url: "Source URL",
  description: "Notes (optional)",
  content: "Excerpt (optional)",
};
function Related({ kind, id }: { kind: Kind; id: string }) {
  const q = useRecords(kind);
  if (q.isError)
    return (
      <Button type="button" variant="outline" onClick={() => q.refetch()}>
        Retry loading {resources[kind]}
      </Button>
    );
  return (
    <Select id={id} name={id} required defaultValue="">
      <option value="">
        {q.isLoading
          ? "Loading…"
          : q.data?.length
            ? "Choose a record"
            : "Add a " +
              resources[kind].toLowerCase() +
              " in " +
              (kind === "social-accounts" ? "Settings" : human(kind)) +
              " first"}
      </option>
      {q.data?.map((r) => (
        <option key={r.id} value={r.id}>
          {title(r)} · #{r.id}
        </option>
      ))}
    </Select>
  );
}
export function Editor({
  kind,
  row,
  close,
  date,
}: {
  kind: Kind;
  row?: Row;
  close: () => void;
  date?: string;
}) {
  const { user, hasRole } = useAuth();
  const cache = useQueryClient();
  const [deleting, confirm] = useState(false);
  const write = kind !== "scheduled-posts" && hasRole("admin", "editor");
  const editable = write && (!row || kind !== "generation-jobs");
  const action = useMutation({
    mutationFn: async (data: FormData) => {
      if (deleting && row) return remove(kind, row.id);
      const body: Record<string, unknown> = {};
      for (const [key, v] of data.entries()) {
        let value = String(v).trim();
        if (!value && key !== "description" && key !== "content")
          throw new Error(human(key) + " is required");
        if (key === "scheduled_for") {
          if (row && value === localDate(new Date(String(row[key])))) continue;
          if (Date.parse(value) <= Date.now())
            throw new Error("Choose a future time.");
          value = new Date(value).toISOString();
        }
        body[key] = relations[key] ? Number(value) : value;
      }
      if (!row && ["social-accounts", "generation-jobs"].includes(kind))
        body.user_id = user?.id;
      return save(kind, body, row?.id);
    },
    onSuccess: () => {
      cache.invalidateQueries();
      toast.success(deleting ? "Deleted" : "Saved");
      close();
    },
  });
  if (deleting)
    return (
      <div className="grid gap-5">
        <p>
          Delete this record permanently? Linked records may also be deleted.
        </p>
        <Button
          loading={action.isPending}
          variant="destructive"
          onClick={() => action.mutate(new FormData())}
        >
          Delete permanently
        </Button>
        <Button
          disabled={action.isPending}
          variant="outline"
          onClick={() => confirm(false)}
        >
          Cancel
        </Button>
        {action.error && <p role="alert">{action.error.message}</p>}
      </div>
    );
  const keys = [...fields[kind]];
  if (row && kind === "scheduled-posts") keys.push("status");
  const locked = (key: string) =>
    !!row &&
    (!!relations[key] ||
      ["file_path", "asset_type", "original_filename", "platform"].includes(
        key,
      ));
  return (
    <form
      className="grid gap-4"
      onSubmit={(e) => {
        e.preventDefault();
        action.mutate(new FormData(e.currentTarget));
      }}
    >
      {row && (
        <dl>
          {Object.entries(row)
            .filter(
              ([k, v]) =>
                v != null && (!editable || !keys.includes(k) || locked(k)),
            )
            .map(([k, v]) => (
              <div key={k} className="detail">
                <dt>{human(k)}</dt>
                <dd>{String(v)}</dd>
              </div>
            ))}
        </dl>
      )}
      {editable &&
        keys
          .filter((k) => !locked(k))
          .map((key) => {
            const choices = options[key === "status" ? kind : key];
            const props = {
              id: key,
              name: key,
              required: !["description", "content"].includes(key),
              defaultValue:
                key === "scheduled_for"
                  ? row
                    ? localDate(new Date(String(row[key])))
                    : date
                      ? date + "T12:00"
                      : ""
                  : String(row?.[key] ?? choices?.[0] ?? ""),
            };
            return (
              <Field key={key} htmlFor={key} label={names[key] || human(key)}>
                {relations[key] ? (
                  <Related kind={relations[key]} id={key} />
                ) : choices ? (
                  <Select {...props}>
                    {choices.map((c) => (
                      <option key={c} value={c}>
                        {human(c)}
                      </option>
                    ))}
                  </Select>
                ) : [
                    "description",
                    "body",
                    "payload",
                    "content",
                    "caption",
                  ].includes(key) ? (
                  <Textarea {...props} rows={key === "body" ? 12 : 4} />
                ) : (
                  <Input
                    {...props}
                    type={
                      key === "scheduled_for"
                        ? "datetime-local"
                        : key === "url"
                          ? "url"
                          : "text"
                    }
                  />
                )}
              </Field>
            );
          })}
      {action.error && <div role="alert">{action.error.message}</div>}
      <div className="flex gap-3 justify-end">
        {row && write && (
          <Button
            className="mr-auto"
            type="button"
            disabled={action.isPending}
            variant="outline"
            onClick={() => confirm(true)}
          >
            Delete
          </Button>
        )}
        {editable && keys.some((k) => !locked(k)) && (
          <Button loading={action.isPending}>
            Save {resources[kind].toLowerCase()}
          </Button>
        )}
      </div>
    </form>
  );
}
