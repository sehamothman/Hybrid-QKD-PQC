
import time
import secrets
import tracemalloc
import statistics

import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from combiners import COMBINERS


ITERATIONS = 10000        # timed calls per method
MEMORY_SAMPLES = 100      # memory measurements per method

RESULTS = Path(__file__).resolve().parent / "results"

BLUE = "#1f5fa8"


# Execution time experiment
def run_timing():

    names = list(COMBINERS)

    # Warm-up
    for function in COMBINERS.values():
        for _ in range(100):
            function(secrets.token_bytes(32), secrets.token_bytes(32))

    records = []

    for i in range(ITERATIONS):

        qkd_key = secrets.token_bytes(32)
        pqc_key = secrets.token_bytes(32)

        # Rotate the order so that no method always runs first
        shift = i % len(names)
        ordered = names[shift:] + names[:shift]

        for name in ordered:

            function = COMBINERS[name]

            start = time.perf_counter_ns()

            function(qkd_key, pqc_key)

            end = time.perf_counter_ns()

            records.append({
                "Iteration": i + 1,
                "Method": name,
                "Time_us": (end - start) / 1000,
            })

    return pd.DataFrame(records)


# Memory allocation experiment
def run_memory():

    peaks = {}

    for name, function in COMBINERS.items():

        samples = []

        for _ in range(MEMORY_SAMPLES):

            qkd_key = secrets.token_bytes(32)
            pqc_key = secrets.token_bytes(32)

            tracemalloc.start()

            function(qkd_key, pqc_key)

            _, peak = tracemalloc.get_traced_memory()

            tracemalloc.stop()

            samples.append(peak)

        peaks[name] = statistics.median(samples)

    return peaks


def summarise(times, peaks):

    summary = times.groupby("Method", sort=False)["Time_us"].agg(
        Mean="mean",
        Median="median",
        Std="std",
        Minimum="min",
        Maximum="max",
        P25=lambda x: x.quantile(0.25),
        P75=lambda x: x.quantile(0.75),
        P95=lambda x: x.quantile(0.95),
    )

    summary = summary.loc[list(COMBINERS)]
    summary["Peak_memory_bytes"] = pd.Series(peaks)

    return summary


def make_figure(summary):

    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9,
        "legend.fontsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titlelocation": "left", "legend.frameon": False,
        "xtick.direction": "out", "ytick.direction": "out",
        "savefig.dpi": 400, "savefig.bbox": "tight",
    })

    ordered = summary.sort_values("Median", ascending=False)
    positions = range(len(ordered))

    fig, axes = plt.subplots(1, 2, figsize=(7.6, 2.9), sharey=True)
    fig.subplots_adjust(wspace=0.12)

    # Panel a: median time with the middle half of the calls
    ax = axes[0]

    ax.errorbar(
        ordered["Median"], positions,
        xerr=[ordered["Median"] - ordered["P25"],
              ordered["P75"] - ordered["Median"]],
        fmt="o", color=BLUE, markersize=4, linewidth=1, capsize=2,
    )

    ax.set_yticks(list(positions))
    ax.set_yticklabels(ordered.index)
    ax.tick_params(axis="y", labelsize=8)
    ax.set_ylim(-0.6, len(ordered) - 0.4)
    ax.set_xlim(0, ordered["P75"].max() * 1.12)
    ax.set_xlabel("Time per call (microseconds)")
    ax.set_title("Execution time (lower is faster)")

    # Panel b: Python-tracked peak memory
    ax = axes[1]

    ax.hlines(list(positions), 0, ordered["Peak_memory_bytes"],
              color="#9aa4b1", linewidth=1)
    ax.plot(ordered["Peak_memory_bytes"], positions, "o", color=BLUE,
            markersize=4)

    ax.set_xlim(0, ordered["Peak_memory_bytes"].max() * 1.12)
    ax.set_xlabel("Python-tracked peak memory (bytes)")
    ax.set_title("Memory allocation")

    for ax, letter, offset in zip(axes, "ab", [-0.42, -0.04]):
        ax.text(offset, 1.06, letter, transform=ax.transAxes, fontsize=10,
                fontweight="bold", va="bottom", ha="left")

    return fig


if __name__ == "__main__":

    RESULTS.mkdir(exist_ok=True)
    pd.set_option("display.width", 200)

    print("Running execution time experiment...")
    times = run_timing()

    print("Running memory experiment...")
    peaks = run_memory()

    summary = summarise(times, peaks)

    times.to_csv(RESULTS / "execution_times.csv", index=False)
    summary.to_csv(RESULTS / "performance_summary.csv")

    print("\n===== PERFORMANCE RESULTS =====")
    print(summary.round(2))

    fig = make_figure(summary)
    fig.savefig(RESULTS / "performance.png")
    plt.close(fig)

    print("\nResults saved in the results folder.")
