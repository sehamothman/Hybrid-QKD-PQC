
"""
Interactive BB84 in the terminal.

Walks through one real BB84 session step by step and ends with a
256-bit key. Bits and bases are random when you press Enter, or they are
read from a text file when you type its name.

Run:                       python bb84_interactive.py
Create example text files: python bb84_interactive.py --make-files
"""

# BB84 Quantum State Preparation
#
# +---------+----------------+----------------+
# | Basis   | Bit 0          | Bit 1          |
# +---------+----------------+----------------+
# | Z (+)   | |0> : No gate  | |1> : X gate   |
# | X (x)   | |+> : H gate   | |-> : X then H |
# +---------+----------------+----------------+
#
# X gate = Pauli-X gate 0 or 1 state.
# H gate = Hadamard gate    + or - state.

import math
import os
import secrets
import sys

import numpy as np

from pathlib import Path
from bb84 import (
    classical_channel, error_correction, privacy_amplification,
    binary_entropy, QBER_THRESHOLD, SAMPLE_FRACTION,
)

# The quantum part runs as Qiskit circuits when Qiskit works here.
# Otherwise the same measurement probabilities are simulated directly.
try:
    from bb84_qiskit import qiskit_channel
    USE_QISKIT = True
except Exception:                     # Qiskit missing or not working here
    USE_QISKIT = False


NUM_QUBITS = 2048     # qubits Alice sends
KEY_LENGTH = 256      # length of the final key in bits
SHOWN = 10            # positions shown in every table

BASIS_SYMBOL = {0: "+", 1: "x"}       # + = rectilinear, x = diagonal

# Characters accepted in a text file (everything else is ignored)
BIT_CHARACTERS = {"0": 0, "1": 1}
BASIS_CHARACTERS = {"+": 0, "x": 1, "z": 0, "0": 0, "1": 1}

FOLDER = Path(__file__).resolve().parent

STATES = {                            # (bit, basis) -> quantum state
    (0, 0): "|0>", (1, 0): "|1>",
    (0, 1): "|+>", (1, 1): "|->",
}

COLOURS = sys.stdout.isatty() and "NO_COLOR" not in os.environ
if COLOURS:
    os.system("")                     # switches colours on in Windows


def colour(text, code):
    return f"\033[{code}m{text}\033[0m" if COLOURS else text


def green(text):
    return colour(text, "92")


def red(text):
    return colour(text, "91")


def cyan(text):
    return colour(text, "96")


def ask(prompt):
    try:
        return input(prompt).strip()
    except EOFError:
        return ""


def pause():
    ask(colour("\n  Press Enter to continue...", "90"))


def title(number, text):
    print("\n" + cyan("=" * 64))
    print(cyan(f"  STEP {number}: {text}"))
    print(cyan("=" * 64) + "\n")


def show_row(label, values, width=5):
    cells = "".join(f"{str(value):>{width}}" for value in values)
    print(f"  {label:<16}{cells}   ...")


def show_equal_row(label, flags, width=5):
    cells = "".join(
        green(f"{'yes':>{width}}") if flag else red(f"{'no':>{width}}")
        for flag in flags
    )
    print(f"  {label:<16}{cells}   ...")


def ask_number(prompt, default, lowest, highest):

    while True:

        answer = ask(f"  {prompt} [{default}]: ")

        if answer == "":
            return default

        if answer.isdigit() and lowest <= int(answer) <= highest:
            return int(answer)

        print(red(f"  Please type a number from {lowest} to {highest}."))


def ask_values(what, characters, example):
    """
    Ask where the bits or bases come from.

    Enter       -> returns None (the caller generates random values)
    a file name -> reads the values from that text file
    typed text  -> uses the typed values
    Spaces, commas and line breaks are ignored.
    """

    while True:

        answer = ask(f"  {what}: type a file name (for example {example})"
                     "\n  or press Enter for random: ").strip('"')

        if answer == "":
            return None

        source = "what you typed"
        text = answer

        for path in (Path(answer), FOLDER / answer):
            if path.is_file():
                text = path.read_text(encoding="utf-8", errors="ignore")
                source = path.name
                break

        values = [characters[c] for c in text.lower() if c in characters]

        if len(values) < NUM_QUBITS:

            if source == "what you typed":
                print(red(f"  No file called '{answer}' was found, and it is"
                          f" not a list of {NUM_QUBITS} values. Try again."))
            else:
                print(red(f"  {source} holds {len(values)} values, but"
                          f" {NUM_QUBITS} are needed. Try again."))
            continue

        extra = ("" if len(values) == NUM_QUBITS
                 else f" (the first {NUM_QUBITS} of {len(values)})")

        print(green(f"  Loaded {NUM_QUBITS} values from {source}{extra}."))

        return np.array(values[:NUM_QUBITS])


def random_values(rng):
    return np.array([rng.getrandbits(1) for _ in range(NUM_QUBITS)])


def make_example_files():
    """Write three text files with random values, 64 per line."""

    rng = secrets.SystemRandom()

    for name, symbols in [("alice_bits.txt", "01"),
                          ("alice_bases.txt", "+x"),
                          ("bob_bases.txt", "+x")]:

        text = "".join(symbols[rng.getrandbits(1)] for _ in range(NUM_QUBITS))
        lines = [text[i:i + 64] for i in range(0, NUM_QUBITS, 64)]

        (FOLDER / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"  Created {name} ({NUM_QUBITS} values)")


def run_session(eve=None, show_steps=True):
    """
    Run one BB84 session of 2048 qubits and return the 256-bit keys.

    eve        : True or False; None asks the user
    show_steps : False runs silently and prints a short summary only
    Returns a dictionary with both keys, or None if the session is aborted.
    """

    rng = secrets.SystemRandom()
    channel = qiskit_channel if USE_QISKIT else classical_channel
    first = list(range(SHOWN))

    def say(text=""):
        if show_steps:
            print(text)

    def step(number, text):
        if show_steps:
            title(number, text)

    def wait():
        if show_steps:
            pause()

    # ------------------------------------------------------------------
    step(1, "Alice chooses her bits")

    say(f"  The goal is a {KEY_LENGTH}-bit key. Sifting and the security"
        f"\n  checks use up most of the bits, so Alice sends {NUM_QUBITS}"
        " qubits.")

    alice_bits = None

    if show_steps:
        print()
        alice_bits = ask_values("Alice's bits", BIT_CHARACTERS,
                                "alice_bits.txt")

    if alice_bits is None:
        alice_bits = random_values(rng)

    if show_steps:
        print()
        show_row("Position", [i + 1 for i in first])
        show_row("Alice's bits", alice_bits[first])
        print(f"\n  ({NUM_QUBITS} bits in total; the first {SHOWN} are shown)")

    # ------------------------------------------------------------------
    step(2, "Alice chooses a basis for every bit")

    alice_bases = None

    if show_steps:
        alice_bases = ask_values("Alice's bases", BASIS_CHARACTERS,
                                 "alice_bases.txt")

    if alice_bases is None:
        alice_bases = random_values(rng)

    if show_steps:
        print()
        show_row("Position", [i + 1 for i in first])
        show_row("Alice's bits", alice_bits[first])
        show_row("Alice's bases", [BASIS_SYMBOL[b] for b in alice_bases[first]])
        print("\n  + is the rectilinear basis, x is the diagonal basis")

    # ------------------------------------------------------------------
    step(3, "Alice prepares the quantum states and sends them")

    if show_steps:
        print("  bit 0 in +  ->  |0>        bit 1 in +  ->  |1>")
        print("  bit 0 in x  ->  |+>        bit 1 in x  ->  |->\n")
        show_row("Position", [i + 1 for i in first])
        show_row("Quantum states", [
            STATES[(alice_bits[i], alice_bases[i])] for i in first
        ])
        print(f"\n  All {NUM_QUBITS} qubits now travel to Bob over the"
              " quantum channel.")

    if eve is None:
        eve = ask("\n  Should Eve listen on the channel? (y/N): "
                  ).lower().startswith("y") if show_steps else False

    # ------------------------------------------------------------------
    step(4, "Bob chooses his bases and measures")

    say("  Bob does not know Alice's bases, so he has to guess.")

    bob_bases = None

    if show_steps:
        print()
        bob_bases = ask_values("Bob's bases", BASIS_CHARACTERS,
                               "bob_bases.txt")

    if bob_bases is None:
        bob_bases = random_values(rng)

    bob_bits = channel(
        alice_bits, alice_bases, bob_bases, 0.0, 1.0 if eve else 0.0, rng
    )

    if show_steps:
        print()
        show_row("Position", [i + 1 for i in first])
        show_row("Bob's bases", [BASIS_SYMBOL[b] for b in bob_bases[first]])
        show_row("Bob's results", bob_bits[first])
        print("\n  Same basis as Alice: Bob reads her bit."
              "\n  Different basis:     Bob gets a random bit.")
        print("  Measured with:", "Qiskit quantum circuits" if USE_QISKIT
              else "probability simulation")

    wait()

    # ------------------------------------------------------------------
    step(5, "Alice and Bob compare their bases in public")

    matching = alice_bases == bob_bases
    sifted = np.flatnonzero(matching)

    if show_steps:
        print("  They announce the bases only. The bits stay secret.\n")
        show_row("Position", [i + 1 for i in first])
        show_row("Alice's bases", [BASIS_SYMBOL[b] for b in alice_bases[first]])
        show_row("Bob's bases", [BASIS_SYMBOL[b] for b in bob_bases[first]])
        show_equal_row("Same basis?", matching[first])
        print(f"\n  Bases match in {len(sifted)} of {NUM_QUBITS} positions."
              " The others are thrown away.")

    wait()

    # ------------------------------------------------------------------
    step(6, "Sifting: keep the bits where the bases match")

    alice_sifted = alice_bits[sifted]
    bob_sifted = bob_bits[sifted]

    if show_steps:
        show_row("Position", sifted[:SHOWN] + 1)
        show_row("Alice keeps", alice_sifted[:SHOWN])
        show_row("Bob keeps", bob_sifted[:SHOWN])
        print(f"\n  Sifted bits: {len(sifted)}")

    wait()

    # ------------------------------------------------------------------
    step(7, "Checking for an eavesdropper")

    sample_size = int(len(sifted) * SAMPLE_FRACTION)

    order = list(range(len(sifted)))
    rng.shuffle(order)
    sample = np.array(sorted(order[:sample_size]))
    keep = np.array(sorted(order[sample_size:]))

    errors = int(np.sum(alice_sifted[sample] != bob_sifted[sample]))
    qber = errors / sample_size

    alice_raw, bob_raw = alice_sifted[keep], bob_sifted[keep]

    if show_steps:
        print(f"  Alice and Bob reveal {sample_size} of the kept bits and"
              " compare them.\n  Revealed bits are no longer secret, so"
              " they are discarded.\n")
        shown = sample[:SHOWN]
        show_row("Position", sifted[shown] + 1)
        show_row("Alice reveals", alice_sifted[shown])
        show_row("Bob reveals", bob_sifted[shown])
        show_equal_row(
            "Equal?", alice_sifted[shown] == bob_sifted[shown]
        )
        print(f"\n  Errors: {errors} of {sample_size} revealed bits")
        print(f"  Error rate (QBER): {qber * 100:.1f} %"
              f"   (limit {QBER_THRESHOLD * 100:.0f} %)")

    if qber > QBER_THRESHOLD:

        print(red(f"\n  The error rate of {qber * 100:.1f} % is above the"
                  f" {QBER_THRESHOLD * 100:.0f} % limit."))
        print(red("  Someone measured the qubits on the way."
                  " The key is DISCARDED."))

        if eve:
            print("\n  Eve measured every qubit in a randomly chosen basis."
                  "\n  Each wrong guess disturbed the state, which caused"
                  "\n  errors in about a quarter of Bob's bits.")

        return None

    say(green("\n  The error rate is below the limit:"
              " no eavesdropper detected."))
    wait()

    # ------------------------------------------------------------------
    step(8, "Error correction")

    wrong_before = int(np.sum(alice_raw != bob_raw))

    bob_corrected, leaked, success = error_correction(
        alice_raw, bob_raw, qber, rng
    )

    secret_bits = math.floor(
        len(alice_raw) * (1 - binary_entropy(qber)) - leaked
    )

    if show_steps:
        print(f"  Bits left after the check:     {len(alice_raw)}")
        print(f"  Bits that differ before:       {wrong_before}")
        print(f"  Bits that differ after:        "
              f"{int(np.sum(alice_raw != bob_corrected))}")
        print(f"  Bits revealed while comparing: {leaked}")
        print("\n  Alice and Bob compare parities of blocks of bits to find"
              "\n  and fix any remaining errors.")

    if not success or secret_bits < KEY_LENGTH:
        print(red("\n  Not enough secret bits are left for a"
                  f" {KEY_LENGTH}-bit key. The session is aborted."))
        return None

    wait()

    # ------------------------------------------------------------------
    step(9, "Privacy amplification")

    seed = np.array([
        rng.getrandbits(1) for _ in range(len(alice_raw) + KEY_LENGTH - 1)
    ])

    alice_key = np.packbits(
        privacy_amplification(alice_raw, KEY_LENGTH, seed)).tobytes()
    bob_key = np.packbits(
        privacy_amplification(bob_corrected, KEY_LENGTH, seed)).tobytes()

    if show_steps:
        print(f"  The {len(alice_raw)} remaining bits are compressed to"
              f" {KEY_LENGTH} bits with a hash\n  function. This removes"
              " whatever an eavesdropper could have learned\n  from the"
              " revealed bits.")
        print(f"\n  {NUM_QUBITS} qubits sent  ->  {len(sifted)} sifted  ->  "
              f"{len(alice_raw)} after the check  ->  {KEY_LENGTH}-bit key")

    wait()

    # ------------------------------------------------------------------
    step(10, "Result")

    if not show_steps:
        print(f"  Qubits sent: {NUM_QUBITS}   sifted: {len(sifted)}   "
              f"error rate: {qber * 100:.1f} %")

    print(f"  Alice's key: {alice_key.hex()}")
    print(f"  Bob's key:   {bob_key.hex()}")
    print(f"  Key length:  {len(alice_key) * 8} bits")

    if alice_key == bob_key:
        print(green("\n  The keys are identical."))
    else:
        print(red("\n  The keys differ."))

    return {
        "alice_key": alice_key, "bob_key": bob_key, "qber": qber,
        "sifted_bits": len(sifted), "sample_bits": sample_size,
    }


def main():

    print(cyan("\n  BB84 QUANTUM KEY DISTRIBUTION - INTERACTIVE"))
    print(f"  {NUM_QUBITS} qubits  ->  one {KEY_LENGTH}-bit key")
    print("  Quantum part:", "Qiskit circuits" if USE_QISKIT
          else "probability simulation (Qiskit is not available)")

    result = run_session()

    if result is None:
        print("\n  Alice and Bob start again on a clean channel.\n")
        run_session(eve=False, show_steps=False)

    print()


if __name__ == "__main__":

    if "--make-files" in sys.argv:
        make_example_files()
    else:
        main()
