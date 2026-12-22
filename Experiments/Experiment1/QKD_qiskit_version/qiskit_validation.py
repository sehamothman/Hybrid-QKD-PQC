
import random
import time

import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from bb84 import bb84_run, classical_channel
from bb84_qiskit import qiskit_channel


TRIALS = 50           # BB84 sessions per setting and simulator
NUM_BITS = 2048       # qubits sent per session
SEED = 517            # fixed seed so the experiment can be repeated

EVE_FRACTIONS = [0.0, 0.25, 0.5, 0.75, 1.0]
NOISE_LEVELS = [0.0, 0.02, 0.04, 0.06, 0.08]

SIMULATORS = {
    "Classical": classical_channel,
    "Qiskit": qiskit_channel,
}

RESULTS = Path(__file__).resolve().parent / "results"

BLUE, ORANGE, GREY = "#1f5fa8", "#b85c00", "#6B6B6B"


def expected_qber(eve_fraction, noise):
    """Theory: Eve causes fraction / 4 errors, then noise flips some bits."""

    eve_error = eve_fraction / 4

    return (eve_error + noise - 2 * eve_error * noise) * 100


def run_validation():

    records = []

    settings = (
        [("Eavesdropping", fraction, 0.0) for fraction in EVE_FRACTIONS]
        + [("Noise", 0.0, noise) for noise in NOISE_LEVELS]
    )

    for number, (name, channel) in enumerate(SIMULATORS.items()):

        # Each simulator gets its own random stream
        rng = random.Random(SEED + number)

        for sweep, eve_fraction, noise in settings:
            for trial in range(TRIALS):

                start = time.perf_counter()

                result = bb84_run(
                    NUM_BITS, noise=noise, eve_fraction=eve_fraction,
                    rng=rng, channel=channel,
                )

                seconds = time.perf_counter() - start

                # Error rate over all sifted bits (sample + raw key)
                errors = (
                    round(result["qber"] * result["sample_bits"])
                    + result["errors_before_correction"]
                )

                records.append({
                    "Simulator": name,
                    "Sweep": sweep,
                    "Eve_fraction": eve_fraction,
                    "Noise": noise,
                    "Trial": trial + 1,
                    "Sifted_bits": result["sifted_bits"],
                    "Sifted_error_percent":
                        errors / result["sifted_bits"] * 100,
                    "Key_established": result["status"] == "ok",
                    "Keys_match": (
                        result["status"] == "ok"
                        and result["alice_key"] == result["bob_key"]
                    ),
                    "Seconds": seconds,
                })

    return pd.DataFrame(records)


def summarise(df):

    groups = ["Sweep", "Eve_fraction", "Noise"]

    table = df.pivot_table(
        index=groups, columns="Simulator", sort=False,
        values="Sifted_error_percent", aggfunc=["mean", "std"],
    )

    summary = pd.DataFrame({
        "Theory": [expected_qber(f, n) for _, f, n in table.index],
        "Classical_mean": table[("mean", "Classical")].values,
        "Classical_std": table[("std", "Classical")].values,
        "Qiskit_mean": table[("mean", "Qiskit")].values,
        "Qiskit_std": table[("std", "Qiskit")].values,
    }, index=table.index)

    summary["Difference"] = summary["Qiskit_mean"] - summary["Classical_mean"]

    # Standard error of the difference between the two means
    summary["Difference_std_error"] = (
        (summary["Classical_std"] ** 2 + summary["Qiskit_std"] ** 2) / TRIALS
    ) ** 0.5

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

    fig, axes = plt.subplots(1, 2, figsize=(7.3, 2.9))
    fig.subplots_adjust(wspace=0.32)

    panels = [
        ("Eavesdropping", "Eve_fraction", "Qubits intercepted by Eve (%)",
         "Same error rate under eavesdropping"),
        ("Noise", "Noise", "Channel noise (%)",
         "Same error rate under channel noise"),
    ]

    for ax, (sweep, column, label, title) in zip(axes, panels):

        rows = summary.loc[sweep]
        x = rows.index.get_level_values(column) * 100
        shift = (x.max() - x.min()) * 0.012

        ax.plot(x, rows["Theory"], "--", color=GREY, linewidth=1,
                label="theory", zorder=1)

        ax.errorbar(x - shift, rows["Classical_mean"],
                    yerr=rows["Classical_std"], fmt="o", color=BLUE,
                    markersize=4, linewidth=1, capsize=2,
                    label="classical probabilities")

        ax.errorbar(x + shift, rows["Qiskit_mean"],
                    yerr=rows["Qiskit_std"], fmt="s", color=ORANGE,
                    markersize=4, linewidth=1, capsize=2,
                    label="Qiskit circuits")

        ax.set_xticks(list(x))
        ax.set_xlabel(label)
        ax.set_title(title)
        ax.margins(0.06)

    axes[0].set_ylabel("Error rate of sifted bits (%)")
    axes[1].set_ylabel("Error rate of sifted bits (%)")
    axes[0].legend(loc="upper left", handletextpad=0.4)

    for ax, letter in zip(axes, "ab"):
        ax.text(-0.17, 1.06, letter, transform=ax.transAxes, fontsize=10,
                fontweight="bold", va="bottom", ha="left")

    return fig


if __name__ == "__main__":

    RESULTS.mkdir(exist_ok=True)
    pd.set_option("display.width", 200)

    print("Running BB84 on both simulators...")
    df = run_validation()
    summary = summarise(df)

    df.to_csv(RESULTS / "qiskit_validation_results.csv", index=False)
    summary.to_csv(RESULTS / "qiskit_validation_summary.csv")

    print("\n===== ERROR RATE OF SIFTED BITS (%) =====")
    print(summary.round(2))

    print("\n===== SESSIONS =====")
    print(df.groupby("Simulator", sort=False).agg(
        Sessions=("Trial", "count"),
        Keys_established=("Key_established", "sum"),
        Keys_matching=("Keys_match", "sum"),
        Seconds_per_session=("Seconds", "mean"),
    ).round(3))

    fig = make_figure(summary)
    fig.savefig(RESULTS / "qiskit_validation.png")
    plt.close(fig)

    print("\nResults saved in the results folder.")
