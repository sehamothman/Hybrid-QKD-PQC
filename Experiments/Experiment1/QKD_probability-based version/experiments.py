# Performance experiments for the two hybrid key combiners (XOR and HKDF Cascade)
#
# Both tests use random 32-byte values as the QKD key and the PQC key, so that
# only the cost of the combiner itself is measured.
#
# Test 1: Execution time
#   Question : how long does one call of each combiner take?
#   Method   : 100 warm-up calls per combiner, then 10,000 rounds. Each round
#              uses a fresh random key pair and times both combiners with a
#              nanosecond clock. The order alternates every round so that
#              neither combiner always runs first.
#   Reported : mean, median, standard deviation, minimum, maximum and the
#              95th percentile, in microseconds.
#   Output   : results/execution_times.csv      (every timed call)
#              results/performance_summary.csv  (the summary table)
#              results/execution_time.png       (bar chart of the mean)
#
# Test 2: Memory allocation
#   Question : how much memory does one call of each combiner use?
#   Method   : 100 calls per combiner, each traced with tracemalloc. The
#              median of the peak values is reported.
#   Output   : added to results/performance_summary.csv
#              results/memory_usage.png         (bar chart)
#
# Note: timings depend on the machine and include Python overhead. A single
# slow call can raise the mean, so the median describes a typical call better.
# tracemalloc counts Python allocations only, not memory used inside OpenSSL
# during HKDF.

#execution_times.csv, performance_summary.csv, execution_time.png, memory_usage.png

import time
import secrets
import tracemalloc
import statistics
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from combiner import xor_combiner, hkdf_cascade


ITERATIONS = 10000

Path("results").mkdir(exist_ok=True)

methods = {
    "XOR": xor_combiner,
    "HKDF Cascade": hkdf_cascade
}

records = []

# Warm-up
for function in methods.values():
    for _ in range(100):
        function(
            secrets.token_bytes(32),
            secrets.token_bytes(32)
        )

# Execution time experiment
for i in range(ITERATIONS):

    qkd_key = secrets.token_bytes(32)
    pqc_key = secrets.token_bytes(32)

    ordered = list(methods.items())

    if i % 2:
        ordered.reverse()

    for name, function in ordered:

        start = time.perf_counter_ns()

        function(qkd_key, pqc_key)

        end = time.perf_counter_ns()

        records.append({
            "Iteration": i + 1,
            "Method": name,
            "Time_us": (end - start) / 1000
        })

df = pd.DataFrame(records)

df.to_csv(
    "results/execution_times.csv",
    index=False
)

# Statistical analysis
summary = df.groupby("Method")["Time_us"].agg(
    Mean="mean",
    Median="median",
    Std="std",
    Minimum="min",
    Maximum="max",
    P95=lambda x: x.quantile(0.95)
)

# Memory allocation experiment
for name, function in methods.items():

    samples = []

    for _ in range(100):

        qkd_key = secrets.token_bytes(32)
        pqc_key = secrets.token_bytes(32)

        tracemalloc.start()

        function(qkd_key, pqc_key)

        _, peak = tracemalloc.get_traced_memory()

        tracemalloc.stop()

        samples.append(peak)

    summary.loc[name, "Peak_memory_bytes"] = (
        statistics.median(samples)
    )

print("===== PERFORMANCE RESULTS =====")
print(summary)

summary.to_csv("results/performance_summary.csv")

# Execution time graph
summary["Mean"].plot(kind="bar", rot=0)

plt.ylabel("Execution time (microseconds)")
plt.title("XOR vs. HKDF Cascade")
plt.tight_layout()
plt.savefig("results/execution_time.png", dpi=300)
plt.close()

# Memory graph
summary["Peak_memory_bytes"].plot(
    kind="bar", rot=0
)

plt.ylabel("Python-tracked peak memory (bytes)")
plt.title("Memory Allocation Comparison")
plt.tight_layout()
plt.savefig("results/memory_usage.png", dpi=300)
plt.close()

print("\nResults saved in the results folder.")
