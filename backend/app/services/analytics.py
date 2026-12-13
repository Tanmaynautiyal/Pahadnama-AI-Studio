"""Centralized social media analytics, Meta Graph API insights caching, and AI recommendations."""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, ValidationAppError
from app.models.ai import Preferences
from app.models.automation import Connection, Delivery
from app.models.enums import SocialPlatform
from app.models.journal import Audience, Insight
from app.models.scheduled_post import ScheduledPost
from app.models.script import Script
from app.models.social_account import SocialAccount
from app.models.topic import Topic
from app.models.video import Video
from app.services import providers
from app.services import publishing as pub

logger = logging.getLogger(__name__)

CACHE_TTL = timedelta(minutes=15)

PLATFORM_LABELS: dict[str, str] = {
    "facebook": "Facebook Reels",
    "instagram": "Instagram Reels",
    "youtube": "YouTube",
    "x": "X",
}

UNAVAILABLE_PLATFORM_REASONS: dict[str, str] = {
    "youtube": "YouTube Analytics API is not configured (export-only).",
    "x": "X Analytics API integration is not configured.",
}


def sum_optional(values: Iterable[int | float | None]) -> int | float | None:
    """Sum numeric values, returning None if every input is None (unavailable)."""
    present = [v for v in values if v is not None]
    if not present:
        return None
    total = sum(present)
    return round(total, 2) if isinstance(total, float) else total


def compute_engagement_rate(
    engagement: int | None, views_or_reach: int | None
) -> float | None:
    """Return engagement percentage, or None when denominator or numerator is unavailable."""
    if engagement is None or views_or_reach is None or views_or_reach <= 0:
        return None
    return round((engagement / views_or_reach) * 100.0, 2)


def _extract_metric_map(insight_rows: list[dict[str, Any]]) -> dict[str, int | float]:
    """Parse Meta Graph API /insights response array into {metric_name: numeric_value}."""
    parsed: dict[str, int | float] = {}
    for entry in insight_rows:
        name = entry.get("name")
        values = entry.get("values") or []
        if not name or not values:
            continue
        raw = values[0].get("value")
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            parsed[name] = raw
        elif isinstance(raw, dict):
            # e.g., total_video_reactions_by_type_total -> sum reaction counts
            numeric = [v for v in raw.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
            if numeric:
                parsed[name] = sum(numeric)
    return parsed


def normalize_instagram_metrics(raw: dict[str, int | float]) -> dict[str, Any]:
    """Normalize Instagram Reel insights into canonical schema (None = unavailable)."""
    views = raw.get("views") if "views" in raw else raw.get("plays")
    reach = raw.get("reach")
    likes = raw.get("likes")
    comments = raw.get("comments")
    shares = raw.get("shares")
    saves = raw.get("saved")
    total_interactions = raw.get("total_interactions")
    engagement = (
        total_interactions
        if total_interactions is not None
        else sum_optional([likes, comments, shares, saves])
    )
    total_watch_ms = raw.get("ig_reels_video_view_total_time")
    avg_watch_ms = raw.get("ig_reels_avg_watch_time")
    return {
        "available": True,
        "reason": None,
        "views": int(views) if views is not None else None,
        "reach": int(reach) if reach is not None else None,
        "likes": int(likes) if likes is not None else None,
        "comments": int(comments) if comments is not None else None,
        "shares": int(shares) if shares is not None else None,
        "saves": int(saves) if saves is not None else None,
        "engagement": int(engagement) if engagement is not None else None,
        "watch_time_seconds": round(total_watch_ms / 1000.0, 1)
        if total_watch_ms is not None
        else None,
        "avg_watch_time_seconds": round(avg_watch_ms / 1000.0, 1)
        if avg_watch_ms is not None
        else None,
    }


def normalize_facebook_metrics(raw: dict[str, int | float]) -> dict[str, Any]:
    """Normalize Facebook Video/Reel insights into canonical schema (None = unavailable)."""
    views = raw.get("total_video_views")
    reach = raw.get("total_video_views_unique") or raw.get("total_video_impressions")
    likes = raw.get("total_video_reactions_by_type_total")
    comments = raw.get("total_video_comments")
    shares = raw.get("total_video_shares")
    engagement = sum_optional([likes, comments, shares])
    total_watch_ms = raw.get("total_video_view_total_time")
    avg_watch_ms = raw.get("total_video_avg_time_watched")
    return {
        "available": True,
        "reason": None,
        "views": int(views) if views is not None else None,
        "reach": int(reach) if reach is not None else None,
        "likes": int(likes) if likes is not None else None,
        "comments": int(comments) if comments is not None else None,
        "shares": int(shares) if shares is not None else None,
        "saves": None,  # Not exposed via Facebook video_insights
        "engagement": int(engagement) if engagement is not None else None,
        "watch_time_seconds": round(total_watch_ms / 1000.0, 1)
        if total_watch_ms is not None
        else None,
        "avg_watch_time_seconds": round(avg_watch_ms / 1000.0, 1)
        if avg_watch_ms is not None
        else None,
    }


async def _fetch_instagram_delivery(
    client: httpx.AsyncClient, access: str, remote_id: str
) -> dict[str, Any]:
    try:
        resp = await pub.graph(
            client,
            f"{remote_id}/insights",
            access,
            metric="views,plays,reach,likes,comments,shares,saved,total_interactions,ig_reels_avg_watch_time,ig_reels_video_view_total_time",
        )
        return normalize_instagram_metrics(_extract_metric_map(resp.get("data", [])))
    except AppError as exc:
        # Fallback for older/newer Graph API metric sets if a specific metric is rejected
        try:
            resp = await pub.graph(
                client,
                f"{remote_id}/insights",
                access,
                metric="plays,reach,likes,comments,shares,saved,total_interactions",
            )
            return normalize_instagram_metrics(_extract_metric_map(resp.get("data", [])))
        except AppError:
            return {"available": False, "reason": exc.message}


async def _fetch_facebook_delivery(
    client: httpx.AsyncClient, access: str, remote_id: str
) -> dict[str, Any]:
    try:
        resp = await pub.graph(
            client,
            f"{remote_id}/video_insights",
            access,
            metric="total_video_views,total_video_views_unique,total_video_impressions,total_video_avg_time_watched,total_video_view_total_time,total_video_reactions_by_type_total,total_video_comments,total_video_shares",
        )
        return normalize_facebook_metrics(_extract_metric_map(resp.get("data", [])))
    except AppError as exc:
        return {"available": False, "reason": exc.message}


async def _fetch_account_followers(
    client: httpx.AsyncClient, access: str, account: SocialAccount
) -> int | None:
    fields = (
        "followers_count"
        if account.platform == SocialPlatform.INSTAGRAM
        else "followers_count,fan_count"
    )
    data = await pub.graph(client, account.external_account_id, access, fields=fields)
    val = data.get("followers_count")
    if val is None and account.platform == SocialPlatform.FACEBOOK:
        val = data.get("fan_count")
    return int(val) if isinstance(val, (int, float)) and not isinstance(val, bool) else None


async def sync_analytics(
    db: AsyncSession, user_id: int, *, force: bool = False
) -> dict[str, str]:
    """Sync authorized Meta accounts and published deliveries into cached DB tables.

    Returns {platform: status_message} for any accounts that could not be synced.
    """
    account_errors: dict[str, str] = {}
    if not pub.configured():
        return account_errors

    now = datetime.now(UTC)
    today = now.date()

    accounts = list(
        await db.scalars(
            select(SocialAccount).where(
                SocialAccount.user_id == user_id,
                SocialAccount.platform.in_([SocialPlatform.FACEBOOK, SocialPlatform.INSTAGRAM]),
            )
        )
    )
    if not accounts:
        return account_errors

    async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
        for account in accounts:
            platform = account.platform.value
            link = await db.get(Connection, account.id)
            if not account.is_active or not link:
                account_errors[platform] = "Account disconnected. Reconnect in Settings."
                continue

            # Check if we already have fresh audience + delivery caches within TTL
            latest_audience = await db.get(Audience, (account.id, today))
            audience_fresh = (
                not force
                and latest_audience is not None
                and (now - latest_audience.sampled) < CACHE_TTL
            )

            deliveries = list(
                await db.execute(
                    select(Delivery, ScheduledPost, Insight)
                    .join(ScheduledPost, Delivery.post_id == ScheduledPost.id)
                    .outerjoin(Insight, Insight.delivery == Delivery.id)
                    .where(
                        Delivery.user_id == user_id,
                        Delivery.state == "published",
                        Delivery.remote_id.is_not(None),
                        ScheduledPost.social_account_id == account.id,
                    )
                )
            )
            stale_deliveries = [
                (d, p, ins)
                for d, p, ins in deliveries
                if force or ins is None or (now - ins.sampled) >= CACHE_TTL
            ]

            if audience_fresh and not stale_deliveries:
                continue

            try:
                access = await pub.refresh(client, account, link, insights=True)
            except AppError as exc:
                account_errors[platform] = exc.message
                continue
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                account_errors[platform] = "Unable to reach Meta Graph API."
                continue

            if not audience_fresh:
                try:
                    followers = await _fetch_account_followers(client, access, account)
                    if followers is not None:
                        await db.execute(
                            pg_insert(Audience)
                            .values(
                                account=account.id,
                                day=today,
                                followers=followers,
                                sampled=now,
                            )
                            .on_conflict_do_update(
                                index_elements=["account", "day"],
                                set_={"followers": followers, "sampled": now},
                            )
                        )
                except (AppError, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                    account_errors[platform] = (
                        exc.message if isinstance(exc, AppError) else "Failed to fetch audience count."
                    )

            for delivery, _post, _ins in stale_deliveries:
                try:
                    if platform == "instagram":
                        metrics = await _fetch_instagram_delivery(
                            client, access, delivery.remote_id
                        )
                    else:
                        metrics = await _fetch_facebook_delivery(
                            client, access, delivery.remote_id
                        )
                except (httpx.HTTPError, ValueError, KeyError, TypeError):
                    metrics = {
                        "available": False,
                        "reason": "Meta Graph API request failed.",
                    }

                await db.execute(
                    pg_insert(Insight)
                    .values(delivery=delivery.id, metrics=metrics, sampled=now)
                    .on_conflict_do_update(
                        index_elements=["delivery"],
                        set_={"metrics": metrics, "sampled": now},
                    )
                )

        await db.commit()
    return account_errors


async def _production_counts(db: AsyncSession) -> dict[str, dict[str, int]]:
    """Return real DB counts by status for studio production entities."""
    models = {
        "topics": Topic,
        "scripts": Script,
        "videos": Video,
        "scheduled_posts": ScheduledPost,
    }
    counts: dict[str, dict[str, int]] = {}
    for key, model in models.items():
        rows = await db.execute(
            select(model.status, func.count()).group_by(model.status)
        )
        counts[key] = {
            (status.value if hasattr(status, "value") else str(status)): int(total)
            for status, total in rows
        }
    return counts


def build_analytics_payload(
    *,
    accounts: list[SocialAccount],
    connections: dict[int, Connection],
    audience_rows: list[Audience],
    delivery_rows: list[tuple[Delivery, ScheduledPost, Insight | None]],
    production_counts: dict[str, dict[str, int]],
    account_errors: dict[str, str],
    date_from: date,
    date_to: date,
    platform_filter: str | None = None,
) -> dict[str, Any]:
    """Pure, centralized aggregation of cached social metrics and production counts."""
    filtered_deliveries = []
    for d, p, ins in delivery_rows:
        pub_dt = p.published_at or p.scheduled_for
        if pub_dt is None:
            continue
        pub_day = pub_dt.astimezone(UTC).date()
        if not (date_from <= pub_day <= date_to):
            continue
        plat = (d.metadata_snapshot or {}).get("platform")
        if platform_filter and plat != platform_filter:
            continue
        filtered_deliveries.append((d, p, ins, pub_day, plat))

    # Group audience samples by account and day
    audience_by_account: dict[int, list[Audience]] = defaultdict(list)
    for row in audience_rows:
        if date_from <= row.day <= date_to:
            audience_by_account[row.account].append(row)
    for rows in audience_by_account.values():
        rows.sort(key=lambda r: r.day)

    # Build content performance items
    content_items: list[dict[str, Any]] = []
    for d, p, ins, pub_day, plat in filtered_deliveries:
        snap = d.metadata_snapshot or {}
        metrics = (ins.metrics if ins else None) or {}
        available = bool(metrics.get("available"))
        reason = metrics.get("reason")
        if ins is None:
            available = False
            reason = account_errors.get(plat or "") or (
                "Meta integration is not configured."
                if not pub.configured()
                else "Insights not yet synced."
            )

        views = metrics.get("views") if available else None
        reach = metrics.get("reach") if available else None
        engagement = metrics.get("engagement") if available else None
        denom = views if (views is not None and views > 0) else reach
        eng_rate = compute_engagement_rate(engagement, denom) if available else None

        content_items.append(
            {
                "delivery_id": d.id,
                "post_id": p.id,
                "title": snap.get("title") or p.caption[:60] or f"Post #{p.id}",
                "platform": plat,
                "published_at": (p.published_at or p.scheduled_for).isoformat(),
                "published_day": pub_day.isoformat(),
                "permalink": p.external_post_url,
                "views": views,
                "reach": reach,
                "likes": metrics.get("likes") if available else None,
                "comments": metrics.get("comments") if available else None,
                "shares": metrics.get("shares") if available else None,
                "saves": metrics.get("saves") if available else None,
                "engagement": engagement,
                "engagement_rate": eng_rate,
                "watch_time_seconds": metrics.get("watch_time_seconds") if available else None,
                "avg_watch_time_seconds": metrics.get("avg_watch_time_seconds") if available else None,
                "available": available,
                "reason": reason,
                "synced_at": ins.sampled.isoformat() if ins else None,
            }
        )

    # Sort content by views desc (unavailable last), then published_at desc
    content_items.sort(
        key=lambda c: (
            c["views"] is not None,
            c["views"] if c["views"] is not None else -1,
            c["published_at"],
        ),
        reverse=True,
    )

    # Platform comparison cards
    accounts_by_platform: dict[str, SocialAccount] = {
        a.platform.value: a for a in accounts
    }
    platforms_to_report = (
        [platform_filter]
        if platform_filter in PLATFORM_LABELS
        else list(PLATFORM_LABELS.keys())
    )
    platform_cards: list[dict[str, Any]] = []
    for plat in platforms_to_report:
        acc = accounts_by_platform.get(plat)
        plat_content = [c for c in content_items if c["platform"] == plat]
        has_synced_content = any(c["available"] for c in plat_content)

        if plat in UNAVAILABLE_PLATFORM_REASONS:
            available = False
            reason = UNAVAILABLE_PLATFORM_REASONS[plat]
        elif not pub.configured():
            available = False
            reason = "Meta API is not configured on this server."
        elif not acc or not acc.is_active or acc.id not in connections:
            available = False
            reason = f"Connect a {PLATFORM_LABELS[plat]} account in Settings."
        elif plat in account_errors and not has_synced_content:
            available = False
            reason = account_errors[plat]
        else:
            available = True
            reason = account_errors.get(plat)

        samples = audience_by_account.get(acc.id, []) if acc else []
        followers_latest = samples[-1].followers if samples else None
        audience_growth = (
            (samples[-1].followers - samples[0].followers) if len(samples) >= 2 else None
        )
        synced_times = [
            s.sampled for s in samples
        ] + [
            datetime.fromisoformat(c["synced_at"])
            for c in plat_content
            if c["synced_at"]
        ]
        last_synced = max(synced_times).isoformat() if synced_times else None

        views_sum = sum_optional(c["views"] for c in plat_content)
        reach_sum = sum_optional(c["reach"] for c in plat_content)
        eng_sum = sum_optional(c["engagement"] for c in plat_content)
        watch_sum = sum_optional(c["watch_time_seconds"] for c in plat_content)
        denom = views_sum if (views_sum is not None and views_sum > 0) else reach_sum

        platform_cards.append(
            {
                "platform": plat,
                "label": PLATFORM_LABELS[plat],
                "available": available,
                "reason": reason,
                "account_name": acc.account_name if acc else None,
                "views": views_sum,
                "reach": reach_sum,
                "engagement": eng_sum,
                "engagement_rate": compute_engagement_rate(eng_sum, denom),
                "watch_time_seconds": watch_sum,
                "followers": followers_latest,
                "audience_growth": audience_growth,
                "post_count": len(plat_content),
                "synced_at": last_synced,
            }
        )

    # Overall summary across selected platforms
    total_views = sum_optional(p["views"] for p in platform_cards)
    total_reach = sum_optional(p["reach"] for p in platform_cards)
    total_engagement = sum_optional(p["engagement"] for p in platform_cards)
    total_watch = sum_optional(p["watch_time_seconds"] for p in platform_cards)
    total_followers = sum_optional(p["followers"] for p in platform_cards)
    total_growth = sum_optional(p["audience_growth"] for p in platform_cards)
    summary_denom = (
        total_views if (total_views is not None and total_views > 0) else total_reach
    )

    # Daily timeseries across range (only real observations; None where not sampled)
    daily_content: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in content_items:
        daily_content[c["published_day"]].append(c)

    daily_followers: dict[str, list[int]] = defaultdict(list)
    for acc_id, samples in audience_by_account.items():
        acc = next((a for a in accounts if a.id == acc_id), None)
        if not acc or (platform_filter and acc.platform.value != platform_filter):
            continue
        for s in samples:
            daily_followers[s.day.isoformat()].append(s.followers)

    all_days = sorted(set(daily_content.keys()) | set(daily_followers.keys()))
    timeseries = []
    for day_str in all_days:
        items = daily_content.get(day_str, [])
        f_vals = daily_followers.get(day_str, [])
        timeseries.append(
            {
                "day": day_str,
                "views": sum_optional(i["views"] for i in items),
                "engagement": sum_optional(i["engagement"] for i in items),
                "watch_time_seconds": sum_optional(i["watch_time_seconds"] for i in items),
                "followers": sum(f_vals) if f_vals else None,
            }
        )

    return {
        "range": {"from": date_from.isoformat(), "to": date_to.isoformat()},
        "platform_filter": platform_filter,
        "meta_configured": pub.configured(),
        "summary": {
            "views": total_views,
            "reach": total_reach,
            "engagement": total_engagement,
            "engagement_rate": compute_engagement_rate(total_engagement, summary_denom),
            "watch_time_seconds": total_watch,
            "followers": total_followers,
            "audience_growth": total_growth,
            "published_posts": len(content_items),
        },
        "platforms": platform_cards,
        "timeseries": timeseries,
        "content": content_items,
        "production": production_counts,
    }


async def get_analytics_overview(
    db: AsyncSession,
    user_id: int,
    *,
    date_from: date,
    date_to: date,
    platform: str | None = None,
    refresh: bool = False,
) -> dict[str, Any]:
    """Sync if needed and return aggregated real analytics."""
    account_errors = await sync_analytics(db, user_id, force=refresh)

    accounts = list(
        await db.scalars(
            select(SocialAccount).where(SocialAccount.user_id == user_id)
        )
    )
    account_ids = [a.id for a in accounts]
    connections: dict[int, Connection] = {}
    audience_rows: list[Audience] = []
    if account_ids:
        conns = list(
            await db.scalars(
                select(Connection).where(Connection.account_id.in_(account_ids))
            )
        )
        connections = {c.account_id: c for c in conns}
        audience_rows = list(
            await db.scalars(
                select(Audience).where(
                    Audience.account.in_(account_ids),
                    Audience.day >= date_from,
                    Audience.day <= date_to,
                )
            )
        )

    delivery_rows = list(
        await db.execute(
            select(Delivery, ScheduledPost, Insight)
            .join(ScheduledPost, Delivery.post_id == ScheduledPost.id)
            .outerjoin(Insight, Insight.delivery == Delivery.id)
            .where(
                Delivery.user_id == user_id,
                Delivery.state == "published",
            )
            .order_by(Delivery.id.desc())
        )
    )
    prod = await _production_counts(db)

    return build_analytics_payload(
        accounts=accounts,
        connections=connections,
        audience_rows=audience_rows,
        delivery_rows=delivery_rows,
        production_counts=prod,
        account_errors=account_errors,
        date_from=date_from,
        date_to=date_to,
        platform_filter=platform,
    )


async def generate_recommendations(
    db: AsyncSession,
    user_id: int,
    *,
    date_from: date,
    date_to: date,
    platform: str | None = None,
) -> dict[str, Any]:
    """Generate AI content recommendations strictly grounded in actual synced metrics."""
    overview = await get_analytics_overview(
        db, user_id, date_from=date_from, date_to=date_to, platform=platform, refresh=False
    )
    available_content = [c for c in overview["content"] if c["available"]]
    has_audience = overview["summary"]["followers"] is not None
    if not available_content and not has_audience:
        return {
            "available": False,
            "reason": "No synced social media metrics are available in this date range. Connect an authorized Meta account with Insights permissions and sync published posts first.",
            "provider": None,
            "heading": None,
            "recommendations": None,
        }

    pref = await db.get(Preferences, user_id)
    if not pref or not pref.providers:
        return {
            "available": False,
            "reason": "Configure an AI provider (Gemini or OpenRouter) in Settings to generate metric-backed recommendations.",
            "provider": None,
            "heading": None,
            "recommendations": None,
        }

    metrics_snapshot = {
        "range": overview["range"],
        "summary": overview["summary"],
        "platforms": [
            {
                "platform": p["platform"],
                "available": p["available"],
                "views": p["views"],
                "engagement": p["engagement"],
                "engagement_rate": p["engagement_rate"],
                "watch_time_seconds": p["watch_time_seconds"],
                "followers": p["followers"],
                "audience_growth": p["audience_growth"],
                "post_count": p["post_count"],
            }
            for p in overview["platforms"]
            if p["available"]
        ],
        "top_posts": [
            {
                "title": c["title"],
                "platform": c["platform"],
                "views": c["views"],
                "engagement": c["engagement"],
                "engagement_rate": c["engagement_rate"],
                "watch_time_seconds": c["watch_time_seconds"],
            }
            for c in available_content[:10]
        ],
    }

    prompt = (
        "You are a senior social media analyst for Pahadnama (Uttarakhand culture, nature, and heritage). "
        "Analyze ONLY the actual social media metrics provided below. "
        "Do NOT invent or extrapolate numbers that are not in the JSON. "
        "Where a metric is null, explicitly note it is unavailable. "
        "Provide 3-5 concrete, actionable content and scheduling recommendations citing the exact numbers from the data. "
        'Return JSON with keys "heading" and "body".\n\n'
        f"METRICS_JSON:\n{metrics_snapshot}"
    )

    try:
        output, used_provider = await providers.generate(pref, prompt)
    except AppError as exc:
        raise ValidationAppError(exc.message) from None

    return {
        "available": True,
        "reason": None,
        "provider": used_provider,
        "heading": output.heading,
        "recommendations": output.body,
        "generated_at": datetime.now(UTC).isoformat(),
    }
