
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
