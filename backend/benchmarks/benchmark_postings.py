import math
import platform
import statistics
import sys
import time

from boolean_query import intersect, union


def make_postings(start, stop):
    return [{"doc_id": i} for i in range(start, stop)]


def measure(function, repeats=31):
    # Warm-up: avoid including initial execution overhead.
    for _ in range(2):
        function()

    samples = []

    for _ in range(repeats):
        start = time.perf_counter_ns()
        function()
        elapsed = time.perf_counter_ns() - start

        samples.append(elapsed / 1_000_000)

    ordered = sorted(samples)

    return {
        "median_ms": statistics.median(samples),
        "p95_ms": ordered[math.ceil(0.95 * len(ordered)) - 1],
        "min_ms": min(samples),
    }


def run_benchmark(size):
    # Each input contains `size` documents.
    # Approximately half of their document IDs overlap.
    a = make_postings(0, size)
    b = make_postings(size // 2, size + size // 2)

    expected_intersection = sorted(
        set(range(size)) & set(range(size // 2, size + size // 2))
    )

    expected_union = sorted(
        set(range(size)) | set(range(size // 2, size + size // 2))
    )

    # Validate correctness outside the timed sections.
    actual_intersection = [
        item["doc_id"] for item in intersect(a, b)
    ]

    actual_union = [
        item["doc_id"] for item in union(a, b)
    ]

    assert actual_intersection == expected_intersection
    assert actual_union == expected_union

    intersection_metrics = measure(lambda: intersect(a, b))
    union_metrics = measure(lambda: union(a, b))

    print(f"\nPosting-list size: {size:,}")

    for name, metrics in [
        ("Intersection", intersection_metrics),
        ("Union", union_metrics),
    ]:
        print(
            f"{name:15} "
            f"median={metrics['median_ms']:.3f} ms | "
            f"p95={metrics['p95_ms']:.3f} ms | "
            f"min={metrics['min_ms']:.3f} ms"
        )


def main():
    print("Searchr Posting-List Benchmarks")
    print("--------------------------------")
    print(f"Python: {sys.version.split()[0]}")
    print(f"Platform: {platform.platform()}")
    print("Warm-ups: 2 | Measured repetitions: 31")

    for size in [1_000, 10_000, 100_000]:
        run_benchmark(size)


if __name__ == "__main__":
    main()