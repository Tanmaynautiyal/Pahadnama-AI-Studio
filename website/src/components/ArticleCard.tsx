import { Link } from "react-router-dom";
import { AlertTriangle, BookOpen, Film } from "lucide-react";
import { Card } from "@studio-ui/card";
import type { PublicArticle } from "../lib/api";

export function ArticleCard({ article }: { article: PublicArticle }) {
  return (
    <Card className="overflow-hidden flex flex-col hover:border-primary/60 transition">
      {article.video && (
        <Link to={`/articles/${article.id}`} className="block relative aspect-video bg-muted">
          <img
            src={article.video.thumbnail_url}
            alt={article.title}
            className="w-full h-full object-cover"
            loading="lazy"
          />
          <span className="absolute bottom-2 right-2 bg-black/75 text-white text-xs px-2 py-0.5 rounded inline-flex items-center gap-1">
            <Film size={12} /> {article.video.duration_seconds}s
          </span>
        </Link>
      )}
      <div className="p-6 flex flex-col flex-1 gap-3">
        <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
          <span className="uppercase tracking-wider font-semibold text-primary">
            {article.category}
          </span>
          <time dateTime={article.published_at}>
            {new Date(article.published_at).toLocaleDateString(undefined, {
              year: "numeric",
              month: "short",
              day: "numeric",
            })}
          </time>
        </div>

        <Link to={`/articles/${article.id}`} className="group">
          <h3 className="font-display text-xl leading-snug group-hover:text-primary transition">
            {article.title}
          </h3>
        </Link>

        <p className="text-sm text-muted-foreground leading-relaxed line-clamp-3">
          {article.excerpt}
        </p>

        {article.advisory && (
          <div className="text-xs bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/50 text-amber-900 dark:text-amber-200 rounded-md p-2.5 flex items-start gap-2">
            <AlertTriangle size={14} className="shrink-0 mt-0.5" />
            <span className="line-clamp-2">{article.advisory}</span>
          </div>
        )}

        <div className="mt-auto pt-3 border-t border-border/60 flex items-center justify-between gap-2 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1 truncate">
            <BookOpen size={13} /> {article.source.title}
          </span>
          <span className="shrink-0">Credit: {article.credit}</span>
        </div>
      </div>
    </Card>
  );
}
