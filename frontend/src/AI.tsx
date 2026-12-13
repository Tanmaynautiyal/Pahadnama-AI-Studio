import { useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Link } from "react-router-dom";
import { Sparkles, BookOpen, KeyRound, Copy, ExternalLink } from "lucide-react";
import { ai, type Provider, type Settings, type Draft } from "./lib/api/ai";
import { human, title, useRecords, type Row } from "./lib/workspace";
import { useAuth } from "./stores/session";
import { Card } from "./components/ui/card";
import { Input, Select, Textarea } from "./components/ui/input";
import { Button } from "./components/ui/button";
import { ActionForm } from "./components/ActionForm";

function Form({
  run,
  children,
  submit,
  disabled = false,
}: {
  run: (d: FormData) => Promise<string>;
  children: ReactNode;
  submit: string;
  disabled?: boolean;
}) {
  const cache = useQueryClient();
  return (
    <ActionForm
      submitLabel={submit}
      disabled={disabled}
      onSubmit={run}
      onError={() => cache.invalidateQueries({ queryKey: ["ai-settings"] })}
    >
      {children}
    </ActionForm>
  );
}
function Options({
  label,
  name,
  list,
  value,
}: {
  label: string;
  name: string;
  list: string[];
  value?: string;
}) {
  return (
    <label>
      {label}
      <Select name={name} required defaultValue={value}>
        {list.map((v) => (
          <option key={v} value={v}>
            {human(v)}
          </option>
        ))}
      </Select>
    </label>
  );
}
function ProviderCard({
  name,
  settings,
}: {
  name: Provider;
  settings: Settings;
}) {
  const config = settings.providers[name],
    usage = settings.usage[name];
  const [models, set] = useState<string[]>([]),
    [key, change] = useState(""),
    [model, pick] = useState(config?.model || "");
  const cache = useQueryClient();
  const [testing, busy] = useState(false);
  const [message, show] = useState("");
  const run = async (d: FormData, save: boolean) => {
    const r = await ai.provider(
      {
        provider: name,
        key,
        model,
        minute_limit: Number(d.get("minute")),
        daily_limit: Number(d.get("day")),
        unbilled: d.has("unbilled"),
        fallback: d.has("fallback"),
      },
      save,
    );
    set(r.models);
    if (save) change("");
    show(
      r.models.length
        ? "Connected · " + r.models.length + " eligible models"
        : "Connected · No eligible models",
    );
    return "Configuration saved";
  };
  return (
    <Card className="p-5 min-w-0">
      <h2 className="flex gap-2 items-center">
        <KeyRound size={19} />
        {name === "gemini" ? "Gemini" : name === "openrouter" ? "OpenRouter" : "Groq"}
      </h2>
      <p className="my-3 text-xs">
        24 hours · {usage?.calls ?? 0} attempts · {usage?.tokens ?? 0} reported
        tokens
      </p>
      {usage?.retry_at && (
        <p>Last cooldown end {new Date(usage.retry_at).toLocaleString()}</p>
      )}
      <Form
        run={(d) => run(d, true)}
        submit="Save provider"
        disabled={testing || !model}
      >
        <label>
          API key
          <Input
            type="password"
            autoComplete="off"
            value={key}
            onChange={(e) => {
              change(e.target.value);
              set([]);
              show("");
            }}
            placeholder={config ? "Stored · leave blank to keep" : "Enter key"}
          />
        </label>
        {name === "gemini" ? (
          <label>
            <input
              required
              name="unbilled"
              type="checkbox"
              defaultChecked={config?.unbilled}
            />{" "}
            I confirmed billing is disabled on this Gemini project. The model
            list cannot verify billing.
          </label>
        ) : (
          <label>
            <input
              type="checkbox"
              name="fallback"
              defaultChecked={config?.fallback}
            />{" "}
            Allow this free model as fallback for Gemini requests.
          </label>
        )}
        <Button
          type="button"
          variant="outline"
          loading={testing}
          onClick={async (e) => {
            const form = e.currentTarget.form!;
            busy(true);
            show("");
            try {
              await run(new FormData(form), false);
            } catch (e) {
              show((e as Error).message);
            } finally {
              busy(false);
              cache.invalidateQueries({ queryKey: ["ai-settings"] });
            }
          }}
        >
          Test connection & list models
        </Button>
        {message && <p role="status">{message}</p>}
        <label>
          Model
          <Select value={model} onChange={(e) => pick(e.target.value)} required>
            <option value="">Choose a model</option>
            {[...new Set([...models, model])].filter(Boolean).map((v) => (
              <option key={v}>{v}</option>
            ))}
          </Select>
        </label>
        <div className="grid grid-cols-2 gap-3">
          <label>
            Per minute
            <Input
              type="number"
              name="minute"
              min={1}
              max={10}
              defaultValue={config?.minute_limit ?? 3}
              required
            />
          </label>
          <label>
            Per 24 hours
            <Input
              type="number"
              name="day"
              min={1}
              max={45}
              defaultValue={config?.daily_limit ?? 15}
              required
            />
          </label>
        </div>
      </Form>
      {config && (
        <Button
          className="mt-3"
          variant="outline"
          onClick={async () => {
            if (!confirm("Remove this provider and its stored key?")) return;
            try {
              await ai.remove(name);
              cache.invalidateQueries();
              pick("");
              change("");
              set([]);
              show("");
            } catch (e) {
              toast.error((e as Error).message);
            }
          }}
        >
          Remove key
        </Button>
      )}
    </Card>
  );
}
function Providers({
  settings: s,
  edit,
}: {
  settings: Settings;
  edit: boolean;
}) {
  return (
    <section className="mb-8">
      <h2>AI providers</h2>
      <p className="my-3">
        Keys are private to your account. Set caps below your provider quotas.
        Connection checks and retries count toward these caps.
      </p>
      <div className="grid xl:grid-cols-3 gap-4 mb-4">
        {(["gemini", "openrouter", "groq"] as const).map((name) => (
          <ProviderCard key={name} settings={s} name={name} />
        ))}
      </div>
      {s.env_configured && (
        <Card className="p-5 mb-4">
          <h3 className="font-medium mb-2">Server .env Configuration</h3>
          <p className="text-xs text-muted-foreground mb-3">
            Keys in backend/.env stay strictly server-side. Paid API requests
            are {s.env_configured.allow_paid_apis ? "authorized" : "blocked (free-first mode)"}.
          </p>
          <div className="flex flex-wrap gap-2 items-center text-xs">
            {(["gemini", "openrouter", "groq"] as const).map((p) => (
              <div key={p} className="flex items-center gap-1.5 border rounded px-2.5 py-1.5">
                <span>{human(p)}</span>
                <span className="badge">
                  {s.env_configured?.[p] ? "Set in .env" : "Not set"}
                </span>
                {s.env_configured?.[p] && (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={async () => {
                      try {
                        const res = await ai.testEnv(p);
                        toast.success(`${human(p)} .env key connected (${res.models.length} models)`);
                      } catch (err) {
                        toast.error((err as Error).message);
                      }
                    }}
                  >
                    Test
                  </Button>
                )}
              </div>
            ))}
            <span className="border rounded px-2.5 py-1.5">
              Stock: Pexels ({s.env_configured.pexels ? "Ready" : "Off"}) · Pixabay ({s.env_configured.pixabay ? "Ready" : "Off"}) · Wikimedia (Ready)
            </span>
            <span className="border rounded px-2.5 py-1.5">
              TTS: {human(s.env_configured.tts_provider)} ({s.env_configured.tts_ready ? "Ready" : "Check config"})
            </span>
          </div>
        </Card>
      )}
      {edit && (
        <Card className="p-5">
          <Form
            submit="Save generation preferences"
            run={async (d) => {
              await ai.routine({
                primary: d.get("primary"),
                daily: false,
              });
              return "Preferences saved";
            }}
          >
            <Options
              label="Preferred provider"
              name="primary"
              list={["gemini", "openrouter"]}
              value={s.primary}
            />
          </Form>
        </Card>
      )}
    </section>
  );
}
function SourceReview({ row, s }: { row: Row; s: Settings }) {
  return (
    <Form
      submit="Save review"
      run={async (d) => {
        await ai.review(row.id, {
          subject: d.get("subject"),
          publication_date: d.get("date") || null,
          classification: d.get("classification"),
          notes: d.get("notes"),
          verified: d.has("verified"),
        });
        return "Source review saved";
      }}
    >
      {String(row.url).startsWith("https://") && (
        <a
          className="link break-all"
          target="_blank"
          rel="noreferrer"
          href={String(row.url)}
        >
          {String(row.url)}
        </a>
      )}
      <Options
        name="subject"
        label="Uttarakhand subject"
        list={s.categories}
        value={String(row.subject)}
      />
      <Options
        name="classification"
        label="Evidence type"
        list={[
          "uncertain",
          "historical fact",
          "documented observation",
          "folklore",
        ]}
        value={String(row.classification)}
      />
      <label>
        Publication date if known
        <Input
          name="date"
          type="date"
          defaultValue={String(row.publication_date || "")}
        />
      </label>
      <label>
        Research notes
        <Textarea
          name="notes"
          required
          minLength={20}
          maxLength={6000}
          defaultValue={String(row.content || "")}
          placeholder="Summarize permitted evidence in your own words. Include Uttarakhand or उत्तराखंड."
        />
      </label>
      <label>
        <input
          type="checkbox"
          name="verified"
          defaultChecked={row.verification === "verified"}
        />{" "}
        I checked this source, its location, permitted use and claim
        classification. Folklore and uncertain accounts remain labeled.
      </label>
    </Form>
  );
}
function Research({ s }: { s: Settings }) {
  const topics = useRecords("topics"),
    sources = useRecords("research-sources");
  const [id, set] = useState(""),
    [source, choose] = useState("");
  const rows = sources.data?.filter((r) => String(r.topic_id) === id) ?? [];
  const current = rows.find((r) => String(r.id) === source);
  return (
    <Card className="p-5 mt-5">
      <h2 className="flex items-center gap-2">
        <BookOpen size={22} />
        Research desk
      </h2>
      <p className="my-3">
        Discover Crossref journal metadata or add a source under Sources. Review
        original publications before using them. Accepted HTTPS domains include
        gov.in, nic.in, ac.in and doi.org.
      </p>
      <Form
        submit="Find Uttarakhand articles"
        disabled={!id}
        run={async (d) => {
          const count = await ai.discover({
            topic_id: Number(id),
            category: d.get("category"),
          });
          return count + " new references added";
        }}
      >
        <div className="grid sm:grid-cols-2 gap-3">
          <label>
            Topic
            <Select
              value={id}
              onChange={(e) => {
                set(e.target.value);
                choose("");
              }}
            >
              <option value="">Choose topic</option>
              {topics.data?.map((t) => (
                <option key={t.id} value={t.id}>
                  {title(t)}
                </option>
              ))}
            </Select>
          </label>
          <Options name="category" label="Subject" list={s.categories} />
        </div>
      </Form>
      {id && (
        <div className="grid gap-4 mt-5">
          <label>
            Review source
            <Select value={source} onChange={(e) => choose(e.target.value)}>
              <option value="">
                {rows.length ? "Choose source" : "Add a source first"}
              </option>
              {rows.map((r) => (
                <option key={r.id} value={r.id}>
                  {String(r.verification)} · {title(r)}
                </option>
              ))}
            </Select>
          </label>
          {current && (
            <SourceReview
              key={current.id + current.updated_at}
              row={current}
              s={s}
            />
          )}
        </div>
      )}
      <div className="border-t pt-5 mt-6">
        <h3 className="font-medium mb-2 flex items-center gap-2">
          <Sparkles size={16} /> Daily Uttarakhand Topic Discovery (Gemini · Free Fallback)
        </h3>
        <p className="text-xs text-muted-foreground mb-3">
          Generates fresh, non-duplicate topic ideas and saves them directly to Topics.
        </p>
        <Form
          submit="Discover daily topics"
          run={async (d) => {
            const res = await ai.dailyTopics({
              category: String(d.get("daily_cat")),
              count: Number(d.get("daily_count") || 3),
            });
            return `Added ${res.created.length} new topics via ${res.provider}${
              res.skipped_duplicates.length
                ? ` (${res.skipped_duplicates.length} duplicates skipped)`
                : ""
            }`;
          }}
        >
          <div className="grid sm:grid-cols-2 gap-3">
            <Options name="daily_cat" label="Category" list={s.categories} />
            <label>
              Ideas count
              <Input type="number" name="daily_count" min={1} max={5} defaultValue={3} />
            </label>
          </div>
        </Form>
      </div>
    </Card>
  );
}
function ReviewDraft({ draft: d, edit }: { draft: Draft; edit: boolean }) {
  const regional = ["Kumaoni", "Garhwali"].includes(d.language);
  return (
    <Card className="p-5 my-4 break-words">
      <p className="text-xs mb-2">
        {human(d.kind)} · {d.language} · {d.evidence.classification} ·{" "}
        {new Date(d.created_at).toLocaleDateString()}
      </p>
      <h2>{d.heading}</h2>
      <p className="my-2">
        {d.provider} · {d.model}
      </p>
      <details className="mb-4">
        <summary className="cursor-pointer">
          Evidence · {d.evidence.published || "Date unknown"}
        </summary>
        <a
          className="link"
          href={d.evidence.url}
          target="_blank"
          rel="noreferrer"
        >
          {d.evidence.title}
        </a>
        <p>{d.evidence.notes}</p>
      </details>
      {d.reviewed || !edit ? (
        <>
          <span className="badge">
            {d.reviewed ? "Reviewed" : "Awaiting review"}
          </span>
          <div className="whitespace-pre-wrap mt-3">{d.body}</div>
        </>
      ) : (
        <Form
          submit={
            ["topic", "script"].includes(d.kind)
              ? "Approve & save " + d.kind
              : "Mark reviewed"
          }
          run={async (f) => {
            await ai.approve(d.id, {
              body: f.get("body"),
              language_checked: f.has("language"),
              facts_checked: f.has("facts"),
            });
            return "Review saved";
          }}
        >
          <Textarea
            name="body"
            aria-label="Draft text"
            defaultValue={d.body}
            rows={7}
            required
          />
          <label>
            <input type="checkbox" required name="facts" /> I checked the
            evidence, attribution, originality and safety of this draft.
          </label>
          {regional && (
            <label>
              <input type="checkbox" required name="language" /> A fluent{" "}
              {d.language} speaker reviewed the wording.
            </label>
          )}
        </Form>
      )}
    </Card>
  );
}
function Generate({ s }: { s: Settings }) {
  const sources = useRecords("research-sources");
  const rows = sources.data?.filter((r) => r.verification === "verified") ?? [];
  const [id, set] = useState(""),
    [kind, pick] = useState("topic"),
    [offset, page] = useState(0);
  const drafts = useQuery({
    queryKey: ["drafts", offset],
    queryFn: () => ai.drafts(offset),
  });
  const row = rows.find((r) => String(r.id) === id);
  const names = Object.keys(s.providers);
  const [pkg, setPkg] = useState<Awaited<ReturnType<typeof ai.videoPackage>> | null>(null);
  const pkgProviders = [
    ...new Set([
      ...names,
      ...(s.env_configured?.gemini ? ["gemini"] : []),
      ...(s.env_configured?.openrouter ? ["openrouter"] : []),
      ...(s.env_configured?.groq ? ["groq"] : []),
    ]),
  ];
  return (
    <>
      <h1>AI Studio</h1>
      <Card className="p-5 my-5">
        <h2 className="flex items-center gap-2">
          <Sparkles size={21} />
          Google Vids &amp; Content Package
        </h2>
        <p className="my-3 text-sm text-muted-foreground">
          Generates verified scripts, Hindi narration, storyboards, detailed
          Google Vids prompts, YouTube/Instagram/Facebook copy, hashtags, and
          thumbnail concepts.
        </p>
        <Form
          submit="Generate Google Vids & social package"
          disabled={!row || !pkgProviders.length}
          run={async (d) => {
            const res = await ai.videoPackage({
              topic_id: Number(row?.topic_id),
              source_id: Number(id),
              language: d.get("pkg_language"),
              template: d.get("pkg_template"),
              aspect_ratio: d.get("pkg_aspect"),
              category: d.get("pkg_category") || undefined,
              target_seconds: Number(d.get("pkg_seconds")),
              provider: d.get("pkg_provider") || undefined,
            });
            setPkg(res);
            return `Content package created (Script #${res.script_id})`;
          }}
        >
          <div className="grid sm:grid-cols-3 gap-3">
            <Options name="pkg_language" label="Language" list={s.languages} value="Hindi" />
            <Options name="pkg_category" label="Category" list={s.categories} value={String(row?.subject || s.categories[0])} />
            <label>
              Format / Template
              <Select name="pkg_template" defaultValue="reel">
                <option value="short">YouTube Short</option>
                <option value="reel">Instagram / FB Reel</option>
                <option value="documentary">Documentary</option>
              </Select>
            </label>
            <label>
              Aspect ratio
              <Select name="pkg_aspect" defaultValue="9:16">
                <option value="9:16">9:16 (Vertical)</option>
                <option value="16:9">16:9 (Widescreen)</option>
                <option value="1:1">1:1 (Square)</option>
              </Select>
            </label>
            <label>
              Duration (seconds)
              <Input type="number" name="pkg_seconds" min={15} max={600} defaultValue={45} />
            </label>
            <label>
              Provider
              <Select name="pkg_provider" defaultValue={s.primary}>
                {pkgProviders.map((p) => (
                  <option key={p} value={p}>
                    {human(p)}
                  </option>
                ))}
              </Select>
            </label>
          </div>
        </Form>
        {pkg && (
          <div className="mt-5 border-t pt-4 grid gap-4 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <strong className="text-base">{pkg.title}</strong>
              <span className="badge">
                {pkg.provider} · {pkg.aspect_ratio} · Script #{pkg.script_id}
              </span>
            </div>

            {/* Google Vids Prompt Box + Copy + Open vids.new */}
            <div className="border rounded-lg p-3 bg-muted/40 grid gap-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong className="text-xs uppercase tracking-wider">Google Vids Prompt</strong>
                <div className="flex gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={async () => {
                      await navigator.clipboard.writeText(pkg.google_vids_prompt);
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
              <p className="text-xs whitespace-pre-wrap leading-relaxed">
                {pkg.google_vids_prompt}
              </p>
            </div>

            {pkg.hindi_narration && (
              <div className="border rounded-lg p-3 grid gap-1.5">
                <div className="flex items-center justify-between">
                  <strong className="text-xs uppercase tracking-wider">Hindi Narration</strong>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={async () => {
                      await navigator.clipboard.writeText(pkg.hindi_narration);
                      toast.success("Hindi narration copied");
                    }}
                  >
                    <Copy size={13} /> Copy
                  </Button>
                </div>
                <p className="text-xs whitespace-pre-wrap">{pkg.hindi_narration}</p>
              </div>
            )}

            <div className="grid md:grid-cols-2 gap-3 text-xs">
              <div className="border rounded-lg p-3 grid gap-1">
                <strong>YouTube Description</strong>
                <p className="text-muted-foreground whitespace-pre-wrap">{pkg.description}</p>
              </div>
              <div className="border rounded-lg p-3 grid gap-1">
                <strong>Thumbnail Concept</strong>
                <p className="text-muted-foreground">{pkg.thumbnail_concept}</p>
                <strong className="mt-2">Hashtags</strong>
                <p className="text-primary">{pkg.hashtags.join(" ")}</p>
              </div>
              <div className="border rounded-lg p-3 grid gap-1">
                <strong>Instagram Caption</strong>
                <p className="text-muted-foreground whitespace-pre-wrap">{pkg.instagram_caption}</p>
              </div>
              <div className="border rounded-lg p-3 grid gap-1">
                <strong>Facebook Caption</strong>
                <p className="text-muted-foreground whitespace-pre-wrap">{pkg.facebook_caption}</p>
              </div>
            </div>

            <div className="grid gap-2">
              <strong className="text-xs uppercase tracking-wider">Storyboard &amp; Scenes</strong>
              {pkg.scenes.map((sc, idx) => (
                <div key={idx} className="border rounded p-2.5 text-xs grid gap-0.5">
                  <strong>Scene {idx + 1} ({sc.seconds}s)</strong>
                  <span className="text-muted-foreground">
                    Storyboard: {sc.storyboard_note || "Cinematic Himalayan framing"} · Visual query: <em>{sc.visual_query}</em>
                  </span>
                  <div>Narration: {sc.narration}</div>
                  <div>Caption: {sc.caption}</div>
                </div>
              ))}
            </div>
            <Link to="/videos" className="link text-xs mt-1">
              Upload finished MP4 or render in Video Generator →
            </Link>
          </div>
        )}
      </Card>
      <Card className="p-5 my-5">
        <h2 className="flex items-center gap-2">
          <Sparkles size={21} />
          Create a draft
        </h2>
        <p className="my-3">
          Only reviewed Uttarakhand notes are sent to the selected provider and
          any enabled fallback. Keep sensitive material out of notes.
        </p>
        {!names.length && (
          <Link className="link block mb-4" to="/settings">
            Configure a provider in Settings →
          </Link>
        )}
        {!rows.length && (
          <Link className="link block mb-4" to="/topics">
            Verify a source in Topic Research →
          </Link>
        )}
        {sources.isError && (
          <Button onClick={() => sources.refetch()}>Retry sources</Button>
        )}
        <Form
          submit="Generate draft"
          disabled={!row || !names.length}
          run={async (d) => {
            await ai.generate({
              kind,
              source_id: Number(id),
              language: d.get("language"),
              category: row?.subject,
              provider: d.get("provider"),
              passage: d.get("passage") || "",
            });
            page(0);
            return "Draft ready for review";
          }}
        >
          <label>
            Verified source
            <Select value={id} onChange={(e) => set(e.target.value)}>
              <option value="">Select evidence</option>
              {rows.map((r) => (
                <option key={r.id} value={r.id}>
                  {String(r.subject)} · {title(r)}
                </option>
              ))}
            </Select>
          </label>
          {row && (
            <p>
              {String(row.classification)} · {String(row.content)}
            </p>
          )}
          <div className="grid sm:grid-cols-3 gap-3">
            <label>
              Format
              <Select value={kind} onChange={(e) => pick(e.target.value)}>
                {s.tasks.map((v) => (
                  <option key={v} value={v}>
                    {human(v)}
                  </option>
                ))}
              </Select>
            </label>
            <Options name="language" label="Language" list={s.languages} />
            <Options
              name="provider"
              label="Provider"
              list={names}
              value={s.primary}
            />
          </div>
          {kind === "translation" && (
            <label>
              Exact passage from notes
              <Textarea name="passage" required />
            </label>
          )}
        </Form>
      </Card>
      <h2>My drafts</h2>
      {drafts.isLoading ? (
        "Loading…"
      ) : drafts.isError ? (
        <Button onClick={() => drafts.refetch()}>Retry drafts</Button>
      ) : drafts.data?.length ? (
        drafts.data
          .slice(0, 10)
          .map((d) => <ReviewDraft key={d.id} draft={d} edit />)
      ) : (
        <p>No drafts yet.</p>
      )}
      <div className="flex gap-3">
        {offset > 0 && <Button onClick={() => page(offset - 10)}>Newer</Button>}
        {(drafts.data?.length ?? 0) > 10 && (
          <Button onClick={() => page(offset + 10)}>Older</Button>
        )}
      </div>
    </>
  );
}
export default function AI({
  section,
}: {
  section: "settings" | "studio" | "research";
}) {
  const edit = useAuth().hasRole("admin", "editor");
  const q = useQuery({ queryKey: ["ai-settings"], queryFn: ai.settings });
  if (!edit && section !== "settings")
    return section === "studio" ? (
      <>
        <h1>AI Studio</h1>
        <p>Editor access is required to generate and review drafts.</p>
      </>
    ) : null;
  if (!q.data)
    return q.isError ? (
      <Button onClick={() => q.refetch()}>Retry AI settings</Button>
    ) : (
      <p>Loading AI settings…</p>
    );
  return section === "settings" ? (
    <Providers settings={q.data} edit={edit} />
  ) : section === "studio" ? (
    <Generate s={q.data} />
  ) : (
    <Research s={q.data} />
  );
}
