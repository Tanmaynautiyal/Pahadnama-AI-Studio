"""Unit tests for centralized analytics calculations and public Pahadnama rules."""

from datetime import UTC, date, datetime, timedelta

from app.models.automation import Connection, Delivery
from app.models.enums import ScheduledPostStatus, SocialPlatform, VideoStatus
from app.models.journal import Audience, Insight
from app.models.scheduled_post import ScheduledPost
from app.models.social_account import SocialAccount
from app.services import analytics as svc
from app.services import journal as jsvc


def test_sum_optional_distinguishes_unavailable_from_zero():
    assert svc.sum_optional([None, None]) is None
    assert svc.sum_optional([]) is None
    assert svc.sum_optional([0, None]) == 0
    assert svc.sum_optional([0, 0]) == 0
    assert svc.sum_optional([12, None, 8]) == 20


def test_compute_engagement_rate_handles_missing_and_zero_denominators():
    assert svc.compute_engagement_rate(None, 100) is None
    assert svc.compute_engagement_rate(10, None) is None
    assert svc.compute_engagement_rate(10, 0) is None
    assert svc.compute_engagement_rate(0, 100) == 0.0
    assert svc.compute_engagement_rate(25, 200) == 12.5


def test_normalize_instagram_and_facebook_metrics():
    ig = svc.normalize_instagram_metrics(
        {
            "plays": 1200,
            "reach": 950,
            "likes": 80,
            "comments": 10,
            "shares": 5,
            "saved": 15,
            "ig_reels_video_view_total_time": 45500,
            "ig_reels_avg_watch_time": 7200,
        }
    )
    assert ig["available"] is True
    assert ig["views"] == 1200
    assert ig["engagement"] == 110
    assert ig["watch_time_seconds"] == 45.5
    assert ig["avg_watch_time_seconds"] == 7.2

    fb = svc.normalize_facebook_metrics(
        {
            "total_video_views": 0,
            "total_video_reactions_by_type_total": 0,
            "total_video_comments": 0,
            "total_video_shares": 0,
        }
    )
    assert fb["available"] is True
    assert fb["views"] == 0
    assert fb["engagement"] == 0
    assert fb["saves"] is None
    assert fb["watch_time_seconds"] is None


def test_build_analytics_payload_preserves_unavailable_and_computes_growth(monkeypatch):
    monkeypatch.setattr(svc.pub, "configured", lambda: True)
    now = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
    acc = SocialAccount(
        id=1,
        user_id=1,
        platform=SocialPlatform.INSTAGRAM,
        external_account_id="12345",
        account_name="pahadnama_ig",
        is_active=True,
    )
    conn = Connection(
        account_id=1,
        page="999",
        encrypted="enc",
        expires=now + timedelta(days=30),
    )
    aud1 = Audience(account=1, day=date(2026, 12, 1), followers=1000, sampled=now)
    aud2 = Audience(account=1, day=date(2026, 12, 10), followers=1125, sampled=now)

    post = ScheduledPost(
        id=10,
        video_id=1,
        social_account_id=1,
        caption="Valley of Flowers",
        status=ScheduledPostStatus.PUBLISHED,
        scheduled_for=now - timedelta(days=2),
        published_at=now - timedelta(days=2),
        external_post_url="https://www.instagram.com/reel/abc/",
    )
    delivery = Delivery(
        id=20,
        post_id=10,
        user_id=1,
        state="published",
        file_digest="abc",
        fingerprint="fp",
        metadata_snapshot={"platform": "instagram", "title": "Valley of Flowers"},
    )
    insight = Insight(
        delivery=20,
        metrics={
            "available": True,
            "views": 500,
            "reach": 420,
            "likes": 40,
            "comments": 5,
            "shares": 5,
            "saves": 10,
            "engagement": 60,
            "watch_time_seconds": 120.0,
            "avg_watch_time_seconds": 8.5,
        },
        sampled=now,
    )

    payload = svc.build_analytics_payload(
        accounts=[acc],
        connections={1: conn},
        audience_rows=[aud1, aud2],
        delivery_rows=[(delivery, post, insight)],
        production_counts={"topics": {"ready": 2}},
        account_errors={},
        date_from=date(2026, 12, 1),
        date_to=date(2026, 12, 13),
    )

    assert payload["summary"]["views"] == 500
    assert payload["summary"]["engagement"] == 60
    assert payload["summary"]["engagement_rate"] == 12.0
    assert payload["summary"]["watch_time_seconds"] == 120.0
    assert payload["summary"]["followers"] == 1125
    assert payload["summary"]["audience_growth"] == 125

    by_plat = {p["platform"]: p for p in payload["platforms"]}
    assert by_plat["instagram"]["available"] is True
    assert by_plat["facebook"]["available"] is False
    assert by_plat["youtube"]["available"] is False
    assert by_plat["youtube"]["views"] is None
    assert by_plat["x"]["available"] is False


def test_public_category_aliases():
    assert "tourism" in jsvc._category_filter_values("destinations")
    assert "himalayan biodiversity" in jsvc._category_filter_values("plants")
    assert "folklore" in jsvc._category_filter_values("stories")
    assert jsvc._category_filter_values(None) is None
    assert VideoStatus.COMPLETED.value == "completed"
