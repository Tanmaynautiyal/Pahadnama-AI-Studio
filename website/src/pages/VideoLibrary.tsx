import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Film, Search } from "lucide-react";
import { Button } from "@studio-ui/button";
import { Card } from "@studio-ui/card";
import { Input } from "@studio-ui/input";
import { SeoHead } from "../components/SeoHead";
import { fetchVideos, SECTIONS, type PublicVideo } from "../lib/api";

export default function VideoLibrary() {
  const [query, setQuery] = useState("");
  const [submittedQ, setSubmittedQ] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const [videos, setVideos] = useState<PublicVideo[]>([]);
  const [totalPages, setTotalPages] = useState(1);
  const [activeVideo, setActiveVideo] = useState<PublicVideo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    fetchVideos({
      category: category || undefined,
      q: submittedQ || undefined,
      page,
      page_size: 12,
    })
      .then((res) => {
        if (!active) return;
        setVideos(res.items);
        setTotalPages(Math.max(1, res.meta.total_pages));
      })
      .catch((err) => {
        if (active)
          setError(
            err instanceof Error ? err.message : "Unable to load videos.",
          );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [category, submittedQ, page]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 grid gap-8">
      <SeoHead
        title="Video Library"
        description="Watch approved, rights-cleared documentary reels and films from across Uttarakhand."
      />

      <div className="grid gap-3 max-w-3xl">
        <span className="text-xs uppercase tracking-[0.24em] text-primary font-semibold">
          Pahadnama Films
        </span>
        <h1 className="font-display text-4xl sm:text-5xl">Video Library</h1>
        <p className="text-base text-muted-foreground leading-relaxed">
          Documentary reels and visual essays cleared for public viewing with
          verified narration and media attribution.
        </p>
      </div>

      <div className="flex flex-col md:flex-row gap-4 md:items-center justify-between">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setPage(1);
            setSubmittedQ(query.trim());
          }}
          className="flex gap-2 w-full md:max-w-sm"
        >
          <div className="relative flex-1">
            <Search
              size={15}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
            />
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search films…"
              className="pl-9"
            />
          </div>
          <Button type="submit" variant="outline">
            Search
          </Button>
        </form>

        <div className="flex flex-wrap gap-1.5">
          <Button
            size="sm"
            variant={category === "" ? "primary" : "outline"}
            onClick={() => {
              setCategory("");
              setPage(1);
            }}
          >
            All
          </Button>
          {SECTIONS.map((s) => (
            <Button
              key={s.slug}
              size="sm"
              variant={category === s.slug ? "primary" : "outline"}
              onClick={() => {
                setCategory(s.slug);
                setPage(1);
              }}
            >
              {s.label}
            </Button>
          ))}
        </div>
      </div>

      {activeVideo && (
        <Card className="overflow-hidden">
          <video
            controls
            autoPlay
            poster={activeVideo.thumbnail_url}
            src={activeVideo.stream_url}
            className="w-full max-h-[70vh] bg-black"
          />
          <div className="p-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-2xl">{activeVideo.title}</h2>
              <p className="text-xs text-muted-foreground mt-1">
                {activeVideo.duration_seconds}s · Credits:{" "}
                {Object.values(activeVideo.credits || {}).join(", ") ||
                  "Pahadnama Studio"}
              </p>
            </div>
            <div className="flex gap-2">
              {activeVideo.article_id && (
                <Link to={`/articles/${activeVideo.article_id}`}>
                  <Button size="sm" variant="outline">
                    Read Article
                  </Button>
                </Link>
              )}
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setActiveVideo(null)}
              >
                Close Player
              </Button>
            </div>
          </div>
        </Card>
      )}

      {loading ? (
        <p className="text-sm text-muted-foreground py-8">Loading videos…</p>
      ) : error ? (
        <Card className="p-6 text-sm text-muted-foreground" role="alert">
          {error}
        </Card>
      ) : !videos.length ? (
        <Card className="p-10 text-center grid gap-2 text-sm text-muted-foreground">
          <Film size={28} className="mx-auto text-primary" />
          <p>No rights-cleared videos have been published yet.</p>
        </Card>
      ) : (
        <>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {videos.map((v) => (
              <Card
                key={v.id}
                className="overflow-hidden flex flex-col hover:border-primary/60 transition"
              >
                <button
                  type="button"
                  onClick={() => setActiveVideo(v)}
                  className="block relative aspect-video bg-muted text-left"
                >
                  <img
                    src={v.thumbnail_url}
                    alt={v.title}
                    className="w-full h-full object-cover"
                    loading="lazy"
                  />
                  <span className="absolute bottom-2 right-2 bg-black/75 text-white text-xs px-2 py-0.5 rounded">
                    {v.duration_seconds}s
                  </span>
                </button>
                <div className="p-5 grid gap-2">
                  <div className="text-xs uppercase tracking-wider text-primary font-semibold">
                    {v.category || "Documentary"}
                  </div>
                  <h3 className="font-display text-lg">{v.title}</h3>
                  <p className="text-xs text-muted-foreground">
                    Credits:{" "}
                    {Object.values(v.credits || {}).join(", ") ||
                      "Pahadnama Studio"}
                  </p>
                </div>
              </Card>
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
