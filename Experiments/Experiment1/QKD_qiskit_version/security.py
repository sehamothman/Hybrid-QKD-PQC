
import secrets

import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from combiner import xor_combiner, hkdf_cascade
from hybrid_keys import generate_many


KEY_PAIRS = 200       # real key pairs (Qiskit BB84 + ML-KEM-768)
FLIPS = 50            # one-bit changes tested on every key pair
GUESSES = 50          # attacker guesses tested on every key pair

RESULTS = Path(__file__).resolve().parent / "results"

methods = {
    "XOR": xor_combiner,
    "HKDF Cascade": hkdf_cascade
}

BLUE, ORANGE, GREY = "#1f5fa8", "#b85c00", "#6B6B6B"


def hamming_distance(key1, key2):

    return sum(
        bin(a ^ b).count("1")
        for a, b in zip(key1, key2)
    )


def flip_one_bit(key):

    modified = bytearray(key)

    position = secrets.randbelow(len(key) * 8)

    modified[position // 8] ^= (
        1 << (position % 8)
    )

    return bytes(modified)


def ones_percent(keys):

    ones = sum(bin(byte).count("1") for key in keys for byte in key)

    return ones / (len(keys) * 256) * 100


# Experiment 1: Avalanche effect
def run_avalanche(keys):

    records = []

    for pair, (qkd_key, pqc_key, _, _) in enumerate(keys):
        for flip in range(FLIPS):

            modified_qkd = flip_one_bit(qkd_key)
            modified_pqc = flip_one_bit(pqc_key)

            for name, function in methods.items():

                original = function(qkd_key, pqc_key)

                for source, changed in [
                    ("QKD", function(modified_qkd, pqc_key)),
                    ("PQC", function(qkd_key, modified_pqc))
                ]:

                    distance = hamming_distance(original, changed)

                    records.append({
                        "Key_pair": pair + 1,
                        "Flip": flip + 1,
                        "Method": name,
                        "Modified_key": source,
                        "Changed_bits": distance,
                        "Avalanche_percent": distance / 256 * 100
                    })

    return pd.DataFrame(records)


# Experiment 2: Key compromise
def run_compromise(keys):
    """
    The attacker knows one of the two keys and guesses the other one.
    Counted: how often the hybrid key is recovered, and how many of its
    bits the attempt gets right (50 % means no information).
    """

    records = []

    for name, function in methods.items():

        results = {
            "QKD key known, PQC key guessed": [0, 0],
            "PQC key known, QKD key guessed": [0, 0],
        }

        for qkd_key, pqc_key, _, _ in keys:

            original = function(qkd_key, pqc_key)

            for _ in range(GUESSES):

                attempts = {
                    "QKD key known, PQC key guessed":
                        function(qkd_key, secrets.token_bytes(32)),
                    "PQC key known, QKD key guessed":
                        function(secrets.token_bytes(32), pqc_key),
                }

                for scenario, attempt in attempts.items():
                    results[scenario][0] += attempt == original
                    results[scenario][1] += (
                        256 - hamming_distance(attempt, original)
                    )

        attempts_total = len(keys) * GUESSES

        for scenario, (recovered, bits) in results.items():
            records.append({
                "Method": name,
                "Scenario": scenario,
                "Attempts": attempts_total,
                "Hybrid_key_recovered": recovered,
                "Correct_bits_percent": bits / (attempts_total * 256) * 100,
            })

        # Attacker knows both keys
        both = sum(
            function(qkd_key, pqc_key) == function(qkd_key, pqc_key)
            for qkd_key, pqc_key, _, _ in keys
        )

        records.append({
            "Method": name,
            "Scenario": "Both keys known",
            "Attempts": len(keys),
            "Hybrid_key_recovered": both,
            "Correct_bits_percent": 100.0,
        })

    return pd.DataFrame(records)


def make_figure(avalanche_summary):

    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9,
        "legend.fontsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titlelocation": "left", "legend.frameon": False,
        "xtick.direction": "out", "ytick.direction": "out",
        "savefig.dpi": 400, "savefig.bbox": "tight",
    })

    names = list(methods)
    positions = list(range(len(names)))[::-1]

    fig, ax = plt.subplots(figsize=(5.0, 2.2))

    for source, marker, shift, colour in [
        ("QKD", "o", 0.12, BLUE), ("PQC", "s", -0.12, ORANGE)
    ]:
        mean = [avalanche_summary.loc[(n, source), "mean"] for n in names]
        std = [avalanche_summary.loc[(n, source), "std"] for n in names]

        ax.errorbar(
            mean, [p + shift for p in positions], xerr=std, fmt=marker,
            color=colour, markersize=5, linewidth=1, capsize=2,
            label=f"{source} bit flipped",
        )

    ax.axvline(50, color=GREY, linestyle="--", linewidth=1, zorder=0)
    ax.text(49, len(names) - 0.42, "ideal 50%", color=GREY, fontsize=8,
            ha="right", va="top")

    ax.set_yticks(positions)
    ax.set_yticklabels(names)
    ax.set_ylim(-0.6, len(names) - 0.4)
    ax.set_xlim(-3, 63)
    ax.set_xlabel("Hybrid key bits changed (%)")
    ax.set_title("Avalanche effect with Qiskit BB84 and ML-KEM-768 keys")
    ax.legend(loc="center", bbox_to_anchor=(0.36, 0.5), handletextpad=0.3)

    return fig


if __name__ == "__main__":

    RESULTS.mkdir(exist_ok=True)
    pd.set_option("display.width", 200)

    print("Generating real key pairs...")
    keys = generate_many(KEY_PAIRS)

    print("\n===== INPUT KEYS =====")
    print("QKD keys, share of 1 bits:",
          round(ones_percent([k[0] for k in keys]), 2), "%")
    print("PQC keys, share of 1 bits:",
          round(ones_percent([k[1] for k in keys]), 2), "%")

    avalanche = run_avalanche(keys)

    avalanche_summary = avalanche.groupby(
        ["Method", "Modified_key"]
    )["Avalanche_percent"].agg(["mean", "std", "min", "max"])

    compromise = run_compromise(keys)

    avalanche.to_csv(RESULTS / "avalanche_results.csv", index=False)
    avalanche_summary.to_csv(RESULTS / "avalanche_summary.csv")
    compromise.to_csv(RESULTS / "key_compromise.csv", index=False)

    print("\n===== AVALANCHE RESULTS =====")
    print(avalanche_summary.round(3))

    print("\n===== KEY COMPROMISE =====")
    print(compromise.to_string(index=False))

    fig = make_figure(avalanche_summary)
    fig.savefig(RESULTS / "avalanche.png")
    plt.close(fig)

    print("\nResults saved in the results folder.")
