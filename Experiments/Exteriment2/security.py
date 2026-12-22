import random

import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from combiners import COMBINERS


AVALANCHE_TRIALS = 5000    # random key pairs for the avalanche test
LEAKAGE_TRIALS = 1000      # random key pairs per leakage level
PROPERTY_TRIALS = 1000     # random key pairs per structural test
SEED = 517                 # fixed seed so the experiment can be repeated

# How many of the 256 bits of one key the attacker already knows
KNOWN_BITS = [0, 32, 64, 96, 128, 160, 192, 224, 240, 248, 252, 254, 255, 256]

RESULTS = Path(__file__).resolve().parent / "results"

BLUE, ORANGE, GREY = "#1f5fa8", "#b85c00", "#6B6B6B"
ALL_ONES = (1 << 256) - 1
HELP_PAD = 46             # space under each title for the small helping text


def to_int(key):
    return int.from_bytes(key, "big")


def to_bytes(number):
    return number.to_bytes(32, "big")


def matching_bits(key1, key2):
    return 256 - bin(to_int(key1) ^ to_int(key2)).count("1")


# Test 1: Avalanche effect
def run_avalanche():

    rng = random.Random(SEED)
    records = []

    for i in range(AVALANCHE_TRIALS):

        qkd_key = rng.randbytes(32)
        pqc_key = rng.randbytes(32)

        modified_qkd = to_bytes(to_int(qkd_key) ^ (1 << rng.randrange(256)))
        modified_pqc = to_bytes(to_int(pqc_key) ^ (1 << rng.randrange(256)))

        for name, function in COMBINERS.items():

            original = function(qkd_key, pqc_key)

            for source, changed in [
                ("QKD", function(modified_qkd, pqc_key)),
                ("PQC", function(qkd_key, modified_pqc)),
            ]:

                distance = 256 - matching_bits(original, changed)

                records.append({
                    "Iteration": i + 1,
                    "Method": name,
                    "Modified_key": source,
                    "Changed_bits": distance,
                    "Avalanche_percent": distance / 256 * 100,
                })

    return pd.DataFrame(records)


# Test 2: Partial key leakage
def run_leakage():
    """
    The attacker knows one key completely and some bits of the other key.
    The unknown bits are guessed at random, the combiner is applied to the
    guess, and the result is compared with the real hybrid key.
    """

    rng = random.Random(SEED)
    records = []

    for partial in ["QKD", "PQC"]:
        for known in KNOWN_BITS:

            totals = {name: [0, 0] for name in COMBINERS}

            for _ in range(LEAKAGE_TRIALS):

                qkd_key = rng.randbytes(32)
                pqc_key = rng.randbytes(32)

                # Positions the attacker does not know
                unknown = 0
                for position in rng.sample(range(256), 256 - known):
                    unknown |= 1 << position

                secret = to_int(qkd_key if partial == "QKD" else pqc_key)
                guess = to_bytes(
                    (secret & (ALL_ONES ^ unknown))
                    | (rng.getrandbits(256) & unknown)
                )

                for name, function in COMBINERS.items():

                    real = function(qkd_key, pqc_key)

                    if partial == "QKD":
                        attempt = function(guess, pqc_key)
                    else:
                        attempt = function(qkd_key, guess)

                    totals[name][0] += matching_bits(real, attempt)
                    totals[name][1] += real == attempt

            for name, (bits, exact) in totals.items():
                records.append({
                    "Method": name,
                    "Partially_known_key": partial,
                    "Known_bits": known,
                    "Correct_bits_percent":
                        bits / (LEAKAGE_TRIALS * 256) * 100,
                    "Key_recovered_percent": exact / LEAKAGE_TRIALS * 100,
                })

    return pd.DataFrame(records)


# Test 3: Structural properties
def run_properties():

    rng = random.Random(SEED)
    records = []

    for name, function in COMBINERS.items():

        equal_outputs = set()
        swap_same = 0
        shift_same = 0

        for _ in range(PROPERTY_TRIALS):

            qkd_key = rng.randbytes(32)
            pqc_key = rng.randbytes(32)
            original = function(qkd_key, pqc_key)

            # Both inputs are the same key (for example a shared faulty RNG)
            equal_outputs.add(function(qkd_key, qkd_key))

            # The two inputs are swapped
            swap_same += function(pqc_key, qkd_key) == original

            # The same random bits are flipped in both inputs
            difference = rng.getrandbits(256)
            shifted_qkd = to_bytes(to_int(qkd_key) ^ difference)
            shifted_pqc = to_bytes(to_int(pqc_key) ^ difference)
            shift_same += function(shifted_qkd, shifted_pqc) == original

        records.append({
            "Method": name,
            "Distinct_keys_from_equal_inputs": len(equal_outputs),
            "Same_key_after_swap_percent": swap_same / PROPERTY_TRIALS * 100,
            "Same_key_after_equal_flips_percent":
                shift_same / PROPERTY_TRIALS * 100,
        })

    return pd.DataFrame(records).set_index("Method")


def summarise_avalanche(avalanche):

    return avalanche.groupby(
        ["Method", "Modified_key"], sort=False
    )["Avalanche_percent"].agg(["mean", "std", "min", "max"])


def make_figure(avalanche_summary, leakage):

    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9,
        "legend.fontsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titlelocation": "left", "legend.frameon": False,
        "xtick.direction": "out", "ytick.direction": "out",
        "savefig.dpi": 400, "savefig.bbox": "tight",
    })

    names = list(COMBINERS)
    fig, axes = plt.subplots(1, 2, figsize=(7.3, 3.0))
    fig.subplots_adjust(wspace=0.75)

    # Panel a: avalanche effect
    ax = axes[0]
    positions = list(range(len(names)))[::-1]

    for source, marker, shift, colour in [
        ("QKD", "o", 0.14, BLUE), ("PQC", "s", -0.14, ORANGE)
    ]:
        mean = [avalanche_summary.loc[(n, source), "mean"] for n in names]
        std = [avalanche_summary.loc[(n, source), "std"] for n in names]

        ax.errorbar(
            mean, [p + shift for p in positions], xerr=std, fmt=marker,
            color=colour, markersize=4, linewidth=1, capsize=2,
            label=f"{source} bit flipped",
        )

    ax.axvline(50, color=GREY, linestyle="--", linewidth=1, zorder=0)
    ax.text(50, len(names) - 0.35, "ideal 50%", color=GREY, fontsize=8,
            ha="center", va="bottom")

    ax.set_yticks(positions)
    ax.set_yticklabels(names)
    ax.tick_params(axis="y", labelsize=8)
    ax.set_ylim(-0.6, len(names) + 0.1)
    ax.set_xlim(-3, 63)
    ax.set_xlabel("Hybrid key bits changed (%)")
    ax.set_title("If one input bit is flipped,\n"
                 "how much of the hybrid key changes?", pad=HELP_PAD)
    ax.text(0, 1.02,
            "Ideal is 50%: one flipped bit should change\n"
            "about half of the key. XOR changes only 1 bit\n"
            "of 256; the other seven change about half.",
            transform=ax.transAxes, fontsize=7, color=GREY,
            ha="left", va="bottom", linespacing=1.25)
    ax.legend(loc="center left", bbox_to_anchor=(0.03, 0.45),
              handletextpad=0.3)

    # Panel b: partial leakage of the QKD key
    ax = axes[1]
    data = leakage[leakage["Partially_known_key"] == "QKD"]

    for name in names:

        rows = data[data["Method"] == name]
        focal = name == "XOR"

        ax.plot(
            rows["Known_bits"], rows["Correct_bits_percent"],
            "s-" if focal else "o-",
            color=ORANGE if focal else BLUE,
            linewidth=1.6 if focal else 1.0, markersize=3.5,
            zorder=3 if focal else 2,
        )

    ax.text(112, 76, "XOR", color=ORANGE, fontsize=8, ha="right",
            va="bottom")
    ax.text(120, 47.5, "seven hash-based combiners", color=BLUE,
            fontsize=8, ha="center", va="top")

    ax.set_xticks([0, 64, 128, 192, 256])
    ax.set_xlim(-10, 266)
    ax.set_ylim(42, 102)
    ax.set_xlabel("QKD key bits known to the attacker (of 256)")
    ax.set_ylabel("Hybrid key bits predicted (%)")
    ax.set_title("If an attacker knows part of the\n"
                 "QKD key, how much of the hybrid\n"
                 "key can they work out?", pad=HELP_PAD)
    ax.text(0, 1.02,
            "50% = pure guessing. XOR: each known bit\n"
            "gives away one key bit. Hash-based: nothing\n"
            "leaks until almost every bit is known.",
            transform=ax.transAxes, fontsize=7, color=GREY,
            ha="left", va="bottom", linespacing=1.25)

    for ax, letter, offset, height in zip(axes, "ab", [-0.42, -0.2],
                                          [1.36, 1.43]):
        ax.text(offset, height, letter, transform=ax.transAxes, fontsize=10,
                fontweight="bold", va="bottom", ha="left")

    return fig


if __name__ == "__main__":

    RESULTS.mkdir(exist_ok=True)
    pd.set_option("display.width", 200)

    print("Running avalanche test...")
    avalanche = run_avalanche()
    avalanche_summary = summarise_avalanche(avalanche)

    print("Running partial leakage test...")
    leakage = run_leakage()

    print("Running structural property tests...")
    properties = run_properties()

    avalanche.to_csv(RESULTS / "avalanche_results.csv", index=False)
    avalanche_summary.to_csv(RESULTS / "avalanche_summary.csv")
    leakage.to_csv(RESULTS / "leakage_summary.csv", index=False)
    properties.to_csv(RESULTS / "structural_properties.csv")

    print("\n===== AVALANCHE RESULTS =====")
    print(avalanche_summary.round(2))

    print("\n===== PARTIAL LEAKAGE (PQC key known, QKD key partly known) =====")
    print(
        leakage[leakage["Partially_known_key"] == "QKD"].pivot(
            index="Known_bits", columns="Method",
            values="Correct_bits_percent"
        )[list(COMBINERS)].round(1)
    )

    print("\n===== STRUCTURAL PROPERTIES =====")
    print(properties)

    fig = make_figure(avalanche_summary, leakage)
    fig.savefig(RESULTS / "security.png")
    plt.close(fig)

    print("\nResults saved in the results folder.")