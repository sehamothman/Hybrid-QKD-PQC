
import time
import tracemalloc
import statistics

import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from combiner import xor_combiner, hkdf_cascade
from hybrid_keys import generate_many


SESSIONS = 100        # real key establishments (Qiskit BB84 + ML-KEM-768)
REPEATS = 100         # timed combiner calls per key pair

RESULTS = Path(__file__).resolve().parent / "results"

methods = {
    "XOR": xor_combiner,
    "HKDF Cascade": hkdf_cascade
}

BLUE, ORANGE = "#1f5fa8", "#b85c00"


def run_performance():

    print("Generating real key pairs...")
    keys = generate_many(SESSIONS)

    # Warm-up
    for function in methods.values():
        for _ in range(100):
            function(keys[0][0], keys[0][1])

    stage_records = []
    combiner_records = []

    for session, (qkd_key, pqc_key, qkd_s, pqc_s) in enumerate(keys):

        times = {name: [] for name in methods}

        for i in range(REPEATS):

            ordered = list(methods.items())

            if i % 2:
                ordered.reverse()

            for name, function in ordered:

                start = time.perf_counter_ns()

                function(qkd_key, pqc_key)

                end = time.perf_counter_ns()

                times[name].append((end - start) / 1000)

                combiner_records.append({
                    "Session": session + 1,
                    "Repeat": i + 1,
                    "Method": name,
                    "Time_us": (end - start) / 1000
                })

        # Time of every stage of this session, in milliseconds
        stage_records.append({
            "Session": session + 1,
            "QKD (Qiskit BB84)": qkd_s * 1000,
            "PQC (ML-KEM-768)": pqc_s * 1000,
            "HKDF Cascade": statistics.median(times["HKDF Cascade"]) / 1000,
            "XOR": statistics.median(times["XOR"]) / 1000,
        })

    stages = pd.DataFrame(stage_records).set_index("Session")
    combiners = pd.DataFrame(combiner_records)

    return keys, stages, combiners


def summarise(keys, stages, combiners):

    stage_summary = stages.agg(["mean", "median", "min", "max"]).T
    stage_summary.columns = ["Mean_ms", "Median_ms", "Minimum_ms",
                             "Maximum_ms"]
    stage_summary["P25_ms"] = stages.quantile(0.25)
    stage_summary["P75_ms"] = stages.quantile(0.75)

    combiner_summary = combiners.groupby("Method")["Time_us"].agg(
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

        for qkd_key, pqc_key, _, _ in keys:

            tracemalloc.start()

            function(qkd_key, pqc_key)

            _, peak = tracemalloc.get_traced_memory()

            tracemalloc.stop()

            samples.append(peak)

        combiner_summary.loc[name, "Peak_memory_bytes"] = (
            statistics.median(samples)
        )

    return stage_summary, combiner_summary


def make_figure(stage_summary):

    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9,
        "legend.fontsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titlelocation": "left", "legend.frameon": False,
        "xtick.direction": "out", "ytick.direction": "out",
        "savefig.dpi": 400, "savefig.bbox": "tight",
    })

    ordered = stage_summary.sort_values("Median_ms")
    positions = list(range(len(ordered)))
    colours = [ORANGE if name in methods else BLUE for name in ordered.index]

    fig, ax = plt.subplots(figsize=(5.0, 2.4))

    for position, (name, row), colour in zip(
        positions, ordered.iterrows(), colours
    ):
        ax.errorbar(
            row["Median_ms"], position,
            xerr=[[row["Median_ms"] - row["P25_ms"]],
                  [row["P75_ms"] - row["Median_ms"]]],
            fmt="o" if name in methods else "s", color=colour,
            markersize=5, linewidth=1, capsize=2,
        )

    ax.set_xscale("log")
    ax.set_yticks(positions)
    ax.set_yticklabels(ordered.index)
    ax.set_ylim(-0.6, len(ordered) - 0.4)
    ax.set_xlabel("Time per session (milliseconds, log scale)")
    ax.set_title("Where the time goes in one hybrid key exchange")

    return fig


if __name__ == "__main__":

    RESULTS.mkdir(exist_ok=True)
    pd.set_option("display.width", 200)

    keys, stages, combiners = run_performance()
    stage_summary, combiner_summary = summarise(keys, stages, combiners)

    stages.to_csv(RESULTS / "stage_times.csv")
    stage_summary.to_csv(RESULTS / "stage_summary.csv")
    combiners.to_csv(RESULTS / "execution_times.csv", index=False)
    combiner_summary.to_csv(RESULTS / "performance_summary.csv")

    print("\n===== TIME OF EVERY STAGE (milliseconds per session) =====")
    print(stage_summary.round(4))

    print("\n===== COMBINER PERFORMANCE (microseconds per call) =====")
    print(combiner_summary.round(2))

    fig = make_figure(stage_summary)
    fig.savefig(RESULTS / "execution_time.png")
    plt.close(fig)

    print("\nResults saved in the results folder.")
