import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clapperboard,
  Compass,
  FileText,
  Inbox,
  Loader2,
  Plus,
  Search,
  X,
} from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";
import { Button } from "./components/ui/button";
import { Input, Select } from "./components/ui/input";
import { Card } from "./components/ui/card";
import { useAuth } from "./stores/session";
import {
  type Kind,
  type Row,
  resources,
  useRecords,
  title,
  stage,
} from "./lib/workspace";
import { Editor } from "./Editor";
import { human, localDate } from "./lib/workspace";

export function Modal({
  name,
  children,
  close,
  drawer = false,
}: {
  name: string;
  children: ReactNode;
  close: () => void;
  drawer?: boolean;
}) {
  return (
    <Dialog.Root
      open
      onOpenChange={(v) => {
        if (!v) close();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-20 bg-black/50" />
        <Dialog.Content
          aria-describedby={undefined}
          className={drawer ? "drawer" : "dialog"}
        >
          <Dialog.Title className={drawer ? "sr-only" : "mb-5"}>
            {name}
          </Dialog.Title>
          <Dialog.Close
            className="absolute top-4 right-4 p-2"
            aria-label="Close"
          >
            <X />
          </Dialog.Close>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Loader() {
  return (
    <div role="status" className="grid place-items-center p-12">
      <Loader2 className="animate-spin" />
      <span className="sr-only">Loading</span>
    </div>
  );
}
function Failure({ retry }: { retry: () => void }) {
  return (
    <div role="alert" className="p-5">
      Unable to load records.{" "}
      <Button variant="outline" onClick={retry}>
        Retry
      </Button>
    </div>
  );
}
function Empty({ filtered = false }: { filtered?: boolean }) {
  return (
    <div className="grid justify-items-center gap-2 py-12 text-muted-foreground">
      <Inbox size={30} />
      {filtered ? "No matching records" : "No records yet"}
    </div>
  );
}
const notes: Partial<Record<Kind, string>> = {
  "generation-jobs":
    "Save generation requests and track their status. Processing requires an AI provider and worker.",
  videos: "Queue videos from scripts. Rendering requires a video worker.",
  "media-assets":
    "Catalog existing files by path or URL. Direct upload requires a storage API.",
  "social-accounts":
    "Account records are for planning. Platform sign-in requires OAuth configuration.",
  "scheduled-posts":
    "Manage approvals and cancellations on the Publishing page.",
};
function Table({ rows, select }: { rows: Row[]; select: (r: Row) => void }) {
  return (
    <table>
      <thead>
        <tr>
          <th>Name</th>
          <th>Status</th>
          <th className="hidden sm:table-cell">
            {rows[0].scheduled_for ? "Publish time" : "Updated"}
          </th>
          <th aria-label="Open" />
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.id} onClick={() => select(r)}>
            <td>
              <button
                className="truncate max-w-full block font-medium"
                onClick={() => select(r)}
              >
                {title(r)}
              </button>
              <small>
                {String(
                  r.asset_type ||
                    r.payload ||
                    r.description ||
                    r.body ||
                    "Record #" + r.id,
                )}
              </small>
            </td>
            <td>
              <span className="badge">{human(stage(r))}</span>
            </td>
            <td className="hidden sm:table-cell">
              {new Date(
                String(r.scheduled_for || r.updated_at),
              ).toLocaleString()}
            </td>
            <td>
              <ChevronRight />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
function Calendar({
  month,
  set,
  rows,
  choose,
  day,
}: {
  rows: Row[];
  month: Date;
  set: (d: Date) => void;
  choose: (day: string) => void;
  day: string;
}) {
  const y = month.getFullYear(),
    m = month.getMonth();
  const move = (n: number) => {
    set(new Date(y, m + n, 1));
    choose("");
  };
  return (
    <div className="p-3">
      <div className="flex items-center gap-3 mb-4">
        <b className="mr-auto">
          {month.toLocaleString(undefined, { month: "long", year: "numeric" })}
        </b>
        {[-1, 1].map((n) => (
          <Button
            key={n}
            variant="outline"
            size="icon"
            aria-label={n < 0 ? "Previous month" : "Next month"}
            onClick={() => move(n)}
          >
            {n < 0 ? <ChevronLeft /> : <ChevronRight />}
          </Button>
        ))}
      </div>
      <div className="days">
        {"Sun Mon Tue Wed Thu Fri Sat".split(" ").map((d) => (
          <small key={d}>{d}</small>
        ))}
        {Array.from({ length: new Date(y, m + 1, 0).getDate() }, (_, i) => {
          const d = new Date(y, m, i + 1),
            key = localDate(d).slice(0, 10);
          const posts = rows.filter((r) =>
            localDate(new Date(String(r.scheduled_for))).startsWith(key),
          );
          return (
            <button
              key={key}
              style={{ gridColumnStart: i ? undefined : d.getDay() + 1 }}
              aria-pressed={day === key}
              onClick={() => choose(day === key ? "" : key)}
            >
              {i + 1}
              {posts.length > 0 && (
                <small>
                  {posts.length}{" "}
                  <span className="hidden sm:inline">planned</span>
                </small>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
export function Library({
  label,
  kind,
  calendar = false,
}: {
  label: string;
  kind: Kind;
  calendar?: boolean;
}) {
  const [source, switchTab] = useState(false);
  const key = source ? "research-sources" : kind;
  return (
    <>
      <h1>{label}</h1>
      {kind === "topics" && (
        <div className="flex gap-2 mt-4">
          {["Topics", "Sources"].map((s, i) => (
            <Button
              variant={source === !!i ? "primary" : "outline"}
              key={s}
              onClick={() => switchTab(!!i)}
            >
              {s}
            </Button>
          ))}
        </div>
      )}
      <Records key={key} kind={key} calendar={calendar} />
    </>
  );
}
function Records({ kind, calendar }: { kind: Kind; calendar: boolean }) {
  const q = useRecords(kind),
    auth = useAuth();
  const [search, type] = useState(""),
    [filter, set] = useState(""),
    [index, page] = useState(0),
    [day, choose] = useState("");
  const [selected, select] = useState<Row | null | "new">(null);
  const all = q.data || [];
  const rows = all.filter(
    (r) =>
      (!filter || stage(r) === filter) &&
      Object.values(r).join(" ").toLowerCase().includes(search.toLowerCase()),
  );
  const [month, setMonth] = useState(() => new Date());
  const period = day || localDate(month).slice(0, 7);
  const list = calendar
    ? rows.filter((r) =>
        localDate(new Date(String(r.scheduled_for))).startsWith(period),
      )
    : rows;
  const current = Math.min(index, Math.max(0, Math.ceil(list.length / 8) - 1));
  return (
    <>
      {notes[kind] && <p className="mt-2">{notes[kind]}</p>}
      <div className="toolbar">
        <div className="control grow">
          <Search />
          <Input
            type="search"
            aria-label="Search records"
            placeholder={
              "Search " + (calendar ? "this month" : kind.replaceAll("-", " "))
            }
            value={search}
            onChange={(e) => {
              type(e.target.value);
              page(0);
            }}
          />
        </div>
        <Select
          aria-label="Filter records"
          className="w-auto"
          value={filter}
          onChange={(e) => {
            set(e.target.value);
            page(0);
          }}
        >
          <option value="">
            All {kind === "social-accounts" ? "platforms" : "statuses"}
          </option>
          {[...new Set([...all.map(stage), filter])]
            .filter(Boolean)
            .map((v) => (
              <option key={v} value={v}>
                {human(v)}
              </option>
            ))}
        </Select>
        {kind !== "scheduled-posts" && auth.hasRole("editor", "admin") && (
          <Button onClick={() => select("new")}>
            <Plus />
            New {resources[kind].toLowerCase()}
          </Button>
        )}
      </div>
      <Card>
        {q.isLoading ? (
          <Loader />
        ) : q.isError ? (
          <Failure retry={q.refetch} />
        ) : (
          <>
            {calendar && (
              <Calendar
                month={month}
                set={setMonth}
                rows={rows}
                choose={(v) => {
                  choose(v);
                  page(0);
                }}
                day={day}
              />
            )}
            {day && (
              <Button variant="ghost" onClick={() => choose("")}>
                {day}
                <X />
              </Button>
            )}
            {list.length ? (
              <>
                <Table
                  rows={list.slice(current * 8, current * 8 + 8)}
                  select={select}
                />
                <div className="pager">
                  <span className="mr-auto">
                    {current * 8 + 1}–{Math.min(list.length, current * 8 + 8)}{" "}
                    of {list.length}
                  </span>
                  <Button
                    size="icon"
                    variant="outline"
                    disabled={!current}
                    aria-label="Previous page"
                    onClick={() => page(current - 1)}
                  >
                    <ChevronLeft />
                  </Button>
                  <Button
                    size="icon"
                    variant="outline"
                    disabled={(current + 1) * 8 >= list.length}
                    aria-label="Next page"
                    onClick={() => page(current + 1)}
                  >
                    <ChevronRight />
                  </Button>
                </div>
              </>
            ) : (
              <Empty filtered={!!(search || filter || day)} />
            )}
          </>
        )}
      </Card>
      {selected && (
        <Modal
          name={(selected === "new" ? "New " : "") + resources[kind]}
          close={() => select(null)}
        >
          <Editor
            date={day}
            kind={kind}
            row={selected === "new" ? undefined : selected}
            close={() => select(null)}
          />
        </Modal>
      )}
    </>
  );
}
const metrics = [
  ["topics", "Topics", Compass],
  ["scripts", "Scripts", FileText],
  ["videos", "Videos", Clapperboard],
  ["scheduled-posts", "Posts", CalendarDays],
] as const;
export function Dashboard({ analytics }: { analytics: boolean }) {
  const { user } = useAuth();
  const queries = [
    useRecords("topics"),
    useRecords("scripts"),
    useRecords("videos"),
    useRecords("scheduled-posts"),
  ];
  const recent = queries
    .flatMap((q, i) => (q.data || []).map((r) => ({ r, i })))
    .sort((a, b) => Date.parse(b.r.updated_at) - Date.parse(a.r.updated_at))
    .slice(0, 6);
  const failed = queries.find((q) => q.isError);
  return (
    <>
      {analytics ? (
        <>
          <h1>Analytics</h1>
          <p>
            Production totals by status. Audience metrics require platform
            analytics APIs.
          </p>
        </>
      ) : (
        <div className="hero">
          <div className="eyebrow">Studio overview</div>
          <h1>Namaste, {user?.full_name.split(" ")[0]}</h1>
          <Link to="/generation-jobs">
            Open AI Studio <ArrowUpRight />
          </Link>
        </div>
      )}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4 my-6">
        {metrics.map(([kind, label, Icon], i) => {
          const rows = queries[i].data;
          return (
            <Link key={kind} to={"/" + kind}>
              <Card className="p-5 h-full hover:border-primary">
                <div className="flex justify-between items-center">
                  <Icon className="text-primary" />
                  <ArrowUpRight size={16} />
                </div>
                <div className="text-3xl font-display mt-4">
                  {rows?.length ?? "—"}
                </div>
                {label}
              </Card>
            </Link>
          );
        })}
      </div>
      {failed ? (
        <Failure retry={failed.refetch} />
      ) : queries.some((q) => q.isLoading) ? (
        <Loader />
      ) : analytics ? (
        <div className="grid md:grid-cols-2 gap-5">
          {metrics.map(([key, label], i) => {
            const data = queries[i].data || [];
            return (
              <Card key={key} className="p-6">
                <h2>{label}</h2>
                {!data.length ? (
                  <Empty />
                ) : (
                  [...new Set(data.map(stage))].map((s) => {
                    const count = data.filter((r) => stage(r) === s).length;
                    return (
                      <div className="mt-4" key={s}>
                        {human(s)} <b className="float-right">{count}</b>
                        <progress
                          className="block w-full mt-2 accent-primary"
                          max={data.length}
                          value={count}
                        />
                      </div>
                    );
                  })
                )}
              </Card>
            );
          })}
        </div>
      ) : (
        <Card className="p-6">
          <h2>Recent activity</h2>
          {!recent.length ? (
            <Empty />
          ) : (
            recent.map(({ r, i }) => (
              <Link
                className="activity"
                key={i + "-" + r.id}
                to={"/" + metrics[i][0]}
              >
                <span className="truncate grow">
                  {title(r)}
                  <small>
                    {metrics[i][1]} ·{" "}
                    {new Date(r.updated_at).toLocaleDateString()}
                  </small>
                </span>
                <span className="badge">{human(stage(r))}</span>
                <ChevronRight />
              </Link>
            ))
          )}
        </Card>
      )}
    </>
  );
}
