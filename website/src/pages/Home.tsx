import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Compass, Film, ShieldCheck } from "lucide-react";
import { Button } from "@studio-ui/button";
import { Card } from "@studio-ui/card";
import { ArticleCard } from "../components/ArticleCard";
import { SeoHead } from "../components/SeoHead";
import {
  fetchArticles,
  fetchVideos,
  SECTIONS,
  type PublicArticle,
  type PublicVideo,
} from "../lib/api";

export default function Home() {
  const [articles, setArticles] = useState<PublicArticle[]>([]);
  const [videos, setVideos] = useState<PublicVideo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchArticles({ page: 1, page_size: 6 }),
      fetchVideos({ page: 1, page_size: 3 }),
    ])
      .then(([artRes, vidRes]) => {
        if (!active) return;
        setArticles(artRes.items);
        setVideos(vidRes.items);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load journal");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <>
      <SeoHead
        title="Pahadnama — Stories, Culture & Trails of Uttarakhand"
        description="Explore verified stories, trekking guides, Himalayan flora, villages, history, and documentary films from Uttarakhand."
      />

      {/* Cinematic Himalayan Hero */}
      <section className="himalayan-hero text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 sm:py-28">
          <div className="max-w-2xl">
            <div className="text-xs uppercase tracking-[0.28em] text-amber-200/90 font-semibold mb-4 flex items-center gap-2">
              <Compass size={14} /> Garhwal · Kumaon · Himalaya
            </div>
            <h1 className="font-display text-4xl sm:text-6xl leading-[1.08] tracking-tight">
              Chronicles of the High Himalaya.
            </h1>
            <p className="mt-5 text-base sm:text-lg text-white/85 leading-relaxed">
              Pahadnama brings together verified research, mountain culture,
              botanical archives, and documentary films from across
              Uttarakhand — curated and reviewed in AI Studio.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/stories">
                <Button size="lg">
                  Explore Stories <ArrowRight size={16} />
                </Button>
              </Link>
              <Link to="/videos">
                <Button
                  size="lg"
                  variant="outline"
                  className="bg-white/10 border-white/30 text-white hover:bg-white/20"
                >
                  <Film size={16} /> Video Library
                </Button>
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Section Atlas */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14">
        <div className="flex items-end justify-between gap-4 mb-6">
          <div>
            <h2 className="font-display text-2xl sm:text-3xl">
              Explore Uttarakhand
            </h2>
            <p className="text-sm text-muted-foreground mt-1">
              Browse approved dispatches across nine thematic collections.
            </p>
          </div>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {SECTIONS.map((sec) => (
            <Link key={sec.slug} to={`/${sec.slug}`}>
              <Card className="p-5 h-full hover:border-primary transition flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <h3 className="font-display text-lg">{sec.label}</h3>
                  <ArrowRight size={16} className="text-primary" />
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed">
                  {sec.tagline}
                </p>
              </Card>
            </Link>
          ))}
        </div>
      </section>

      {/* Latest Approved Dispatches */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex items-center justify-between gap-4 mb-6">
          <h2 className="font-display text-2xl sm:text-3xl">
            Latest Approved Articles
          </h2>
          <Link
            to="/stories"
            className="text-sm font-medium text-primary hover:underline inline-flex items-center gap-1"
          >
            All stories <ArrowRight size={14} />
          </Link>
        </div>

        {loading ? (
          <p className="text-sm text-muted-foreground py-8">
            Loading approved dispatches…
          </p>
        ) : error ? (
          <Card className="p-6 text-sm text-muted-foreground" role="alert">
            {error}
          </Card>
        ) : !articles.length ? (
          <Card className="p-8 text-center grid gap-2">
            <ShieldCheck size={28} className="mx-auto text-primary" />
            <h3 className="font-display text-lg">
              Editorial Review in Progress
            </h3>
            <p className="text-sm text-muted-foreground max-w-md mx-auto">
              Only approved articles backed by verified research sources and
              cleared media credits appear here. Publish an approved article
              from AI Studio to feature it on Pahadnama.
            </p>
          </Card>
        ) : (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {articles.map((a) => (
              <ArticleCard key={a.id} article={a} />
            ))}
          </div>
        )}
      </section>

      {/* Featured Videos */}
      {videos.length > 0 && (
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
          <div className="flex items-center justify-between gap-4 mb-6">
            <h2 className="font-display text-2xl sm:text-3xl">
              From the Video Library
            </h2>
            <Link
              to="/videos"
              className="text-sm font-medium text-primary hover:underline inline-flex items-center gap-1"
            >
              View all <ArrowRight size={14} />
            </Link>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            {videos.map((v) => (
              <Card key={v.id} className="overflow-hidden">
                <Link to="/videos" className="block aspect-video bg-muted">
                  <img
                    src={v.thumbnail_url}
                    alt={v.title}
                    className="w-full h-full object-cover"
                    loading="lazy"
                  />
                </Link>
                <div className="p-4">
                  <div className="text-xs uppercase tracking-wider text-primary font-semibold">
                    {v.category || "Film"} · {v.duration_seconds}s
                  </div>
                  <h3 className="font-display text-lg mt-1">{v.title}</h3>
                </div>
              </Card>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
