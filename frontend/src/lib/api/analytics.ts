import { api } from "./client";

export type PlatformId = "facebook" | "instagram" | "youtube" | "x";

export interface AnalyticsSummary {
  views: number | null;
  reach: number | null;
  engagement: number | null;
  engagement_rate: number | null;
  watch_time_seconds: number | null;
  followers: number | null;
  audience_growth: number | null;
  published_posts: number;
}

export interface PlatformMetrics {
  platform: PlatformId;
  label: string;
  available: boolean;
  reason: string | null;
  account_name: string | null;
  views: number | null;
  reach: number | null;
  engagement: number | null;
  engagement_rate: number | null;
  watch_time_seconds: number | null;
  followers: number | null;
  audience_growth: number | null;
  post_count: number;
  synced_at: string | null;
}

export interface TimeseriesPoint {
  day: string;
  views: number | null;
  engagement: number | null;
  watch_time_seconds: number | null;
  followers: number | null;
}

export interface ContentPerformanceItem {
  delivery_id: number;
  post_id: number;
  title: string;
  platform: PlatformId | null;
  published_at: string;
  published_day: string;
  permalink: string | null;
  views: number | null;
  reach: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  saves: number | null;
  engagement: number | null;
  engagement_rate: number | null;
  watch_time_seconds: number | null;
  avg_watch_time_seconds: number | null;
  available: boolean;
  reason: string | null;
  synced_at: string | null;
}

export interface AnalyticsOverview {
  range: { from: string; to: string };
  platform_filter: PlatformId | null;
  meta_configured: boolean;
  summary: AnalyticsSummary;
  platforms: PlatformMetrics[];
  timeseries: TimeseriesPoint[];
  content: ContentPerformanceItem[];
  production: Record<string, Record<string, number>>;
}

export interface AnalyticsRecommendations {
  available: boolean;
  reason: string | null;
  provider: string | null;
  heading: string | null;
  recommendations: string | null;
  generated_at?: string;
}

export interface AnalyticsQuery {
  days?: number;
  from?: string;
  to?: string;
  platform?: PlatformId | "";
  refresh?: boolean;
}

export const analyticsApi = {
  overview: (q: AnalyticsQuery) =>
    api.get<AnalyticsOverview>("/analytics/overview", {
      days: q.days,
      from: q.from || undefined,
      to: q.to || undefined,
      platform: q.platform || undefined,
      refresh: q.refresh ? true : undefined,
    }),
  recommendations: (q: AnalyticsQuery) =>
    api.post<AnalyticsRecommendations>(
      `/analytics/recommendations${buildQs(q)}`,
    ),
};

function buildQs(q: AnalyticsQuery): string {
  const params = new URLSearchParams();
  if (q.days) params.set("days", String(q.days));
  if (q.from) params.set("from", q.from);
  if (q.to) params.set("to", q.to);
  if (q.platform) params.set("platform", q.platform);
  const s = params.toString();
  return s ? `?${s}` : "";
}
