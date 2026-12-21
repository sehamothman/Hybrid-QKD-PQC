
"""
Comparative evaluation of XOR and HKDF Cascade, shown as three graphs.

Called at the end of hybrid_interactive.py with the keys of that session.
It can also be run alone:  python evaluation_graphs.py

The graphs and a table of the numbers are saved in the folder
comparative_evaluation.
"""

import secrets
import statistics
import time

import pandas as pd

from pathlib import Path
from combiner import xor_combiner, hkdf_cascade


FOLDER = Path(__file__).resolve().parent / "comparative_evaluation"

GUESSES = 300         # attacker guesses per level in the leakage test
TIMED_CALLS = 2000    # combiner calls in one timing batch
BATCHES = 7           # timing batches

# How many bits of the QKD key the attacker knows
KNOWN_LEVELS = [0, 32, 64, 96, 128, 160, 192, 224, 240, 248, 252, 254,
                255, 256]

methods = {
    "XOR": xor_combiner,
    "HKDF Cascade": hkdf_cascade
}

COLOURS = {"XOR": "#b85c00", "HKDF Cascade": "#1f5fa8"}
GREY = "#6B6B6B"


def changed_bits(key1, key2):
    return sum(bin(a ^ b).count("1") for a, b in zip(key1, key2))


def flip_bit(key, index):

    modified = bytearray(key)
    modified[index // 8] ^= 0x80 >> (index % 8)

    return bytes(modified)


# Security test 1: avalanche effect
def measure_avalanche(qkd_key, pqc_key):
    """Flip every single bit of both keys, one at a time."""

    records = []

    for name, function in methods.items():

        original = function(qkd_key, pqc_key)

        for index in range(256):

            for source, changed in [
                ("QKD", function(flip_bit(qkd_key, index), pqc_key)),
                ("PQC", function(qkd_key, flip_bit(pqc_key, index))),
            ]:

                records.append({
                    "Method": name,
                    "Flipped_key": source,
                    "Flipped_bit": index + 1,
                    "Changed_bits": changed_bits(original, changed),
                })

    return pd.DataFrame(records)


# Security test 2: partial key leakage
def measure_leakage(qkd_key, pqc_key):
    """
    The attacker knows the PQC key and the first bits of the QKD key,
    and guesses the remaining bits at random.
    """

    secret = int.from_bytes(qkd_key, "big")
    all_ones = (1 << 256) - 1

    records = []

    for known in KNOWN_LEVELS:

        keep_mask = ((1 << known) - 1) << (256 - known)
        correct = {name: 0 for name in methods}

        for _ in range(GUESSES):

            guess = (
                (secret & keep_mask)
                | (secrets.randbits(256) & ~keep_mask & all_ones)
            ).to_bytes(32, "big")

            for name, function in methods.items():
                correct[name] += 256 - changed_bits(
                    function(guess, pqc_key), function(qkd_key, pqc_key)
                )

        for name in methods:
            records.append({
                "Method": name,
                "Known_bits": known,
                "Predicted_percent": correct[name] / (GUESSES * 256) * 100,
            })

    return pd.DataFrame(records)


# Performance test: time per call
def measure_timing(qkd_key, pqc_key):

    records = []

    for batch in range(BATCHES):
        for name, function in methods.items():

            start = time.perf_counter()

            for _ in range(TIMED_CALLS):
                function(qkd_key, pqc_key)

            seconds = time.perf_counter() - start

            records.append({
                "Method": name,
                "Batch": batch + 1,
                "Microseconds_per_call": seconds / TIMED_CALLS * 1e6,
            })

    return pd.DataFrame(records)


def set_style(plt):

    plt.rcParams.update({
        "font.size": 12, "axes.titlesize": 12, "axes.labelsize": 12,
        "xtick.labelsize": 11, "ytick.labelsize": 10,
        "legend.fontsize": 11, "legend.frameon": False,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titlelocation": "left", "axes.titlepad": 12,
        "xtick.direction": "out", "ytick.direction": "out",
        "savefig.dpi": 300, "savefig.bbox": "tight",
    })


def draw_avalanche(plt, avalanche):

    percent = avalanche["Changed_bits"] / 256 * 100
    mean = percent.groupby(avalanche["Method"]).mean()
    spread = percent.groupby(avalanche["Method"]).std()
    bits = avalanche.groupby("Method")["Changed_bits"].mean()

    names = list(methods)

    fig, ax = plt.subplots(figsize=(6.4, 3.9))

    ax.bar(names, [mean[n] for n in names], width=0.5,
           color=[COLOURS[n] for n in names])

    ax.axhline(50, color=GREY, linestyle="--", linewidth=1.2, zorder=0)
    ax.text(-0.55, 51.5, "ideal: 50%", color=GREY, fontsize=11,
            ha="left", va="bottom")

    for position, name in enumerate(names):

        # Spread between the single flips (one standard deviation)
        if spread[name] > 0:
            ax.errorbar(position, mean[name], yerr=spread[name],
                        color="#333333", linewidth=1.2, capsize=4)

        whole = round(bits[name])
        label = (f"{whole} bit" if whole == 1 else f"{whole} bits")
        ax.text(position, mean[name] + spread[name] + 1.5,
                f"{label} ({mean[name]:.1f}%)", ha="center", va="bottom",
                fontsize=11, color=COLOURS[name])

    ax.set_xlim(-0.6, 1.6)
    ax.set_ylim(0, 66)
    ax.set_ylabel("Hybrid key bits changed (%)")
    ax.set_title("Security: one flipped input bit changes 1 bit with XOR\n"
                 "and about half of the key with HKDF Cascade")

    return fig


def draw_leakage(plt, leakage):

    fig, ax = plt.subplots(figsize=(6.4, 3.9))

    for name, marker in [("XOR", "s"), ("HKDF Cascade", "o")]:

        rows = leakage[leakage["Method"] == name]

        ax.plot(rows["Known_bits"], rows["Predicted_percent"],
                marker=marker, color=COLOURS[name], linewidth=2,
                markersize=5, zorder=3 if name == "XOR" else 2)

    ax.text(118, 77, "XOR", color=COLOURS["XOR"], fontsize=12,
            ha="right", va="bottom")
    ax.text(236, 46.5, "HKDF Cascade", color=COLOURS["HKDF Cascade"],
            fontsize=12, ha="right", va="top")
    ax.text(0, 46.5, "50% = pure guessing", color=GREY, fontsize=10,
            ha="left", va="top")

    ax.set_xticks([0, 64, 128, 192, 256])
    ax.set_xlim(-10, 268)
    ax.set_ylim(38, 104)
    ax.set_xlabel("QKD key bits the attacker knows (of 256)")
    ax.set_ylabel("Hybrid key bits predicted (%)")
    ax.set_title("Security: XOR leaks the hybrid key bit by bit,\n"
                 "HKDF Cascade does not")

    return fig


def draw_timing(plt, timing):

    grouped = timing.groupby("Method")["Microseconds_per_call"]
    median, low, high = grouped.median(), grouped.min(), grouped.max()

    names = list(methods)

    fig, ax = plt.subplots(figsize=(6.4, 3.9))

    ax.bar(names, [median[n] for n in names], width=0.5,
           color=[COLOURS[n] for n in names],
           yerr=[[median[n] - low[n] for n in names],
                 [high[n] - median[n] for n in names]], capsize=4,
           error_kw={"linewidth": 1.2, "ecolor": "#333333"})

    top = max(high)

    for position, name in enumerate(names):
        ax.text(position, high[name] + top * 0.03,
                f"{median[name]:.1f} \u00b5s", ha="center", va="bottom",
                fontsize=11, color=COLOURS[name])

    ax.set_xlim(-0.6, 1.6)
    ax.set_ylim(0, top * 1.18)
    ax.set_ylabel("Time per call (microseconds)")
    ax.set_title("Performance: both combiners take only microseconds")

    return fig


def run_evaluation(qkd_key, pqc_key, folder=FOLDER):
    """Measure, save the numbers and draw the three graphs."""

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder.mkdir(exist_ok=True)

    avalanche = measure_avalanche(qkd_key, pqc_key)
    leakage = measure_leakage(qkd_key, pqc_key)
    timing = measure_timing(qkd_key, pqc_key)

    # One table with the numbers behind the graphs
    summary = pd.DataFrame({
        "Bits_changed_by_one_flip_mean":
            avalanche.groupby("Method")["Changed_bits"].mean(),
        "Bits_changed_by_one_flip_std":
            avalanche.groupby("Method")["Changed_bits"].std(),
        "Predicted_percent_128_bits_known":
            leakage[leakage["Known_bits"] == 128]
            .set_index("Method")["Predicted_percent"],
        "Microseconds_per_call_median":
            timing.groupby("Method")["Microseconds_per_call"].median(),
    }).loc[list(methods)]

    summary.to_csv(folder / "summary.csv")
    leakage.to_csv(folder / "leakage.csv", index=False)

    set_style(plt)

    files = [
        ("1_security_avalanche.png", draw_avalanche(plt, avalanche)),
        ("2_security_leakage.png", draw_leakage(plt, leakage)),
        ("3_performance_time.png", draw_timing(plt, timing)),
    ]

    for name, fig in files:
        fig.savefig(folder / name)
        plt.close(fig)

    return folder, summary


if __name__ == "__main__":

    try:
        from hybrid_keys import generate_keys
        qkd_key, pqc_key, _, _ = generate_keys()
        print("Keys: Qiskit BB84 and ML-KEM-768")
    except Exception:
        qkd_key, pqc_key = secrets.token_bytes(32), secrets.token_bytes(32)
        print("Keys: random (the key generation is not available here)")

    folder, summary = run_evaluation(qkd_key, pqc_key)

    pd.set_option("display.width", 200)
    print(summary.round(2).T)
    print("\nGraphs saved in:", folder)
