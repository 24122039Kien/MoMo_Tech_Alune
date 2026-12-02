"""
Backtest of the end-of-month forecast (alune/insights): for every persona, every month with
four weeks of history before it, and cut days 5, 10, 15, 20, 25, forecast with only the
transactions up to the cut day and compare with what the month really came to.

Checks: how often the real total falls inside the "7 out of 10" range (should be near 70%),
and the error of the middle value against two naive baselines (pace so far, usual month).

    python scripts/eval_forecast.py            # prints the table
    python scripts/eval_forecast.py --report   # also writes model_results/INSIGHTS_backtest.md
    python scripts/eval_forecast.py --impl lgbm   # the trained model next to stats; needs
                                                  # alune/ml/artifacts/forecast/ (notebook)
"""

import argparse
import statistics
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from alune.insights import analyse, stats  # noqa: E402
from alune.insights.forecast import (  # noqa: E402
    LGBMForecaster,
    RemoteForecaster,
    SpendForecaster,
    StatsForecaster,
)
from alune.personas import by_persona_id  # noqa: E402

PERSONAS = ("p_an", "p_binh", "p_chi")
CUT_DAYS = (5, 10, 15, 20, 25)
MONTHS = [date(2026, m, 1) for m in range(4, 12)]


def cases(forecaster: SpendForecaster):
    for pid in PERSONAS:
        data = by_persona_id(pid)
        bills = [(date.fromisoformat(str(b["paid_date"])), b["amount"]) for b in data.bills]
        net = stats.net_of_refunds(list(data.transactions))
        for month in MONTHS:
            end = stats.month_end(month)
            actual = stats.by_day_of_month(net, month, 31)
            for cut in CUT_DAYS:
                as_of = month.replace(day=cut)
                seen = [t for t in data.transactions if stats.day_of(t) <= as_of]
                later = [(d, a) for d, a in bills if d > as_of]
                result = analyse(seen, as_of, later, forecaster)
                f = result.forecast
                pace = f.spent_so_far * end.day // cut
                yield pid, month, cut, actual, f, pace


def run(forecaster: SpendForecaster | None = None) -> dict:
    rows = list(cases(forecaster or StatsForecaster()))
    inside = [f.end_of_month.low <= actual <= f.end_of_month.high for *_, actual, f, _ in rows]

    def mape(get, part=rows) -> float:
        return 100 * statistics.mean(abs(get(r) - r[3]) / r[3] for r in part)

    with_past = [r for r in rows if r[4].usual_month]

    by_cut = {}
    for cut in CUT_DAYS:
        part = [r for r in rows if r[2] == cut]
        by_cut[cut] = (
            sum(r[4].end_of_month.low <= r[3] <= r[4].end_of_month.high for r in part) / len(part),
            100 * statistics.mean(abs(r[4].end_of_month.mid - r[3]) / r[3] for r in part),
        )
    return {
        "n": len(rows),
        "models": sorted({r[4].model for r in rows}),
        "coverage": sum(inside) / len(rows),
        "mape_model": mape(lambda r: r[4].end_of_month.mid),
        "mape_pace": mape(lambda r: r[5]),
        "mape_usual": mape(lambda r: r[4].usual_month, with_past),
        "mape_model_with_past": mape(lambda r: r[4].end_of_month.mid, with_past),
        "n_with_past": len(with_past),
        "by_cut": by_cut,
    }


def table(result: dict) -> str:
    lines = [
        f"Số lần dự báo: {result['n']} (3 persona x 8 tháng x 5 ngày cắt). "
        f"Model: {', '.join(result['models'])}",
        "",
        "| | Kết quả |",
        "|---|---|",
        f'| Số thật nằm trong khoảng "7 trên 10" | {100 * result["coverage"]:.0f}% (mục tiêu ~70%) |',  # noqa: E501
        f"| Sai số trung bình của số giữa (MAPE) | {result['mape_model']:.1f}% |",
        f"| Cách ngây thơ 1: tốc độ tiêu tới nay | {result['mape_pace']:.1f}% |",
        f"| Cách ngây thơ 2: trung vị các tháng trước (chỉ {result['n_with_past']} lần có tháng "
        f"trước; model trên cùng các lần đó: {result['mape_model_with_past']:.1f}%) "
        f"| {result['mape_usual']:.1f}% |",
        "",
        "| Ngày cắt | Trong khoảng | MAPE |",
        "|---|---|---|",
    ]
    for cut, (cov, err) in result["by_cut"].items():
        lines.append(f"| {cut} | {100 * cov:.0f}% | {err:.1f}% |")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--impl", choices=["stats", "lgbm", "remote"], default="stats")
    parser.add_argument("--url", default="", help="FORECAST_URL for --impl remote")
    args = parser.parse_args()
    text = table(run())
    if args.impl != "stats":
        other = LGBMForecaster() if args.impl == "lgbm" else RemoteForecaster(args.url, 10.0)
        text += f"\n\n## {args.impl} (cùng 120 lần, cùng hóa đơn)\n\n" + table(run(other))
    print(text)
    if args.report:
        name = "INSIGHTS_backtest" + ("" if args.impl == "stats" else f"_{args.impl}")
        out = ROOT.parent / "plan_and_report" / "model_results" / f"{name}.md"
        out.write_text(text + "\n", encoding="utf-8")
        print(f"\nwrote {out}")
