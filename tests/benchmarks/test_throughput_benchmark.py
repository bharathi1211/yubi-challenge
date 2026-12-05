"""Empirical performance benchmarks for the pure Decimal bond pricing engine.

Run directly (`python tests/benchmarks/test_throughput_benchmark.py`) or via pytest (`pytest tests/benchmarks -s`).
"""

import statistics
import time
import tracemalloc
from datetime import date
from decimal import Decimal

from app.engine.conventions import CompoundingConvention, CouponFrequency, DayCountConvention
from app.engine.pricing import build_pricing_output
from app.engine.types import BondSpec
from app.engine.ytm import solve_ytm


def _build_benchmark_bond(idx: int) -> BondSpec:
    freqs = (
        CouponFrequency.ANNUAL,
        CouponFrequency.SEMI_ANNUAL,
        CouponFrequency.QUARTERLY,
        CouponFrequency.MONTHLY,
    )
    convs = (
        DayCountConvention.ACT_ACT_ICMA,
        DayCountConvention.ACT_ACT_ISDA,
        DayCountConvention.ACT_360,
        DayCountConvention.ACT_365,
        DayCountConvention.US_30_360,
        DayCountConvention.E_30_360,
    )
    return BondSpec(
        isin_or_code=f"BENCH-{idx:04d}",
        issuer="Benchmark Issuer",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.0725"),
        issue_date=date(2024, 1, 15),
        maturity_date=date(2024 + 5 + (idx % 10), 1, 15),
        coupon_frequency=freqs[idx % len(freqs)],
        day_count_convention=convs[idx % len(convs)],
        currency="INR",
    )


def run_benchmarks(batch_size: int = 500) -> dict[str, float]:
    """Measure single-bond latency, batch throughput, YTM solver latency, and memory."""
    settle = date(2026, 6, 15)
    y = Decimal("0.0715")
    bonds = [_build_benchmark_bond(i) for i in range(batch_size)]

    # Warmup
    build_pricing_output(bonds[0], settle, y, CompoundingConvention.PERIODIC)

    # Measure throughput and latency without tracemalloc overhead
    latencies_us: list[float] = []
    batch_start = time.perf_counter()
    for bond in bonds:
        t0 = time.perf_counter_ns()
        build_pricing_output(bond, settle, y, CompoundingConvention.PERIODIC)
        latencies_us.append((time.perf_counter_ns() - t0) / 1000.0)
    batch_elapsed_s = time.perf_counter() - batch_start

    # Separate memory measurement pass
    tracemalloc.start()
    for bond in bonds[:50]:
        build_pricing_output(bond, settle, y, CompoundingConvention.PERIODIC)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    latencies_sorted = sorted(latencies_us)
    p50_us = statistics.median(latencies_sorted)
    p95_us = latencies_sorted[int(0.95 * len(latencies_sorted))]
    p99_us = latencies_sorted[int(0.99 * len(latencies_sorted))]
    throughput = batch_size / batch_elapsed_s

    # YTM solver benchmark (50 bonds)
    ytm_sample = bonds[:50]
    ytm_latencies_us: list[float] = []
    for bond in ytm_sample:
        priced = build_pricing_output(bond, settle, y, CompoundingConvention.PERIODIC)
        t0 = time.perf_counter_ns()
        solve_ytm(bond, settle, priced.clean_price, is_clean_price=True)
        ytm_latencies_us.append((time.perf_counter_ns() - t0) / 1000.0)

    ytm_p50_us = statistics.median(ytm_latencies_us)

    metrics = {
        "batch_size": float(batch_size),
        "batch_elapsed_s": batch_elapsed_s,
        "throughput_bonds_per_sec": throughput,
        "p50_latency_us": p50_us,
        "p95_latency_us": p95_us,
        "p99_latency_us": p99_us,
        "ytm_p50_latency_us": ytm_p50_us,
        "peak_memory_kb": peak_bytes / 1024.0,
    }
    return metrics


def test_pricing_engine_throughput_and_latency() -> None:
    """Verify pricing latency & throughput stay well within practical targets."""
    metrics = run_benchmarks(batch_size=300)
    print(
        f"\n[Benchmark] n={int(metrics['batch_size'])} | "
        f"throughput={metrics['throughput_bonds_per_sec']:.1f} bonds/s | "
        f"p50={metrics['p50_latency_us']:.1f} us | "
        f"p95={metrics['p95_latency_us']:.1f} us | "
        f"p99={metrics['p99_latency_us']:.1f} us | "
        f"ytm_p50={metrics['ytm_p50_latency_us']:.1f} us | "
        f"peak_mem={metrics['peak_memory_kb']:.1f} KB"
    )
    assert metrics["throughput_bonds_per_sec"] > 50.0
    assert metrics["p95_latency_us"] < 50_000.0


if __name__ == "__main__":
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "backend"))
    res = run_benchmarks(batch_size=500)
    for k, v in res.items():
        print(f"{k}: {v:.2f}")
