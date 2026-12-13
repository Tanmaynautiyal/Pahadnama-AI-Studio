import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Clock3, ExternalLink, ShieldCheck } from "lucide-react";
import { useAuth } from "./stores/session";
import {
  workflow,
  finishConsent,
  type Options,
  type Overview,
} from "./lib/api/workflow";
import { production, type Asset, type Job } from "./lib/api/production";
import { human } from "./lib/workspace";
import { Button } from "./components/ui/button";
import { Input, Select, Textarea } from "./components/ui/input";
import { Card } from "./components/ui/card";
import { Loader, Modal } from "./Studio";
import { ActionForm } from "./components/ActionForm";

function Task({
  children,
  submit,
  label,
}: {
  children?: ReactNode;
  label: string;
  submit: (d: FormData) => Promise<unknown>;
}) {
  return (
    <ActionForm submitLabel={label} onSubmit={submit} className="grid gap-4">
      {children}
    </ActionForm>
  );
}
function Checklist({
  name,
  items,
  values,
}: {
  name: string;
  items: string[];
  values: string[];
}) {
  return (
    <div className="flex flex-wrap gap-3">
      {items.map((v) => (
        <label key={v}>
          <input
            name={name}
            type="checkbox"
            defaultChecked={values.includes(v)}
            value={v}
          />{" "}
          {human(v)}
        </label>
      ))}
    </div>
  );
}
function Schedule({ o, categories }: { o: Options; categories: string[] }) {
  const assets = useQuery({
    queryKey: ["media-assets", "production"],
    queryFn: () => production.all<Asset>("media-assets"),
  });
  return (
    <Card className="p-5 my-5">
      <h2 className="flex gap-2 items-center mb-3">
        <Clock3 />
        Daily production
      </h2>
      <Task
        label="Save automation"
        submit={async (d) => {
          const options = {
            enabled: d.has("enabled"),
            categories: d.getAll("categories").map(String),
            languages: d.getAll("languages").map(String),
            times: String(d.get("times"))
              .split(",")
              .map((s) => s.trim()),
            timezone: String(d.get("timezone")),
            template: String(d.get("template")),
            limit: Number(d.get("limit")),
            retries: Number(d.get("retries")),
            seconds: Number(d.get("seconds")),
            visuals: d.getAll("visuals").map(Number),
          };
          if (!options.categories.length || !options.languages.length)
            throw new Error("Select a category and language.");
          await workflow.schedule(options);
          toast.success("Automation settings saved");
        }}
      >
        <label>
          <input name="enabled" type="checkbox" defaultChecked={o.enabled} />{" "}
          Generate review copies automatically
        </label>
        <p>
          Crossref finds references. Local scripts use approved notes in the
          selected language. Each time creates one slot per language, up to the
          daily cap. Earlier slots today can run immediately.
        </p>
        <b>Rotate subjects</b>
        <Checklist name="categories" items={categories} values={o.categories} />
        <b>Languages</b>
        <Checklist
          name="languages"
          items={["Hindi", "English"]}
          values={o.languages}
        />
        <div className="grid sm:grid-cols-2 gap-3">
          <label>
            Times · comma separated
            <Input
              required
              name="times"
              defaultValue={o.times.join(", ")}
              placeholder="07:00, 17:30"
            />
          </label>
          <label>
            Time zone
            <Input required name="timezone" defaultValue={o.timezone} />
          </label>
          <label>
            Duration in seconds
            <Input
              required
              type="number"
              min={10}
              max={180}
              name="seconds"
              defaultValue={o.seconds}
            />
          </label>
          <label>
            Format
            <Select name="template" defaultValue={o.template}>
              <option value="reel">Vertical reel</option>
              <option value="documentary">Horizontal documentary</option>
            </Select>
          </label>
          <label>
            Daily limit
            <Input
              name="limit"
              type="number"
              min={1}
              max={12}
              defaultValue={o.limit}
              required
            />
          </label>
          <label>
            Retries per job
            <Input
              name="retries"
              type="number"
              min={0}
              max={3}
              defaultValue={o.retries}
              required
            />
          </label>
        </div>
        <b>Approved visual pool</b>
        <p>
          Choose footage appropriate for every selected subject. With no
          selection, file names must include the category. Stock is labeled
          illustrative.
        </p>
        {assets.isLoading ? (
          <Loader />
        ) : assets.isError ? (
          <p role="alert">Library unavailable. Refresh before saving.</p>
        ) : (
          <div className="grid gap-2 max-h-48 overflow-auto">
            {assets.data
              ?.filter((v) => v.provenance?.role === "visual")
              .map((v) => (
                <label key={v.id}>
                  <input
                    type="checkbox"
                    name="visuals"
                    value={v.id}
                    defaultChecked={o.visuals.includes(v.id)}
                  />{" "}
                  {v.original_filename} · {v.provenance?.provider}
                </label>
              ))}
          </div>
        )}
        <p>
          Outputs use offline synthesized speech. No automatic publishing.
          Disabling stops new jobs. Active renders can be cancelled in Video
          Generator.
        </p>
      </Task>
    </Card>
  );
}
function Accounts({ data }: { data: Overview }) {
  return (
    <Card className="p-5 my-5 grid gap-4">
      <h2>Publishing accounts</h2>
      {data.accounts.map((a) => (
        <div
          key={a.id}
          className="flex flex-wrap gap-3 items-center justify-between"
        >
          <div>
            {a.name} · {human(a.platform)}
            <p>Renew before {new Date(a.expires).toLocaleDateString()}</p>
          </div>
          <Task label="Disconnect" submit={() => workflow.disconnect(a.id)} />
        </div>
      ))}
      {data.meta ? (
        <Task
          label="Continue to Meta"
          submit={async (d) => {
            location.assign(
              await workflow.connect(
                String(d.get("platform")),
                String(d.get("page")),
              ),
            );
          }}
        >
          <label>
            Destination
            <Select name="platform">
              <option value="instagram">Professional Instagram account</option>
              <option value="facebook">Facebook Page</option>
            </Select>
          </label>
          <label>
            Facebook Page ID
            <Input name="page" pattern="[0-9]+" required />
          </label>
          <p>
            Reconnect here to renew consent. Only use accounts you are eligible
            and authorized to manage.
          </p>
        </Task>
      ) : (
        <p>
          Meta publishing is off. Eligible accounts require an approved
          application, HTTPS callback and verified permissions.
        </p>
      )}
      <p>
        YouTube is export only. Download the MP4, cover and subtitles in{" "}
        <Link className="link" to="/videos">
          Video Generator
        </Link>
        .
      </p>
    </Card>
  );
}
function Approval({ data }: { data: Overview }) {
  const jobs = useQuery({
    queryKey: ["videos", "production"],
    queryFn: () => production.all<Job>("videos"),
  });
  const [id, set] = useState(""),
    [url, show] = useState(""),
    [account, choose] = useState("");
  const job = jobs.data?.find((j) => String(j.id) === id);
  const target = data.accounts.find((a) => String(a.id) === account);
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url],
  );
  if (!data.meta || !data.accounts.length)
    return (
      <p className="my-5">
        Publishing is unavailable until an eligible account is authorized in{" "}
        <Link className="link" to="/settings">
          Settings
        </Link>
        .
      </p>
    );
  return (
    <Card className="p-5 my-5">
      <h2 className="mb-3 flex items-center gap-2">
        <ShieldCheck />
        Review before delivery
      </h2>
      <Task
        label="Approve public delivery"
        submit={async (d) => {
          if (!job || !target || !url)
            throw new Error(
              "Load the final preview and choose a destination first.",
            );
          if (
            !confirm(
              "Authorize public publication to " +
                target.name +
                " at " +
                String(d.get("due")) +
                " local time?",
            )
          )
            return;
          await workflow.approve({
            video_id: job.id,
            account_id: target.id,
            caption: d.get("caption"),
            title: d.get("title"),
            cover_ms: Number(d.get("cover") || 0),
            due: new Date(String(d.get("due"))).toISOString(),
            audience: "public",
            synthetic: d.has("synthetic"),
            approved: d.has("approved"),
          });
          toast.success("Approved for scheduled delivery");
          set("");
          show("");
        }}
      >
        <label>
          Completed reel
          <Select
            required
            value={id}
            onChange={(e) => {
              set(e.target.value);
              show("");
            }}
          >
            <option value="">Choose a video</option>
            {jobs.data
              ?.filter(
                (j) =>
                  j.status === "completed" &&
                  j.render_spec?.plan.template === "reel",
              )
              .map((j) => (
                <option value={j.id} key={j.id}>
                  {j.title}
                </option>
              ))}
          </Select>
        </label>
        {id && (
          <Button
            type="button"
            variant="outline"
            onClick={async () => {
              try {
                show(
                  URL.createObjectURL(
                    await production.file("/jobs/" + id + "/video"),
                  ),
                );
              } catch (e) {
                toast.error((e as Error).message);
              }
            }}
          >
            Load final preview
          </Button>
        )}
        {url && <video controls src={url} className="max-h-96 w-full" />}
        <label>
          Destination
          <Select
            required
            value={account}
            onChange={(e) => choose(e.target.value)}
          >
            <option value="">Choose account</option>
            {data.accounts.map((a) => (
              <option value={a.id} key={a.id}>
                {human(a.platform)} · {a.name}
              </option>
            ))}
          </Select>
        </label>
        <label>
          Title
          <Input
            key={id}
            name="title"
            required
            defaultValue={job?.title}
            maxLength={100}
          />
        </label>
        <label>
          Caption or description
          <Textarea name="caption" maxLength={2200} required />
        </label>
        <label>
          Send at · device local time
          <Input name="due" type="datetime-local" required />
        </label>
        {target?.platform === "instagram" && (
          <label>
            Cover frame in milliseconds
            <Input name="cover" type="number" min={0} defaultValue={0} />
          </label>
        )}
        {target?.platform === "facebook" && (
          <label>
            <input
              type="checkbox"
              name="synthetic"
              defaultChecked={!!job?.render_spec?.voice}
            />{" "}
            Disclose AI-generated or edited media on Facebook
          </label>
        )}
        <p>
          Public reel. Instagram also shares to the feed. Destination settings
          govern reuse and remixing. The worker sends the approved file when
          due. Offline periods can delay delivery.
        </p>
        <label>
          <input type="checkbox" name="approved" required /> I reviewed this
          video, the evidence, audio rights, disclosures and caption and
          authorize this public post.
        </label>
      </Task>
    </Card>
  );
}
export function Alerts() {
  const [open, set] = useState(false);
  const q = useQuery({
    queryKey: ["workflow", 1],
    queryFn: () => workflow.overview(1),
    refetchInterval: 30000,
    retry: false,
  });
  const rows = [...(q.data?.runs || []), ...(q.data?.deliveries || [])].filter(
    (v) => v.error && !v.seen,
  );
  if (!rows.length) return null;
  return (
    <>
      <Button variant="outline" size="sm" onClick={() => set(true)}>
        {rows.length} alerts
      </Button>
      {open && (
        <Modal name="Job alerts" close={() => set(false)}>
          {rows.map((r, i) => (
            <p key={i} className="my-3">
              {"plan" in r ? r.plan.subject : r.details.title} · {r.error}
            </p>
          ))}
          <Task
            label="Mark seen"
            submit={async () => {
              await workflow.seen();
              set(false);
            }}
          />
        </Modal>
      )}
    </>
  );
}
function ManualPublishingTracker({ edit }: { edit: boolean }) {
  const manual = useQuery({
    queryKey: ["manual-posts"],
    queryFn: workflow.manualPosts,
  });
  const videos = useQuery({
    queryKey: ["videos", "manual-publish"],
    queryFn: () => production.all<Job>("videos"),
  });
  const [urlDrafts, setUrlDrafts] = useState<Record<number, string>>({});
  const client = useQueryClient();

  return (
    <Card className="p-5 my-5 grid gap-4">
      <div>
        <h2>Manual Publishing &amp; URL Tracker</h2>
        <p className="text-xs text-muted-foreground mt-1">
          Open official platform studios manually, track status, and store
          published URLs. No automatic publishing is performed.
        </p>
      </div>

      {manual.data?.links && (
        <div className="flex flex-wrap gap-2">
          {Object.entries(manual.data.links).map(([plat, href]) => (
            <a
              key={plat}
              href={href}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border text-xs font-medium hover:bg-muted"
            >
              Open {human(plat)} <ExternalLink size={12} />
            </a>
          ))}
        </div>
      )}

      {edit && (
        <Task
          label="Track manual post"
          submit={async (d) => {
            const urlVal = String(d.get("external_post_url") || "").trim();
            const schedVal = String(d.get("scheduled_for") || "").trim();
            await workflow.createManualPost({
              video_id: Number(d.get("video_id")),
              platform: String(d.get("platform")),
              status: String(d.get("status")),
              caption: String(d.get("caption")),
              scheduled_for: schedVal
                ? new Date(schedVal).toISOString()
                : undefined,
              external_post_url: urlVal || undefined,
            });
            toast.success("Manual post recorded");
          }}
        >
          <div className="grid sm:grid-cols-3 gap-3">
            <label>
              Video
              <Select name="video_id" required>
                <option value="">Select video</option>
                {(videos.data || []).map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.title} · #{v.id}
                  </option>
                ))}
              </Select>
            </label>
            <label>
              Platform
              <Select name="platform" defaultValue="youtube">
                <option value="youtube">YouTube</option>
                <option value="instagram">Instagram</option>
                <option value="facebook">Facebook</option>
                <option value="x">X</option>
              </Select>
            </label>
            <label>
              Status
              <Select name="status" defaultValue="draft">
                <option value="draft">Draft</option>
                <option value="scheduled">Scheduled</option>
                <option value="published">Published</option>
              </Select>
            </label>
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <label>
              Scheduled time (optional)
              <Input type="datetime-local" name="scheduled_for" />
            </label>
            <label>
              Published URL (optional)
              <Input
                type="url"
                name="external_post_url"
                placeholder="https://youtube.com/shorts/..."
              />
            </label>
          </div>
          <label>
            Caption / Notes
            <Textarea name="caption" rows={2} required />
          </label>
        </Task>
      )}

      <div className="grid gap-3">
        {(manual.data?.posts || []).map((p) => (
          <div key={p.id} className="border rounded-lg p-3 grid gap-2 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <strong>
                {p.video_title} · {human(p.platform)}
              </strong>
              <span className="badge">{human(p.status)}</span>
            </div>
            <p className="text-muted-foreground">{p.caption}</p>
            {p.external_post_url && (
              <a
                href={p.external_post_url}
                target="_blank"
                rel="noreferrer"
                className="link inline-flex items-center gap-1 w-fit"
              >
                {p.external_post_url} <ExternalLink size={12} />
              </a>
            )}
            {edit && p.status !== "published" && (
              <div className="flex flex-wrap gap-2 items-center pt-1">
                <Input
                  type="url"
                  placeholder="Paste published URL (https://...)"
                  value={urlDrafts[p.id] ?? p.external_post_url ?? ""}
                  onChange={(e) =>
                    setUrlDrafts((prev) => ({
                      ...prev,
                      [p.id]: e.target.value,
                    }))
                  }
                  className="flex-1 min-w-48"
                />
                <Button
                  type="button"
                  size="sm"
                  onClick={async () => {
                    try {
                      await workflow.updateManualPost(p.id, {
                        status: "published",
                        external_post_url: urlDrafts[p.id]?.trim() || undefined,
                      });
                      toast.success("Marked as published");
                      client.invalidateQueries({ queryKey: ["manual-posts"] });
                    } catch (err) {
                      toast.error((err as Error).message);
                    }
                  }}
                >
                  Save URL &amp; Mark Published
                </Button>
              </div>
            )}
          </div>
        ))}
      </div>
    </Card>
  );
}

export default function Workflow({ settings = false }: { settings?: boolean }) {
  const [page, go] = useState(1);
  const edit = useAuth().hasRole("editor", "admin");
  const q = useQuery({
    queryKey: ["workflow", page],
    queryFn: () => workflow.overview(page),
    refetchInterval: 15000,
  });
  const client = useQueryClient();
  useEffect(() => {
    finishConsent()
      ?.then((name) => {
        toast.success("Connected " + name);
        client.invalidateQueries();
      })
      .catch((e) => toast.error(e.message));
  }, [client]);
  if (!q.data)
    return q.isError ? (
      <Button onClick={() => q.refetch()}>Retry workflow</Button>
    ) : (
      <Loader />
    );
  const data = q.data;
  if (settings)
    return edit ? (
      <>
        <Schedule o={data.options} categories={data.categories} />
        <Accounts data={data} />
      </>
    ) : (
      <p className="mb-5">
        Editor access is required for automation and account connections.
      </p>
    );
  return (
    <>
      <h1>Publishing</h1>
      <ManualPublishingTracker edit={edit} />
      {edit ? (
        <Approval data={data} />
      ) : (
        <p className="my-4">Editor access is required to approve posts.</p>
      )}
      <h2>Delivery history</h2>
      {!data.deliveries.length && <p>No approved posts yet.</p>}
      {data.deliveries.map((d) => (
        <Card key={d.id} className="grid gap-2 my-3 p-5 break-words">
          <strong>
            {d.details.name} · {d.details.title}
          </strong>
          <p>
            {human(d.state)} · {new Date(d.details.due).toLocaleString()}
          </p>
          <p>{d.details.caption}</p>
          {d.container && <p>Upload ID {d.container}</p>}
          {d.remote && <p>Video ID {d.remote}</p>}
          {d.url && (
            <a className="link" href={d.url} target="_blank" rel="noreferrer">
              View published post
            </a>
          )}
          {d.error && <p role="alert">{d.error}</p>}
          {edit && d.state === "approved" && (
            <Task
              label="Cancel delivery"
              submit={() => workflow.cancel(d.id)}
            />
          )}
        </Card>
      ))}
      <h2 className="mt-7">Generation history</h2>
      <Link to="/settings" className="link">
        Automation settings →
      </Link>
      {!data.runs.length && <p className="mt-3">No generation history yet.</p>}
      {data.runs.slice(0, 15).map((r) => (
        <Card key={r.id} className="grid gap-2 p-5 my-3 break-words">
          <strong>
            {r.title || human(r.plan.subject)} · {r.plan.language}
          </strong>
          <p>
            {r.day} · {r.plan.time} {r.plan.timezone} · {r.plan.seconds}s ·{" "}
            {human(r.state)} · Attempt {r.attempts}
          </p>
          {r.error && <p role="alert">{r.error}</p>}
          {r.state === "retry" && (
            <p>Next attempt {new Date(r.due).toLocaleString()}</p>
          )}
          {r.video_id && (
            <Link to="/videos" className="link">
              View render #{r.video_id}
            </Link>
          )}
          {r.research.map((ref) => (
            <a
              key={ref.url + String(ref.used)}
              className="link"
              href={ref.url}
              target="_blank"
              rel="noreferrer"
            >
              {ref.used
                ? "Reviewed evidence · " + ref.classification
                : "Unverified reference"}{" "}
              · {ref.title}
            </a>
          ))}
        </Card>
      ))}
      <div className="flex gap-2 mt-4">
        {page > 1 && <Button onClick={() => go(page - 1)}>Newer</Button>}
        {data.runs.length > 15 && (
          <Button onClick={() => go(page + 1)}>Older</Button>
        )}
      </div>
    </>
  );
}
