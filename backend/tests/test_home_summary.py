from app.api.routes import _executive_summary


def test_executive_summary_exposes_available_report_metrics():
    summary = _executive_summary(
        {
            "snapshot": {"id": 1},
            "analysis": {
                "summary": {
                    "total_receivables": 1200.0,
                    "overdue_total": 300.0,
                },
                "ageing_available": True,
            },
        },
        {
            "snapshot": {"id": 2},
            "analysis": {
                "summary": {
                    "total_payables": 800.0,
                    "overdue_total": 100.0,
                },
                "ageing_available": False,
            },
        },
        {
            "inventory_ageing": {
                "summary": {"over_90_value": 450.0},
            },
        },
        {
            "balance_sheet": {
                "snapshot": {"id": 3},
                "report": {"metrics": {"current_ratio": 1.5}},
            },
            "profit_loss": {
                "snapshot": {"id": 4},
                "report": {"metrics": {"gross_margin_pct": 22.5}},
            },
        },
    )

    assert summary == {
        "receivables": {
            "available": True,
            "total": 1200.0,
            "overdue": 300.0,
            "ageing_available": True,
        },
        "payables": {
            "available": True,
            "total": 800.0,
            "overdue": 100.0,
            "ageing_available": False,
        },
        "current_ratio": {"available": True, "value": 1.5},
        "gross_margin_pct": {"available": True, "value": 22.5},
        "inventory_over_90_value": {"available": True, "value": 450.0},
    }


def test_executive_summary_keeps_missing_metrics_unavailable():
    summary = _executive_summary(
        {"snapshot": None, "analysis": None},
        {"snapshot": None, "analysis": None},
        {"inventory_ageing": None},
        {
            "balance_sheet": {"snapshot": None, "report": None},
            "profit_loss": {"snapshot": None, "report": None},
        },
    )

    assert summary["receivables"]["available"] is False
    assert summary["receivables"]["total"] is None
    assert summary["payables"]["available"] is False
    assert summary["current_ratio"] == {"available": False, "value": None}
    assert summary["gross_margin_pct"] == {"available": False, "value": None}
    assert summary["inventory_over_90_value"] == {"available": False, "value": None}
