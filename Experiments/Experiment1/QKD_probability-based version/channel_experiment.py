# Channel experiments for the BB84 simulation (no combiner is involved)
#
# This file tests the QKD part alone: how BB84 behaves when the channel is
# attacked or noisy. Every setting is run for 200 sessions of 2,048 qubits,
# with a fixed random seed (517) so the results can be reproduced exactly.
#
# Test 1: Eavesdropping
#   Question : as Eve intercepts more qubits, what happens to the error rate
#              and to the session?
#   Method   : Eve intercepts 0 %, 10 %, ... 100 % of the qubits, with no
#              channel noise.
#   Expected : the QBER is about a quarter of the intercepted share
#              (25 % at full interception).
#
# Test 2: Channel noise
#   Question : as the channel gets noisier, how many secret bits remain?
#   Method   : noise of 0 %, 1 %, ... 8 %, with no eavesdropper.
#
# Every session ends in one of three ways:
#   Key established : a 256-bit key was produced
#   QBER alarm      : the error rate was above 11 %, so the session was aborted
#   No key          : the error rate was acceptable, but fewer than 256 secret
#                     bits were left
#
# Output : results/qkd_eve_results.csv     (every eavesdropping session)
#          results/qkd_eve_summary.csv     (averages per interception level)
#          results/qkd_noise_results.csv   (every noise session)
#          results/qkd_noise_summary.csv   (averages per noise level)
#          results/qkd_channel.png         (three-panel figure)
#
# Note: only a full intercept-resend attack model is used, the channel has no
# photon loss, and the secret-key estimate is the asymptotic one.

import random

import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from bb84 import bb84_run, QBER_THRESHOLD


TRIALS = 200          # BB84 sessions per setting
NUM_BITS = 2048       # qubits sent per session
KEY_LENGTH = 256      # final key length in bits
SEED = 517            # fixed seed so the experiment can be repeated

EVE_FRACTIONS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
NOISE_LEVELS = [0.00, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08]

RESULTS = Path(__file__).resolve().parent / "results"

BLUE, ORANGE, GREY = "#1f5fa8", "#b85c00", "#6B6B6B"


def outcome(result):

    if result["status"] == "ok":
        return "Key established"

    if result["reason"].startswith("QBER"):
        return "QBER alarm"

    return "No key"


def run_sweep(parameter, values):

    rng = random.Random(SEED)
    records = []

    for value in values:
        for trial in range(TRIALS):

            settings = {"noise": 0.0, "eve_fraction": 0.0}
            settings[parameter] = value

            result = bb84_run(NUM_BITS, KEY_LENGTH, rng=rng, **settings)

            keys_match = (
                result["status"] == "ok"
                and result["alice_key"] == result["bob_key"]
            )

            records.append({
                "Trial": trial + 1,
                "Noise": settings["noise"],
                "Eve_fraction": settings["eve_fraction"],
                "QBER_percent": result["qber"] * 100,
                "Errors_before_correction":
                    result["errors_before_correction"],
                "Leaked_bits": result["leaked_bits"],
                "Secret_bits": result["secret_bits"],
                "Outcome": outcome(result),
                "Keys_match": keys_match,
            })

    return pd.DataFrame(records)


def summarise(df, column):

    summary = df.groupby(column).agg(
        QBER_mean=("QBER_percent", "mean"),
        QBER_std=("QBER_percent", "std"),
        Secret_bits_mean=("Secret_bits", "mean"),
        Leaked_bits_mean=("Leaked_bits", "mean"),
        Key_established_percent=(
            "Outcome", lambda x: (x == "Key established").mean() * 100
        ),
        QBER_alarm_percent=(
            "Outcome", lambda x: (x == "QBER alarm").mean() * 100
        ),
        Keys_match_percent=("Keys_match", lambda x: x.mean() * 100),
    )

    return summary


def make_figure(eve, eve_summary, noise, noise_summary):

    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9,
        "legend.fontsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titlelocation": "left", "legend.frameon": False,
        "xtick.direction": "out", "ytick.direction": "out",
        "savefig.dpi": 400, "savefig.bbox": "tight",
    })

    fig, axes = plt.subplots(1, 3, figsize=(7.8, 2.7))
    fig.subplots_adjust(wspace=0.85)

    # Panel a: QBER against the share of qubits Eve intercepts
    ax = axes[0]
    x = eve_summary.index * 100

    ax.plot(eve["Eve_fraction"] * 100, eve["QBER_percent"], "o",
            color=BLUE, alpha=0.06, markersize=2.5, markeredgewidth=0)
    ax.plot(x, eve_summary["QBER_mean"], "-", color=BLUE, linewidth=1.5)
    ax.plot(x, x / 4, "--", color=GREY, linewidth=1)
    ax.axhline(QBER_THRESHOLD * 100, color=ORANGE, linestyle=":",
               linewidth=1.2)

    ax.text(0, 41, "simulated mean", color=BLUE, fontsize=8,
            ha="left", va="top")
    ax.text(0, 37, "theory: fraction / 4", color=GREY, fontsize=8,
            ha="left", va="top")
    ax.text(1.03, QBER_THRESHOLD * 100, "abort\nabove\n11%",
            color=ORANGE, fontsize=8, ha="left", va="center",
            transform=ax.get_yaxis_transform())

    ax.set_title("Eavesdropping raises\nthe error rate")
    ax.set_xlabel("Qubits intercepted by Eve (%)")
    ax.set_ylabel("Estimated QBER (%)")
    ax.set_xlim(-4, 104)
    ax.set_ylim(-1.5, 41)

    # Panel b: what happens to the session
    ax = axes[1]

    ax.plot(x, eve_summary["QBER_alarm_percent"], "s-", color=ORANGE,
            linewidth=1.5, markersize=4)
    ax.plot(x, eve_summary["Key_established_percent"], "o--", color=BLUE,
            linewidth=1.5, markersize=4)

    ax.text(100, 62, "QBER\nalarm", color=ORANGE, fontsize=8,
            ha="right", va="top")
    ax.text(100, 8, "key\nestablished", color=BLUE, fontsize=8,
            ha="right", va="bottom")

    ax.set_title("Heavier attacks\ntrigger the alarm")
    ax.set_xlabel("Qubits intercepted by Eve (%)")
    ax.set_ylabel("Sessions (%)")
    ax.set_xlim(-4, 104)
    ax.set_ylim(-4, 104)

    # Panel c: secret key bits against channel noise
    ax = axes[2]
    x = noise_summary.index * 100

    ax.plot(noise["Noise"] * 100, noise["Secret_bits"], "o",
            color=BLUE, alpha=0.06, markersize=2.5, markeredgewidth=0)
    ax.plot(x, noise_summary["Secret_bits_mean"], "o-", color=BLUE,
            linewidth=1.5, markersize=4)
    ax.axhline(KEY_LENGTH, color=GREY, linestyle="--", linewidth=1)

    ax.text(1.03, KEY_LENGTH, f"{KEY_LENGTH} bits\nneeded", color=GREY,
            fontsize=8, ha="left", va="center",
            transform=ax.get_yaxis_transform())

    ax.set_title("Noise shrinks\nthe secret key")
    ax.set_xlabel("Channel noise (%)")
    ax.set_ylabel("Secret bits per session")
    ax.set_xlim(-0.4, 8.4)
    ax.set_ylim(-30, 820)

    for ax, letter in zip(axes, "abc"):
        ax.text(-0.36, 1.08, letter, transform=ax.transAxes, fontsize=10,
                fontweight="bold", va="bottom", ha="left")

    return fig


if __name__ == "__main__":

    RESULTS.mkdir(exist_ok=True)

    print("Running eavesdropping sweep...")
    eve = run_sweep("eve_fraction", EVE_FRACTIONS)

    print("Running channel noise sweep...")
    noise = run_sweep("noise", NOISE_LEVELS)

    eve_summary = summarise(eve, "Eve_fraction")
    noise_summary = summarise(noise, "Noise")

    eve.to_csv(RESULTS / "qkd_eve_results.csv", index=False)
    noise.to_csv(RESULTS / "qkd_noise_results.csv", index=False)
    eve_summary.to_csv(RESULTS / "qkd_eve_summary.csv")
    noise_summary.to_csv(RESULTS / "qkd_noise_summary.csv")

    pd.set_option("display.width", 200)

    print("\n===== EAVESDROPPING (no channel noise) =====")
    print(eve_summary.round(2))

    print("\n===== CHANNEL NOISE (no eavesdropper) =====")
    print(noise_summary.round(2))

    fig = make_figure(eve, eve_summary, noise, noise_summary)
    fig.savefig(RESULTS / "qkd_channel.png")
    plt.close(fig)

    print("\nResults saved in the results folder.")
