export interface PublicSource {
  id: number;
  title: string;
  url: string;
  publication_date: string | null;
  classification: string;
}

export interface PublicVideo {
  id: number;
  title: string;
  duration_seconds: number;
  category?: string;
  article_id?: number | null;
  topic_title?: string | null;
  script_title?: string | null;
  published_at?: string;
  stream_url: string;
  thumbnail_url: string;
  subtitles_url: string;
  credits: Record<string, string>;
}

export interface PublicArticle {
  id: number;
  title: string;
  body: string;
  excerpt: string;
  category: string;
  advisory: string;
  credit: string;
  author_name: string;
  reviewed_at: string;
  published_at: string;
  source: PublicSource;
  video: PublicVideo | null;
}

export interface PaginatedResponse<T> {
  items: T[];
  meta: {
    page: number;
    page_size: number;
    total_items: number;
    total_pages: number;
  };
}

export interface CategoryMeta {
  slug: string;
  label: string;
  tagline: string;
  advisoryNote: string;
}

export const SECTIONS: CategoryMeta[] = [
  {
    slug: "destinations",
    label: "Destinations",
    tagline: "Sacred valleys, hill towns, and high-altitude sanctuaries across Garhwal and Kumaon.",
    advisoryNote: "Check seasonal road and weather bulletins before travelling to upper-valley districts.",
  },
  {
    slug: "trekking",
    label: "Trekking",
    tagline: "Alpine meadows, glacier moraines, and historic pilgrim footpaths.",
    advisoryNote: "Follow forest department permits, local guides, and acclimatization protocols.",
  },
  {
    slug: "culture",
    label: "Culture",
    tagline: "Living folk traditions, Jagar oral epics, architecture, and seasonal fairs.",
    advisoryNote: "Respect local temple customs, photography etiquette, and community spaces.",
  },
  {
    slug: "history",
    label: "History",
    tagline: "Katyuri and Chand dynasties, trade routes, and documented Himalayan heritage.",
    advisoryNote: "Preserve archaeological sites and heritage stone carvings.",
  },
  {
    slug: "villages",
    label: "Villages",
    tagline: "Stone-and-deodar settlements preserving terraced agriculture and mountain craft.",
    advisoryNote: "Support homestays and carry out all non-biodegradable waste.",
  },
  {
    slug: "mountains",
    label: "Mountains",
    tagline: "Garhwal and Kumaon massifs, passes, watersheds, and glacial headwaters.",
    advisoryNote: "High-altitude weather shifts rapidly; consult IMD mountain forecasts.",
  },
  {
    slug: "plants",
    label: "Himalayan Plants",
    tagline: "Sub-alpine flora, sacred groves, cedar forests, and documented botanical heritage.",
    advisoryNote: "Protected species must never be harvested or disturbed in reserve areas.",
  },
  {
    slug: "flowers",
    label: "Flowers",
    tagline: "Monsoon blooms of the Valley of Flowers, rhododendrons, and alpine wildflowers.",
    advisoryNote: "Stay on marked trails inside national parks and biosphere reserves.",
  },
  {
    slug: "stories",
    label: "Stories",
    tagline: "Longform narratives, oral folklore, and field dispatches from the hills.",
    advisoryNote: "All published dispatches cite verified sources and editorial review dates.",
  },
];

async function fetchJson<T>(url: string): Promise<T> {
  const resp = await fetch(url);
  if (!resp.ok) {
    throw new Error(`Failed to load (${resp.status})`);
  }
  return resp.json() as Promise<T>;
}

export async function fetchArticles(params: {
  category?: string;
  q?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedResponse<PublicArticle>> {
  const qs = new URLSearchParams();
  if (params.category) qs.set("category", params.category);
  if (params.q) qs.set("q", params.q);
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const raw = await fetchJson<{
    data: PublicArticle[];
    meta: PaginatedResponse<PublicArticle>["meta"];
  }>(`/api/v1/public/articles?${qs.toString()}`);
  return { items: raw.data, meta: raw.meta };
}

export async function fetchArticle(id: number): Promise<PublicArticle> {
  const raw = await fetchJson<{ data: PublicArticle }>(
    `/api/v1/public/articles/${id}`,
  );
  return raw.data;
}

export async function fetchVideos(params: {
  category?: string;
  q?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedResponse<PublicVideo>> {
  const qs = new URLSearchParams();
  if (params.category) qs.set("category", params.category);
  if (params.q) qs.set("q", params.q);
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const raw = await fetchJson<{
    data: PublicVideo[];
    meta: PaginatedResponse<PublicVideo>["meta"];
  }>(`/api/v1/public/videos?${qs.toString()}`);
  return { items: raw.data, meta: raw.meta };
}
