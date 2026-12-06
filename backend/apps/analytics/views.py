from django.shortcuts import render


def dashboard(request):
    # Temporary visual data. We will connect these figures to the database next.
    context = {
        "demo_mode": True,
        "dashboard_month": "December 2026",
        "metrics": [
            {"label": "Total members", "value": "386", "change": "+4.8%", "note": "vs. last month"},
            {"label": "Occupied beds", "value": "342 / 420", "change": "81.4%", "note": "current occupancy"},
            {"label": "Rent collected", "value": "₹18.6L", "change": "+6.2%", "note": "this month"},
            {"label": "Outstanding dues", "value": "₹2.4L", "change": "42 members", "note": "pending collection"},
        ],
        "branches": [
            {"name": "Komal Vilas – Main", "occupied": 92, "total": 110},
            {"name": "Komal Vilas – East", "occupied": 76, "total": 90},
            {"name": "Komal Vilas – West", "occupied": 68, "total": 80},
            {"name": "Komal Vilas – Annex", "occupied": 54, "total": 70},
        ],
        "monthly_collection": [
            ("Jul", 52), ("Aug", 61), ("Sep", 58), ("Oct", 73), ("Nov", 68), ("Dec", 84)
        ],
    }
    return render(request, "analytics/dashboard.html", context)
