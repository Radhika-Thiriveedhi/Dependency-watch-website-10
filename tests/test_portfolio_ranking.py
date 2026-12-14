"""Portfolio risk ranking and digest helper unit tests."""

from __future__ import annotations

from services.risk_analysis import build_portfolio_risk_digest, rank_top_risk_projects


def test_portfolio_digest_and_ranking():
    sample = [
        {"name": "A", "health_score": 85, "risk_count": 1, "critical_count": 0, "blocked_tasks": []},
        {"name": "B", "health_score": 40, "risk_count": 5, "critical_count": 2, "blocked_tasks": ["x"]},
        {"name": "C", "health_score": 65, "risk_count": 3, "critical_count": 1, "blocked_tasks": []},
    ]
    digest = build_portfolio_risk_digest(sample)
    assert digest["project_count"] == 3
    assert digest["avg_health_score"] == 63
    assert digest["critical_risks"] == 3
    assert digest["blocked_total"] == 1

    ranked = rank_top_risk_projects(sample, limit=2)
    assert [x["name"] for x in ranked] == ["B", "C"]
    assert build_portfolio_risk_digest([])["avg_health_score"] == 100



def test_portfolio_ranking_api_orders_by_lowest_health(seeded_client):
    from tests.conftest import login_as

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    res = seeded_client.get("/api/risks/portfolio-ranking?limit=3")
    assert res.status_code == 200
    items = res.get_json()["projects"]
    scores = [it["health_score"] for it in items]
    assert scores == sorted(scores)


def test_rank_top_risk_projects_clamps_limit_floor():
    from services.risk_analysis import rank_top_risk_projects

    assert len(rank_top_risk_projects([{'health_score': 50}, {'health_score': 80}], limit=0)) == 1
