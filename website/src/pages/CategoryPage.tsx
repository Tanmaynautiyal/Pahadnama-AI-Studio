import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertTriangle, Search } from "lucide-react";
import { Button } from "@studio-ui/button";
import { Card } from "@studio-ui/card";
import { Input } from "@studio-ui/input";
import { ArticleCard } from "../components/ArticleCard";
import { SeoHead } from "../components/SeoHead";
import {
  fetchArticles,
  SECTIONS,
  type CategoryMeta,
  type PublicArticle,
} from "../lib/api";

export default function CategoryPage({
  section,
}: {
  section: CategoryMeta;
}) {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialQ = searchParams.get("q") || "";
  const [query, setQuery] = useState(initialQ);
  const [activeCategory, setActiveCategory] = useState(
    section.slug === "stories" ? "" : section.slug,
  );
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<PublicArticle[]>([]);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setActiveCategory(section.slug === "stories" ? "" : section.slug);
    setPage(1);
  }, [section.slug]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    fetchArticles({
      category: activeCategory || undefined,
      q: searchParams.get("q") || undefined,
      page,
      page_size: 12,
    })
      .then((res) => {
        if (!active) return;
        setItems(res.items);
        setTotalPages(Math.max(1, res.meta.total_pages));
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Unable to load articles.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activeCategory, searchParams, page]);

  const submitSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    const trimmed = query.trim();
    setSearchParams(trimmed ? { q: trimmed } : {});
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 grid gap-8">
      <SeoHead title={section.label} description={section.tagline} />

      <div className="grid gap-3 max-w-3xl">
        <span className="text-xs uppercase tracking-[0.24em] text-primary font-semibold">
          Pahadnama Archive
        </span>
        <h1 className="font-display text-4xl sm:text-5xl">{section.label}</h1>
        <p className="text-base text-muted-foreground leading-relaxed">
          {section.tagline}
        </p>
      </div>

      {/* Seasonal & Travel Advisory */}
      <div className="rounded-lg border border-amber-300/70 bg-amber-50/70 dark:bg-amber-950/20 px-4 py-3 text-sm text-amber-950 dark:text-amber-200 flex items-start gap-2.5">
        <AlertTriangle size={16} className="shrink-0 mt-0.5" />
        <span>
          <strong>Travel &amp; Field Advisory:</strong> {section.advisoryNote}
        </span>
      </div>

      {/* Search + Category Filter Pills */}
      <div className="flex flex-col md:flex-row gap-4 md:items-center justify-between">
        <form onSubmit={submitSearch} className="flex gap-2 w-full md:max-w-sm">
          <div className="relative flex-1">
            <Search
              size={15}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
            />
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={`Search ${section.label.toLowerCase()}…`}
              className="pl-9"
            />
          </div>
          <Button type="submit" variant="outline">
            Filter
          </Button>
        </form>

        {section.slug === "stories" && (
          <div className="flex flex-wrap gap-1.5">
            <Button
              size="sm"
              variant={activeCategory === "" ? "primary" : "outline"}
              onClick={() => {
                setActiveCategory("");
                setPage(1);
              }}
            >
              All
            </Button>
            {SECTIONS.filter((s) => s.slug !== "stories").map((s) => (
              <Button
                key={s.slug}
                size="sm"
                variant={activeCategory === s.slug ? "primary" : "outline"}
                onClick={() => {
                  setActiveCategory(s.slug);
                  setPage(1);
                }}
              >
                {s.label}
              </Button>
            ))}
          </div>
        )}
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground py-8">Loading articles…</p>
      ) : error ? (
        <Card className="p-6 text-sm text-muted-foreground" role="alert">
          {error}
        </Card>
      ) : !items.length ? (
        <Card className="p-10 text-center text-sm text-muted-foreground">
          No approved articles match this filter yet.
        </Card>
      ) : (
        <>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {items.map((a) => (
              <ArticleCard key={a.id} article={a} />
            ))}
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-3 pt-4">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
              >
                Previous
              </Button>
              <span className="text-xs text-muted-foreground">
                Page {page} of {totalPages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
