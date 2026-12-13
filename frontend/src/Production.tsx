import { useEffect, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowUp,
  Copy,
  Download,
  ExternalLink,
  Film,
  Plus,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { toast } from "sonner";
import { Link } from "react-router-dom";
import {
  production as service,
  type Config,
  type Asset,
  type Scene,
  type Job,
} from "./lib/api/production";
import { Button } from "./components/ui/button";
import { Input, Select, Textarea } from "./components/ui/input";
import { Card } from "./components/ui/card";
import { Loader, Modal } from "./Studio";
import { human, useRecords } from "./lib/workspace";
import { useAuth } from "./stores/session";
import { ActionForm } from "./components/ActionForm";

function Action({
  run,
  children,
  mutate = false,
}: {
  run: () => Promise<unknown>;
  children: ReactNode;
  mutate?: boolean;
}) {
  const [busy, set] = useState(false);
  const client = useQueryClient();
  return (
    <Button
      type="button"
      size="sm"
      variant="outline"
      loading={busy}
      onClick={async () => {
        set(true);
        try {
          await run();
          if (mutate) client.invalidateQueries();
        } catch (e) {
          toast.error((e as Error).message);
        } finally {
          set(false);
        }
      }}
    >
      {children}
    </Button>
  );
}
function FileTools({
  path,
  type,
  name,
}: {
  path: string;
  type: string;
  name: string;
}) {
  const [url, set] = useState("");
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url],
  );
  return (
    <div className="flex gap-2 flex-wrap">
      {type !== "subtitles" && (
        <Action
          run={async () => set(URL.createObjectURL(await service.file(path)))}
        >
          Preview
        </Action>
      )}
      <Action
        run={async () => {
          const blob = await service.file(path);
          const a = document.createElement("a");
          a.href = URL.createObjectURL(blob);
          a.download = name;
          a.click();
          setTimeout(() => URL.revokeObjectURL(a.href), 30000);
        }}
      >
        <Download />
        {type === "subtitles"
          ? "SRT"
          : type === "thumbnail"
            ? "Cover"
            : "Download"}
      </Action>
      {url && (
        <Modal name="Preview" close={() => set("")}>
          {type === "video" ? (
            <video controls className="max-h-[65vh] w-full" src={url} />
          ) : type === "audio" ? (
            <audio controls className="w-full" src={url} />
          ) : (
            <img alt={name} src={url} className="max-h-[65vh] mx-auto" />
          )}
        </Modal>
      )}
    </div>
  );
}
function Submit({
  children,
  save,
  label,
}: {
  children: ReactNode;
  save: (data: FormData) => Promise<void>;
  label: string;
}) {
  return (
    <ActionForm submitLabel={label} onSubmit={save} className="grid gap-4 my-4">
      {children}
    </ActionForm>
  );
}
function UploadForm({ close }: { close: () => void }) {
  return (
    <Submit
      label="Save to library"
      save={async (data) => {
        await service.upload(data);
        toast.success("File added");
        close();
      }}
    >
      <label>
        Use
        <Select name="role">
          <option value="visual">Original footage or photograph</option>
          <option value="music">Licensed music</option>
          <option value="narration">Recorded narration</option>
          <option value="logo">Brand logo</option>
        </Select>
      </label>
      <label>
        File · up to 250 MB
        <Input
          className="py-2"
          name="file"
          type="file"
          accept=".jpg,.jpeg,.png,.mp4,.mov,.mp3,.wav"
          required
        />
      </label>
      <label>
        Ownership or license reference
        <Input
          name="rights"
          required
          minLength={3}
          maxLength={400}
          placeholder="Creator, source or license ID"
        />
      </label>
      <label>
        <input name="confirmed" value="true" type="checkbox" required /> I have
        rights for this use. Footage is original, accurately identified and not
        AI-generated.
      </label>
    </Submit>
  );
}
function StockSearch({ cfg }: { cfg: Config }) {
  const [params, set] = useState({
    provider: cfg.pexels ? "pexels" : "pixabay",
    kind: "video",
    q: "",
    page: 1,
  });
  const result = useQuery({
    queryKey: ["stock", params],
    queryFn: () =>
      service.search(params.provider, params.kind, params.q, params.page),
    enabled: !!params.q,
    retry: false,
    refetchOnWindowFocus: false,
  });
  if (!cfg.pexels && !cfg.pixabay)
    return (
      <p>
        Stock search needs PEXELS_API_KEY or PIXABAY_API_KEY in the backend .env
        file.
      </p>
    );
  return (
    <Card className="p-5 my-4">
      <h2>Illustrative stock</h2>
      <p>
        These previews are search matches. They do not verify a filming
        location.
      </p>
      <form
        className="flex flex-wrap gap-2 my-4"
        onSubmit={(e) => {
          e.preventDefault();
          const d = new FormData(e.currentTarget);
          set({
            provider: String(d.get("provider")),
            kind: String(d.get("kind")),
            q: String(d.get("q")),
            page: 1,
          });
        }}
      >
        <Select name="provider" aria-label="Stock provider" className="w-auto">
          {cfg.pexels && <option value="pexels">Pexels</option>}
          {cfg.pixabay && <option value="pixabay">Pixabay</option>}
          <option value="wikimedia">Wikimedia Commons (Photos)</option>
        </Select>
        <Select name="kind" aria-label="Media type" className="w-auto">
          <option value="video">Clips</option>
          <option value="image">Photos</option>
        </Select>
        <Input
          name="q"
          aria-label="Stock query"
          className="flex-1 min-w-40"
          placeholder="Search stock"
          required
          minLength={2}
          maxLength={80}
        />
        <Button loading={result.isFetching}>Search</Button>
      </form>
      {result.error && <div role="alert">{result.error.message}</div>}
      {result.data && (
        <>
          <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-4">
            {result.data.results.map((v, i) => (
              <div key={v.key}>
                <img
                  loading="lazy"
                  referrerPolicy="no-referrer"
                  className="aspect-video w-full rounded-lg object-cover"
                  src={v.preview}
                  alt="Illustrative stock preview"
                />
                <div className="my-2 break-words">
                  <a
                    href={v.url}
                    target="_blank"
                    rel="noreferrer"
                    className="link"
                  >
                    {v.author} · {human(v.provider)}
                  </a>{" "}
                  ·{" "}
                  <a
                    className="underline"
                    href={v.license}
                    target="_blank"
                    rel="noreferrer"
                  >
                    License
                  </a>
                </div>
                <Action
                  mutate
                  run={async () => {
                    await service.import(result.data.cache, i);
                    toast.success("Available in library");
                  }}
                >
                  Add to library
                </Action>
              </div>
            ))}
          </div>
          {!result.data.results.length && <p>No matches.</p>}
          <div className="flex gap-2 mt-3">
            <Button
              disabled={params.page === 1}
              onClick={() => set({ ...params, page: params.page - 1 })}
            >
              Previous
            </Button>
            <Button
              disabled={!result.data.results.length || params.page === 20}
              onClick={() => set({ ...params, page: params.page + 1 })}
            >
              Next
            </Button>
          </div>
        </>
      )}
    </Card>
  );
}
function List<T extends { id: number }>({
  items,
  filters,
  draw,
}: {
  items: T[];
  filters: string[];
  draw: (v: T) => ReactNode;
}) {
  const [text, set] = useState(""),
    [role, choose] = useState(""),
    [page, go] = useState(0);
  const filtered = items.filter((v) => {
    const row = v as unknown as Asset & Job;
    return (
      (!role || (row.status || row.provenance?.role) === role) &&
      [
        row.title,
        row.original_filename,
        row.provenance?.author,
        row.provenance?.provider,
        row.file_path,
      ]
        .join(" ")
        .toLowerCase()
        .includes(text.toLowerCase())
    );
  });
  const index = Math.min(page, Math.max(0, Math.ceil(filtered.length / 8) - 1));
  return (
    <>
      <div className="flex gap-2 my-5">
        <Input
          type="search"
          aria-label="Search records"
          placeholder="Search"
          value={text}
          onChange={(e) => {
            set(e.target.value);
            go(0);
          }}
        />
        <Select
          aria-label="Filter records"
          className="w-auto max-w-[48%]"
          value={role}
          onChange={(e) => {
            choose(e.target.value);
            go(0);
          }}
        >
          <option value="">All</option>
          {filters.map((f) => (
            <option key={f} value={f}>
              {human(f)}
            </option>
          ))}
        </Select>
      </div>
      <div className="grid gap-3">
        {filtered.slice(index * 8, index * 8 + 8).map((v) => (
          <Card key={v.id} className="p-5 grid gap-3 min-w-0 break-words">
            {draw(v)}
          </Card>
        ))}
      </div>
      {!filtered.length && <p>No matching records.</p>}
      {filtered.length > 8 && (
        <div className="flex gap-2 items-center my-4">
          <Button disabled={!index} onClick={() => go(index - 1)}>
            Previous
          </Button>
          {index + 1} / {Math.ceil(filtered.length / 8)}
          <Button
            disabled={(index + 1) * 8 >= filtered.length}
            onClick={() => go(index + 1)}
          >
            Next
          </Button>
        </div>
      )}
    </>
  );
}
function Remove({ id, kind }: { id: number; kind: string }) {
  return (
    <Action
      mutate
      run={async () => {
        if (
          confirm(
            "Permanently delete this record, its file and any dependent records?",
          )
        )
          await service.remove(kind, id);
      }}
    >
      <Trash2 /> Delete
    </Action>
  );
}
function Source({ v }: { v: Asset["provenance"] }) {
  if (!v) return <p>Legacy record · file unavailable</p>;
  return (
    <p className="break-words">
      {v.attribution} ·{" "}
      {v.provider === "original" ? (
        v.rights
      ) : (
        <>
          <a className="link" href={v.url} target="_blank" rel="noreferrer">
            {v.author} · {human(v.provider)}
          </a>{" "}
          ·{" "}
          <a
            className="underline"
            href={v.license}
            target="_blank"
            rel="noreferrer"
          >
            License
          </a>
        </>
      )}
    </p>
  );
}
function Library({
  assets,
  cfg,
  edit,
}: {
  assets: Asset[];
  cfg: Config;
  edit: boolean;
}) {
  const [open, toggle] = useState(false);
  return (
    <>
      <div className="flex items-center justify-between gap-3 flex-wrap mb-4">
        <h1>Media Library</h1>
        {edit && (
          <Button onClick={() => toggle(true)}>
            <Upload />
            Upload
          </Button>
        )}
      </div>
      {open && (
        <Modal name="Upload media" close={() => toggle(false)}>
          <UploadForm close={() => toggle(false)} />
        </Modal>
      )}
      {edit && <StockSearch cfg={cfg} />}
      <List
        items={assets}
        filters={["visual", "music", "narration", "logo"]}
        draw={(a) => (
          <>
            <strong>{a.original_filename || a.file_path}</strong>
            <p>
              {a.provenance?.role} · {a.asset_type}{" "}
              {a.duration_seconds
                ? " · " + a.duration_seconds.toFixed(2) + " s"
                : ""}
            </p>
            <Source v={a.provenance} />
            <div className="flex gap-2 flex-wrap">
              {a.provenance && (
                <FileTools
                  path={"/media/" + a.id}
                  type={a.asset_type}
                  name={
                    a.original_filename?.includes(".")
                      ? a.original_filename
                      : a.file_path
                  }
                />
              )}
              {edit && <Remove kind="media-assets" id={a.id} />}
            </div>
          </>
        )}
      />
    </>
  );
}
function Composer({ cfg, assets }: { cfg: Config; assets: Asset[] }) {
  const scripts = useRecords("scripts");
  const [language, voice] = useState("");
  const [script, select] = useState("");
  const [scenes, set] = useState<Scene[]>([
    { visual: 0, caption: "", narration: null, seconds: 4 },
  ]);
  const change = (i: number, patch: Partial<Scene>) =>
    set(scenes.map((s, n) => (n === i ? { ...s, ...patch } : s)));
  const move = (i: number, d: number) => {
    const next = [...scenes];
    [next[i], next[i + d]] = [next[i + d], next[i]];
    set(next);
  };
  const options = (role: string) =>
    assets
      .filter((a) => a.provenance?.role === role)
      .map((a) => (
        <option key={a.id} value={a.id}>
          {a.original_filename} · {a.provenance?.provider}
        </option>
      ));
  if (!options("visual").length)
    return (
      <Card className="p-5 my-5">
        Add original footage or illustrative stock in the{" "}
        <Link className="link" to="/media-assets">
          Media Library
        </Link>{" "}
        to begin.
      </Card>
    );
  return (
    <Card className="p-5 my-5">
      <h2>Build your sequence</h2>
      <Submit
        label="Queue render"
        save={async (d) => {
          await service.queue({
            title: d.get("title"),
            template: d.get("template"),
            transition: d.get("transition"),
            intro: d.get("intro"),
            outro: d.get("outro"),
            logo: Number(d.get("logo")) || null,
            music: Number(d.get("music")) || null,
            music_volume: Number(d.get("volume")) / 100,
            language: language || null,
            script_id: Number(script) || null,
            scenes,
          });
          toast.success("Render queued");
        }}
      >
        <label>
          Video title
          <Input name="title" maxLength={120} required />
        </label>
        <div className="grid sm:grid-cols-2 gap-3">
          <label>
            Template
            <Select name="template">
              {Object.entries(cfg.templates).map(([k, v]) => (
                <option key={k} value={k}>
                  {human(k)} · {v.join(" × ")}
                </option>
              ))}
            </Select>
          </label>
          <label>
            Transition
            <Select name="transition">
              <option value="fade">Fade through black</option>
              <option value="cut">Cut</option>
            </Select>
          </label>
          <label>
            Opening card
            <Input
              name="intro"
              maxLength={110}
              placeholder="Optional · 2 seconds"
            />
          </label>
          <label>
            Closing card
            <Input
              name="outro"
              maxLength={110}
              placeholder="Optional · 2 seconds"
            />
          </label>
          <label>
            Logo
            <Select name="logo">
              <option value="">None</option>
              {options("logo")}
            </Select>
          </label>
          <label>
            Music
            <Select name="music">
              <option value="">None</option>
              {options("music")}
            </Select>
          </label>
          <label>
            Music level (%)
            <Input
              type="number"
              name="volume"
              defaultValue={12}
              min={0}
              max={40}
            />
          </label>
          <label>
            Narration
            <Select value={language} onChange={(e) => voice(e.target.value)}>
              <option value="">Recorded or silent</option>
              {Object.entries(cfg.voices).map(([code, v]) => (
                <option key={code} value={code} disabled={!v}>
                  {code === "hi-IN" ? "Hindi" : "English"} ·{" "}
                  {v?.name || "Not configured"}
                </option>
              ))}
            </Select>
          </label>
        </div>
        {language ? (
          <p>
            Google Cloud receives scene text for synthesis and may charge for
            use.{" "}
            {cfg.voices[language]?.commercial
              ? "Rights review recorded."
              : "Preview only · commercial rights review required."}
          </p>
        ) : (
          <p>
            Configure Google voices in the server environment or add recorded
            narration in Media Library.
          </p>
        )}
        <label>
          Script reference
          <Select value={script} onChange={(e) => select(e.target.value)}>
            <option value="">No script</option>
            {scripts.data?.map((row) => (
              <option key={row.id} value={row.id}>
                {String(row.title)}
              </option>
            ))}
          </Select>
        </label>
        {script && (
          <p className="whitespace-pre-wrap max-h-48 overflow-auto">
            {String(
              scripts.data?.find((r) => String(r.id) === script)?.body || "",
            )}
          </p>
        )}
        <p>
          One caption per scene. Narration sets the exact scene length. Short
          clips loop silently. Stock scenes carry a permanent illustrative
          label.
        </p>
        {scenes.map((s, i) => (
          <div
            key={i}
            className="grid gap-3 p-4 bg-background rounded-lg min-w-0"
          >
            <div className="flex items-center gap-2">
              <strong className="mr-auto">Scene {i + 1}</strong>
              {[-1, 1].map((d) => (
                <Button
                  type="button"
                  key={d}
                  size="icon"
                  variant="outline"
                  aria-label={d < 0 ? "Move up" : "Move down"}
                  disabled={!scenes[i + d]}
                  onClick={() => move(i, d)}
                >
                  {d === 1 ? <ArrowDown /> : <ArrowUp />}
                </Button>
              ))}
              <Button
                type="button"
                size="icon"
                variant="outline"
                aria-label="Remove scene"
                disabled={scenes.length === 1}
                onClick={() => set(scenes.filter((_, n) => n !== i))}
              >
                <Trash2 />
              </Button>
            </div>
            <label>
              Visual
              <Select
                required
                value={s.visual || ""}
                onChange={(e) => change(i, { visual: Number(e.target.value) })}
              >
                <option value="">Choose media</option>
                {options("visual")}
              </Select>
            </label>
            <label>
              Caption and voice text
              <Textarea
                required={!!language || !!s.narration}
                maxLength={180}
                value={s.caption}
                onChange={(e) => change(i, { caption: e.target.value })}
              />
            </label>
            <label>
              Recording
              <Select
                value={s.narration || ""}
                onChange={(e) =>
                  change(i, { narration: Number(e.target.value) || null })
                }
              >
                <option value="">
                  {language ? "Use synthetic voice" : "None"}
                </option>
                {options("narration")}
              </Select>
            </label>
            {!s.narration && !language && (
              <label>
                Seconds
                <Input
                  type="number"
                  required
                  min={1}
                  max={60}
                  step={0.1}
                  value={s.seconds || ""}
                  onChange={(e) =>
                    change(i, { seconds: Number(e.target.value) })
                  }
                />
              </label>
            )}
          </div>
        ))}
        <Button
          type="button"
          variant="outline"
          disabled={scenes.length >= 60}
          onClick={() =>
            set([
              ...scenes,
              { visual: 0, narration: null, seconds: 4, caption: "" },
            ])
          }
        >
          <Plus />
          Add scene
        </Button>
      </Submit>
    </Card>
  );
}
function Jobs({ edit }: { edit: boolean }) {
  const jobs = useQuery({
    queryKey: ["videos", "production"],
    queryFn: () => service.all<Job>("videos"),
    refetchInterval: (q) =>
      q.state.data?.some(
        (j) => j.render_spec && ["queued", "rendering"].includes(j.status),
      )
        ? 2000
        : false,
  });
  if (jobs.isError)
    return <Button onClick={() => jobs.refetch()}>Retry loading jobs</Button>;
  return (
    <>
      <h2 className="flex items-center gap-2">
        <Film />
        Render queue
      </h2>
      {jobs.isLoading ? (
        <Loader />
      ) : (
        <List
          items={jobs.data || []}
          filters={["queued", "rendering", "completed", "cancelled", "failed"]}
          draw={(j) => {
            const base = "/jobs/" + j.id + "/",
              active = ["queued", "rendering"].includes(j.status);
            return (
              <>
                <strong>
                  {j.title} · {human(j.status)}
                </strong>
                {j.render_spec ? (
                  <>
                    <p>
                      {human(j.render_spec.plan.template)} · {j.progress}%{" "}
                      {j.duration_seconds
                        ? " · " + j.duration_seconds.toFixed(2) + " s"
                        : ""}
                    </p>
                    <progress
                      className="w-full accent-primary"
                      value={j.progress}
                      max={100}
                    />
                    {j.error_message && (
                      <div role="alert">{j.error_message}</div>
                    )}
                    {j.render_spec.voice && !j.render_spec.voice.commercial && (
                      <p>Preview only · voice rights pending</p>
                    )}
                    <details>
                      <summary className="cursor-pointer">
                        Credits & usage rights
                      </summary>
                      {Object.entries(j.render_spec.credits).map(([k, v]) => (
                        <Source key={k} v={v} />
                      ))}
                      {j.render_spec.voice && (
                        <a
                          href={j.render_spec.voice.terms}
                          className="link"
                          target="_blank"
                          rel="noreferrer"
                        >
                          {j.render_spec.voice.name} terms
                        </a>
                      )}
                    </details>
                    <div className="flex flex-wrap gap-2">
                      {j.status === "completed"
                        ? ["video", "thumbnail", "subtitles"].map((type, i) => (
                            <FileTools
                              key={type}
                              type={type}
                              path={base + type}
                              name={
                                "pahadnama-" +
                                j.id +
                                [".mp4", ".jpg", ".srt"][i]
                              }
                            />
                          ))
                        : edit && (
                            <Action
                              mutate
                              run={() =>
                                service.control(
                                  j.id,
                                  active ? "cancel" : "retry",
                                )
                              }
                            >
                              {active ? "Cancel" : "Retry"}
                            </Action>
                          )}
                      {edit && !active && <Remove id={j.id} kind="videos" />}
                    </div>
                  </>
                ) : (
                  <p>Legacy record · no render plan</p>
                )}
              </>
            );
          }}
        />
      )}
    </>
  );
}
function GoogleVidsPanel() {
  const [promptText, setPromptText] = useState(
    "Create a 45-second 9:16 vertical reel about Uttarakhand's Himalayan heritage. Use forest green and warm ivory title cards, slow aerial mountain pans, calm ambient music, and clear Hindi/English subtitles.",
  );
  const [uploadOpen, setUploadOpen] = useState(false);

  return (
    <Card className="p-5 my-5 grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2">
            <Sparkles size={20} className="text-primary" />
            Google Vids Workflow
          </h2>
          <p className="text-xs text-muted-foreground mt-1">
            Paste or edit your prompt (or generate one in AI Studio), open
            Google Vids to generate the video, then upload your finished MP4
            here for preview and publishing.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={async () => {
              await navigator.clipboard.writeText(promptText);
              toast.success("Google Vids prompt copied");
            }}
          >
            <Copy size={14} /> Copy Prompt
          </Button>
          <a
            href="https://vids.new"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-primary text-primary-foreground text-xs font-medium hover:opacity-90"
          >
            Open Google Vids <ExternalLink size={13} />
          </a>
        </div>
      </div>

      <label className="text-xs grid gap-1.5">
        Google Vids Prompt
        <Textarea
          rows={4}
          value={promptText}
          onChange={(e) => setPromptText(e.target.value)}
          placeholder="Paste your Google Vids prompt here..."
        />
      </label>

      <div className="flex flex-wrap items-center gap-3">
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => setUploadOpen((v) => !v)}
        >
          <Upload size={14} />{" "}
          {uploadOpen ? "Hide MP4 Upload" : "Upload Finished MP4 from Google Vids"}
        </Button>
        <Link to="/generation-jobs" className="link text-xs">
          Generate prompt &amp; captions from verified research in AI Studio →
        </Link>
        <Link to="/scheduled-posts" className="link text-xs">
          Track &amp; publish in Publishing →
        </Link>
      </div>

      {uploadOpen && <UploadForm close={() => setUploadOpen(false)} />}
    </Card>
  );
}

export default function Production({ library }: { library: boolean }) {
  const edit = useAuth().hasRole("admin", "editor");
  const config = useQuery({
    queryKey: ["production"],
    queryFn: service.config,
  });
  const media = useQuery({
    queryKey: ["media-assets", "production"],
    queryFn: () => service.all<Asset>("media-assets"),
  });
  if (config.isError || media.isError)
    return (
      <Button
        onClick={() => {
          config.refetch();
          media.refetch();
        }}
      >
        Retry media connection
      </Button>
    );
  if (!config.data || !media.data) return <Loader />;
  return library ? (
    <Library edit={edit} assets={media.data} cfg={config.data} />
  ) : (
    <>
      <h1>Video Generator</h1>
      {edit ? (
        <>
          <GoogleVidsPanel />
          <Composer assets={media.data} cfg={config.data} />
        </>
      ) : (
        <p>Editor access is required to build videos.</p>
      )}
      <Jobs edit={edit} />
    </>
  );
}
