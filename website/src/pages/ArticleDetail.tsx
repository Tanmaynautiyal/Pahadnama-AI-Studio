import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Calendar,
  ExternalLink,
  ShieldCheck,
  User,
} from "lucide-react";
import { Card } from "@studio-ui/card";
import { SeoHead } from "../components/SeoHead";
import { fetchArticle, type PublicArticle } from "../lib/api";

export default function ArticleDetail() {
  const { id } = useParams();
  const [article, setArticle] = useState<PublicArticle | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const num = Number(id);
    if (!Number.isInteger(num) || num <= 0) {
      setError("Invalid article identifier.");
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    fetchArticle(num)
      .then((res) => {
        if (active) setArticle(res);
      })
      .catch((err) => {
        if (active)
          setError(err instanceof Error ? err.message : "Article not found.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-16 text-sm text-muted-foreground">
        Loading article…
      </div>
    );
  }

  if (error || !article) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-16 grid gap-4">
        <Card className="p-6" role="alert">
          {error || "Article unavailable."}
        </Card>
        <Link
          to="/stories"
          className="text-sm text-primary inline-flex items-center gap-1 hover:underline"
        >
          <ArrowLeft size={14} /> Back to Stories
        </Link>
      </div>
    );
  }

  return (
    <article className="max-w-4xl mx-auto px-4 sm:px-6 py-12 grid gap-8">
      <SeoHead
        title={article.title}
        description={article.excerpt}
        type="article"
      />

      <Link
        to={`/${article.category === "tourism" ? "destinations" : article.category}`}
        className="text-sm text-primary inline-flex items-center gap-1.5 hover:underline w-fit"
      >
        <ArrowLeft size={14} /> Back to {article.category}
      </Link>

      <header className="grid gap-4">
        <span className="text-xs uppercase tracking-[0.24em] text-primary font-semibold">
          {article.category}
        </span>
        <h1 className="font-display text-3xl sm:text-5xl leading-[1.12]">
          {article.title}
        </h1>
        <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground pt-2 border-t border-border">
          <span className="inline-flex items-center gap-1.5">
            <User size={14} /> {article.author_name}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Calendar size={14} /> Published{" "}
            {new Date(article.published_at).toLocaleDateString()}
          </span>
          <span className="inline-flex items-center gap-1.5 text-primary">
            <ShieldCheck size={14} /> Reviewed{" "}
            {new Date(article.reviewed_at).toLocaleDateString()}
          </span>
        </div>
      </header>

      {article.advisory && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-950/30 p-4 text-sm text-amber-950 dark:text-amber-200 flex items-start gap-3">
          <AlertTriangle size={18} className="shrink-0 mt-0.5" />
          <div>
            <strong className="block mb-0.5">Travel &amp; Safety Advisory</strong>
            <p>{article.advisory}</p>
          </div>
        </div>
      )}

      {article.video && (
        <Card className="overflow-hidden">
          <video
            controls
            poster={article.video.thumbnail_url}
            src={article.video.stream_url}
            className="w-full max-h-[65vh] bg-black"
          />
          <div className="p-4 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>
              Film: <strong>{article.video.title}</strong> (
              {article.video.duration_seconds}s)
            </span>
            <a
              href={article.video.subtitles_url}
              target="_blank"
              rel="noreferrer"
              className="text-primary hover:underline"
            >
              Download Subtitles (.srt)
            </a>
          </div>
        </Card>
      )}

      <div className="prose prose-stone max-w-none text-base sm:text-lg leading-relaxed whitespace-pre-wrap">
        {article.body}
      </div>

      {/* Verified Source & Image Credits */}
      <Card className="p-6 grid gap-4 bg-muted/40">
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-1.5 flex items-center gap-1.5">
            <BookOpen size={14} /> Verified Research Source
          </h2>
          <a
            href={article.source.url}
            target="_blank"
            rel="noreferrer"
            className="text-sm font-medium text-primary hover:underline inline-flex items-center gap-1.5"
          >
            {article.source.title} <ExternalLink size={13} />
          </a>
          <p className="text-xs text-muted-foreground mt-1">
            Classification: {article.source.classification}
            {article.source.publication_date &&
              ` · Published ${article.source.publication_date}`}
          </p>
        </div>

        <div className="pt-3 border-t border-border/60 text-xs text-muted-foreground">
          <strong>Media &amp; Image Credits:</strong> {article.credit}
        </div>
      </Card>
    </article>
  );
}
