import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertCircle,
  Clock,
  ExternalLink,
  Eye,
  Heart,
  RefreshCw,
  Sparkles,
  TrendingUp,
  Users,
} from "lucide-react";
import { toast } from "sonner";
import {
  analyticsApi,
  type AnalyticsRecommendations,
  type PlatformId,
} from "./lib/api/analytics";
import { human } from "./lib/workspace";
import { useAuth } from "./stores/session";
import { Button } from "./components/ui/button";
import { Card } from "./components/ui/card";
import { Input, Select } from "./components/ui/input";
import { Loader } from "./Studio";

function formatNumber(val: number | null | undefined, suffix = ""): string {
  if (val === null || val === undefined) return "Unavailable";
  return val.toLocaleString() + suffix;
}

function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return "Unavailable";
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const mins = Math.floor(seconds / 60);
  const rem = Math.round(seconds % 60);
  if (mins < 60) return `${mins}m ${rem}s`;
  const hrs = Math.floor(mins / 60);
  return `${hrs}h ${mins % 60}m`;
}

function MetricValue({
  value,
  formatter = formatNumber,
}: {
  value: number | null | undefined;
  formatter?: (v: number | null | undefined) => string;
}) {
  if (value === null || value === undefined) {
    return (
      <span className="text-sm font-sans font-medium text-muted-foreground">
        Unavailable
      </span>
    );
  }
  return <>{formatter(value)}</>;
}

export default function Analytics() {
  const { hasRole } = useAuth();
  const [days, setDays] = useState<number>(30);
  const [customFrom, setCustomFrom] = useState<string>("");
  const [customTo, setCustomTo] = useState<string>("");
  const [platform, setPlatform] = useState<PlatformId | "">("");
  const [aiResult, setAiResult] = useState<AnalyticsRecommendations | null>(null);

  const queryParams = {
    days: customFrom && customTo ? undefined : days,
    from: customFrom || undefined,
    to: customTo || undefined,
    platform,
  };

  const overviewQuery = useQuery({
    queryKey: ["analytics-overview", queryParams],
    queryFn: () => analyticsApi.overview(queryParams),
  });

  const syncMutation = useMutation({
    mutationFn: () => analyticsApi.overview({ ...queryParams, refresh: true }),
    onSuccess: (fresh) => {
      toast.success("Analytics synced from authorized APIs");
      overviewQuery.refetch();
      void fresh;
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Sync failed");
    },
  });

  const recMutation = useMutation({
    mutationFn: () => analyticsApi.recommendations(queryParams),
    onSuccess: (res) => {
      setAiResult(res);
      if (!res.available && res.reason) {
        toast.info(res.reason);
      }
    },
    onError: (err) => {
      toast.error(
        err instanceof Error ? err.message : "Failed to generate recommendations",
      );
    },
  });

  const data = overviewQuery.data;

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1>Analytics</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Real metrics from authorized social media APIs. Unavailable values
            are explicitly separated from zero.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            loading={syncMutation.isPending}
            onClick={() => syncMutation.mutate()}
          >
            <RefreshCw size={15} /> Sync Insights
          </Button>
        </div>
      </div>

      {/* Filters */}
      <Card className="p-4 flex flex-wrap items-end gap-3">
        <div className="flex gap-1.5">
          {[7, 30, 90].map((preset) => (
            <Button
              key={preset}
              type="button"
              size="sm"
              variant={
                !customFrom && !customTo && days === preset
                  ? "primary"
                  : "outline"
              }
              onClick={() => {
                setCustomFrom("");
                setCustomTo("");
                setDays(preset);
              }}
            >
              {preset}d
            </Button>
          ))}
        </div>
        <label className="text-xs grid gap-1">
          From
          <Input
            type="date"
            value={customFrom}
            onChange={(e) => setCustomFrom(e.target.value)}
            className="w-auto"
          />
        </label>
        <label className="text-xs grid gap-1">
          To
          <Input
            type="date"
            value={customTo}
            onChange={(e) => setCustomTo(e.target.value)}
            className="w-auto"
          />
        </label>
        <label className="text-xs grid gap-1">
          Platform
          <Select
            value={platform}
            onChange={(e) => setPlatform(e.target.value as PlatformId | "")}
            className="w-auto"
          >
            <option value="">All platforms</option>
            <option value="instagram">Instagram Reels</option>
            <option value="facebook">Facebook Reels</option>
            <option value="youtube">YouTube</option>
            <option value="x">X</option>
          </Select>
        </label>
      </Card>

      {overviewQuery.isLoading ? (
        <Loader />
      ) : overviewQuery.isError ? (
        <Card className="p-6" role="alert">
          <p className="mb-3">Unable to load analytics.</p>
          <Button variant="outline" onClick={() => overviewQuery.refetch()}>
            Retry
          </Button>
        </Card>
      ) : data ? (
        <>
          {/* KPI Summary Cards */}
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
            <Card className="p-5">
              <div className="flex items-center justify-between text-muted-foreground text-sm">
                <span>Views</span>
                <Eye size={16} className="text-primary" />
              </div>
              <div className="text-3xl font-display mt-3">
                <MetricValue value={data.summary.views} />
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                {data.summary.published_posts} published posts in range
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-muted-foreground text-sm">
                <span>Engagement</span>
                <Heart size={16} className="text-primary" />
              </div>
              <div className="text-3xl font-display mt-3">
                <MetricValue value={data.summary.engagement} />
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                Rate:{" "}
                <MetricValue
                  value={data.summary.engagement_rate}
                  formatter={(v) => formatNumber(v, "%")}
                />
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-muted-foreground text-sm">
                <span>Watch Time</span>
                <Clock size={16} className="text-primary" />
              </div>
              <div className="text-3xl font-display mt-3">
                <MetricValue
                  value={data.summary.watch_time_seconds}
                  formatter={formatDuration}
                />
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                Cumulative reel playback
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-muted-foreground text-sm">
                <span>Audience Growth</span>
                <Users size={16} className="text-primary" />
              </div>
              <div className="text-3xl font-display mt-3">
                <MetricValue
                  value={data.summary.audience_growth}
                  formatter={(v) =>
                    v === null || v === undefined
                      ? "Unavailable"
                      : `${v > 0 ? "+" : ""}${v.toLocaleString()}`
                  }
                />
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                Followers:{" "}
                <MetricValue value={data.summary.followers} />
              </div>
            </Card>
          </div>

          {/* Platform Comparisons */}
          <Card className="p-6">
            <h2 className="mb-4 flex items-center gap-2">
              <TrendingUp size={18} /> Platform Comparison
            </h2>
            <div className="grid md:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
              {data.platforms.map((p) => (
                <div
                  key={p.platform}
                  className="border rounded-lg p-4 flex flex-col gap-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <strong className="text-sm">{p.label}</strong>
                    <span className="badge">
                      {p.available ? "Connected" : "Unavailable"}
                    </span>
                  </div>
                  {p.account_name && (
                    <div className="text-xs text-muted-foreground">
                      @{p.account_name}
                    </div>
                  )}
                  {p.reason && (
                    <div className="text-xs text-amber-600 dark:text-amber-400 flex items-start gap-1.5 mt-1">
                      <AlertCircle size={14} className="shrink-0 mt-0.5" />
                      <span>{p.reason}</span>
                    </div>
                  )}
                  <dl className="grid grid-cols-2 gap-y-1 text-xs mt-auto pt-2 border-t">
                    <dt className="text-muted-foreground">Views</dt>
                    <dd className="text-right font-medium">
                      {formatNumber(p.views)}
                    </dd>
                    <dt className="text-muted-foreground">Engagement</dt>
                    <dd className="text-right font-medium">
                      {formatNumber(p.engagement)}
                    </dd>
                    <dt className="text-muted-foreground">Watch time</dt>
                    <dd className="text-right font-medium">
                      {formatDuration(p.watch_time_seconds)}
                    </dd>
                    <dt className="text-muted-foreground">Followers</dt>
                    <dd className="text-right font-medium">
                      {formatNumber(p.followers)}
                    </dd>
                  </dl>
                </div>
              ))}
            </div>

            {data.platforms.some((p) => p.views !== null || p.engagement !== null) ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.platforms.filter((p) => p.available)}
                    margin={{ top: 8, right: 16, left: 0, bottom: 8 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="views" name="Views" fill="var(--primary)" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="engagement" name="Engagement" fill="#d97706" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                No platform insights have been synced yet for comparison charts.
              </p>
            )}
          </Card>

          {/* Time-series Charts */}
          <div className="grid lg:grid-cols-2 gap-6">
            <Card className="p-6">
              <h2 className="mb-4">Views & Engagement Over Time</h2>
              {data.timeseries.some(
                (t) => t.views !== null || t.engagement !== null,
              ) ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={data.timeseries}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="views"
                        name="Views"
                        stroke="var(--primary)"
                        fill="var(--primary)"
                        fillOpacity={0.18}
                        connectNulls={false}
                      />
                      <Area
                        type="monotone"
                        dataKey="engagement"
                        name="Engagement"
                        stroke="#d97706"
                        fill="#d97706"
                        fillOpacity={0.15}
                        connectNulls={false}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground py-8 text-center">
                  No time-series view or engagement samples in this date range.
                </p>
              )}
            </Card>

            <Card className="p-6">
              <h2 className="mb-4">Audience Trend</h2>
              {data.timeseries.some((t) => t.followers !== null) ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.timeseries}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} domain={["auto", "auto"]} />
                      <Tooltip />
                      <Line
                        type="monotone"
                        dataKey="followers"
                        name="Followers"
                        stroke="var(--primary)"
                        strokeWidth={2}
                        dot={{ r: 3 }}
                        connectNulls={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground py-8 text-center">
                  Audience follower samples will appear here once an authorized
                  Meta account is synced.
                </p>
              )}
            </Card>
          </div>

          {/* AI Recommendations */}
          <Card className="p-6">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="flex items-center gap-2">
                  <Sparkles size={18} className="text-primary" /> AI Content
                  Recommendations
                </h2>
                <p className="text-xs text-muted-foreground mt-1">
                  Generated strictly from actual synced metrics — never from
                  placeholder data.
                </p>
              </div>
              {hasRole("admin", "editor") && (
                <Button
                  size="sm"
                  loading={recMutation.isPending}
                  onClick={() => recMutation.mutate()}
                >
                  Generate from Real Metrics
                </Button>
              )}
            </div>
            {aiResult ? (
              aiResult.available ? (
                <div className="grid gap-2 text-sm">
                  <div className="flex items-center justify-between">
                    <strong>{aiResult.heading}</strong>
                    <span className="badge">{aiResult.provider}</span>
                  </div>
                  <p className="whitespace-pre-wrap leading-relaxed">
                    {aiResult.recommendations}
                  </p>
                </div>
              ) : (
                <div className="text-sm text-muted-foreground flex items-start gap-2">
                  <AlertCircle size={16} className="shrink-0 mt-0.5" />
                  <span>{aiResult.reason}</span>
                </div>
              )
            ) : (
              <p className="text-sm text-muted-foreground">
                Click &ldquo;Generate from Real Metrics&rdquo; to analyze your
                synced performance data.
              </p>
            )}
          </Card>

          {/* Content Performance Table */}
          <Card className="p-6 overflow-x-auto">
            <h2 className="mb-4">Content Performance</h2>
            {!data.content.length ? (
              <p className="text-sm text-muted-foreground">
                No published posts in the selected range.
              </p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Platform</th>
                    <th>Published</th>
                    <th>Views</th>
                    <th>Engagement</th>
                    <th>Watch Time</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {data.content.map((item) => (
                    <tr key={item.delivery_id}>
                      <td className="font-medium max-w-xs truncate">
                        {item.permalink ? (
                          <a
                            href={item.permalink}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 hover:underline"
                          >
                            {item.title} <ExternalLink size={12} />
                          </a>
                        ) : (
                          item.title
                        )}
                      </td>
                      <td>{item.platform ? human(item.platform) : "—"}</td>
                      <td>
                        {new Date(item.published_at).toLocaleDateString()}
                      </td>
                      <td>{formatNumber(item.views)}</td>
                      <td>
                        {formatNumber(item.engagement)}
                        {item.engagement_rate !== null && (
                          <small className="block text-muted-foreground">
                            {item.engagement_rate}%
                          </small>
                        )}
                      </td>
                      <td>{formatDuration(item.watch_time_seconds)}</td>
                      <td>
                        <span className="badge" title={item.reason ?? undefined}>
                          {item.available ? "Synced" : "Unavailable"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>

          {/* Studio Production Summary */}
          <Card className="p-6">
            <h2 className="mb-4">Studio Production Totals</h2>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {Object.entries(data.production).map(([entity, statuses]) => {
                const total = Object.values(statuses).reduce((a, b) => a + b, 0);
                return (
                  <div key={entity} className="border rounded-lg p-4">
                    <div className="text-sm font-medium mb-2">
                      {human(entity)} ({total})
                    </div>
                    {Object.entries(statuses).map(([st, count]) => (
                      <div
                        key={st}
                        className="flex justify-between text-xs py-0.5 text-muted-foreground"
                      >
                        <span>{human(st)}</span>
                        <b className="text-foreground">{count}</b>
                      </div>
                    ))}
                  </div>
                );
              })}
            </div>
          </Card>
        </>
      ) : null}
    </div>
  );
}
