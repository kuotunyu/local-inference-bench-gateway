"""bench/analyze.py aggregation over raw concurrency batches."""

from __future__ import annotations

import json

from bench.analyze import build_concurrency_summary


def test_fully_failed_batches_count_as_zero_throughput(tmp_path):
    raw = tmp_path / "llamacpp" / "concurrency.jsonl"
    raw.parent.mkdir()
    batches = [
        {
            "concurrency": 1,
            "aggregate_tokens_per_sec": tok_s,
            "n_success": int(tok_s > 0),
            "n_failed": int(tok_s == 0),
            "requests": [],
            "vram_peak_delta_mb": 0.0,
            "vram_baseline_mb": 0.0,
        }
        for tok_s in (0.0, 0.0, 0.0, 80.0, 100.0)
    ]
    raw.write_text("\n".join(json.dumps(batch) for batch in batches), encoding="utf-8")

    [row] = build_concurrency_summary(tmp_path).to_dict("records")

    assert row["n_failed"] == 3
    assert row["median_aggregate_tok_s"] == 0.0
