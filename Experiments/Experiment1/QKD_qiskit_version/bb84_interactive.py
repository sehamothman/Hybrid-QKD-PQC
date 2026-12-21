
"""
Interactive BB84 in the terminal.

You play Alice and Bob: choose the bits and the bases, send the quantum
states, measure them, compare the bases and build the key step by step.

to play the interactive version RUN:  python bb84_interactive.py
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

import os
import random
import sys

# The quantum part runs as a Qiskit circuit when Qiskit is installed.
# Without it, the same measurement probabilities are simulated directly.
try:
    from qiskit_aer import AerSimulator
    from bb84_qiskit import build_circuit
    USE_QISKIT = True
except ImportError:
    USE_QISKIT = False


BASIS_SYMBOL = {0: "+", 1: "x"}       # + = rectilinear, x = diagonal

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


def show_row(label, values, width=4):
    cells = "".join(f"{str(value):>{width}}" for value in values)
    print(f"  {label:<18}{cells}")


def ask_number(prompt, default, lowest, highest):

    while True:

        answer = ask(f"  {prompt} [{default}]: ")

        if answer == "":
            return default

        if answer.isdigit() and lowest <= int(answer) <= highest:
            return int(answer)

        print(red(f"  Please type a number from {lowest} to {highest}."))


def ask_bits(prompt, n):

    while True:

        answer = ask(f"  {prompt}\n  (type {n} digits of 0 and 1, "
                     "or press Enter for random): ").replace(" ", "")

        if answer == "":
            return [random.getrandbits(1) for _ in range(n)]

        if len(answer) == n and set(answer) <= {"0", "1"}:
            return [int(character) for character in answer]

        print(red(f"  Please type exactly {n} characters, only 0 and 1."))


def ask_bases(prompt, n):

    while True:

        answer = ask(f"  {prompt}\n  (type {n} symbols of + and x, "
                     "or press Enter for random): ").replace(" ", "").lower()

        if answer == "":
            return [random.getrandbits(1) for _ in range(n)]

        if len(answer) == n and set(answer) <= {"+", "x"}:
            return [1 if character == "x" else 0 for character in answer]

        print(red(f"  Please type exactly {n} characters, only + and x."))


def measure_with_qiskit(alice_bits, alice_bases, bob_bases, intercepted,
                        eve_bases, show_circuit):

    circuit = build_circuit(
        alice_bits, alice_bases, bob_bases, intercepted, eve_bases
    )

    if show_circuit:
        try:
            print("  The quantum circuit (one line per qubit):\n")
            print(circuit.draw("text", fold=-1))
            print()
        except UnicodeEncodeError:
            print("  (this terminal cannot draw the circuit diagram)\n")

    result = AerSimulator(method="stabilizer").run(
        circuit, shots=1, memory=True
    ).result()

    # The result looks like "bob_bits eve_bits", last qubit first
    bob_word, eve_word = result.get_memory()[0].split(" ")

    bob_bits = [int(character) for character in reversed(bob_word)]
    eve_bits = [int(character) for character in reversed(eve_word)]

    return bob_bits, eve_bits


def measure_with_probabilities(alice_bits, alice_bases, bob_bases,
                               intercepted, eve_bases):

    bob_bits, eve_bits = [], []

    for i in range(len(alice_bits)):

        bit, basis = alice_bits[i], alice_bases[i]
        eve_bit = 0

        if intercepted[i]:
            if eve_bases[i] != basis:
                bit = random.getrandbits(1)
            basis = eve_bases[i]
            eve_bit = bit

        if bob_bases[i] != basis:
            bit = random.getrandbits(1)

        bob_bits.append(bit)
        eve_bits.append(eve_bit)

    return bob_bits, eve_bits


def main():

    print(cyan("\n  BB84 QUANTUM KEY DISTRIBUTION - INTERACTIVE"))
    print("  Bases:  + rectilinear   x diagonal")
    print("  Quantum part:", "Qiskit circuit" if USE_QISKIT
          else "probability simulation (Qiskit not installed)")

    # ------------------------------------------------------------------
    title(1, "Alice chooses her bits")

    n = ask_number("How many bits should Alice send? (4 to 32)", 8, 4, 32)
    positions = list(range(1, n + 1))

    alice_bits = ask_bits("Alice's bits", n)

    print()
    show_row("Position", positions)
    show_row("Alice's bits", alice_bits)

    # ------------------------------------------------------------------
    title(2, "Alice chooses a basis for every bit")

    alice_bases = ask_bases("Alice's bases", n)

    print()
    show_row("Position", positions)
    show_row("Alice's bits", alice_bits)
    show_row("Alice's bases", [BASIS_SYMBOL[b] for b in alice_bases])

    # ------------------------------------------------------------------
    title(3, "Alice prepares the quantum states and sends them")

    states = [STATES[(bit, basis)] for bit, basis
              in zip(alice_bits, alice_bases)]

    print("  bit 0 in +  ->  |0>        bit 1 in +  ->  |1>")
    print("  bit 0 in x  ->  |+>        bit 1 in x  ->  |->\n")
    show_row("Position", positions)
    show_row("Quantum states", states)
    print("\n  These qubits now travel to Bob over the quantum channel.")

    eve_active = ask("\n  Should Eve listen on the channel? (y/N): "
                     ).lower().startswith("y")

    intercepted = [eve_active] * n
    eve_bases = [random.getrandbits(1) for _ in range(n)]

    # ------------------------------------------------------------------
    title(4, "Bob chooses his bases and measures")

    print("  Bob does not know Alice's bases, so he has to guess.\n")
    bob_bases = ask_bases("Bob's bases", n)
    print()

    if USE_QISKIT:
        bob_bits, eve_bits = measure_with_qiskit(
            alice_bits, alice_bases, bob_bases, intercepted, eve_bases,
            show_circuit=n <= 8,
        )
    else:
        bob_bits, eve_bits = measure_with_probabilities(
            alice_bits, alice_bases, bob_bases, intercepted, eve_bases
        )

    show_row("Position", positions)
    show_row("Bob's bases", [BASIS_SYMBOL[b] for b in bob_bases])
    show_row("Bob's results", bob_bits)
    print("\n  Same basis as Alice: Bob reads her bit."
          "\n  Different basis:     Bob gets a random bit.")
    pause()

    # ------------------------------------------------------------------
    title(5, "Alice and Bob compare their bases in public")

    print("  They announce the bases only. The bits stay secret.\n")

    matches = [a == b for a, b in zip(alice_bases, bob_bases)]

    show_row("Position", positions)
    show_row("Alice's bases", [BASIS_SYMBOL[b] for b in alice_bases])
    show_row("Bob's bases", [BASIS_SYMBOL[b] for b in bob_bases])
    print("  " + f"{'Same basis?':<18}" + "".join(
        green(f"{'yes':>4}") if match else red(f"{'no':>4}")
        for match in matches
    ))

    sifted = [i for i in range(n) if matches[i]]

    print(f"\n  Bases match in {len(sifted)} of {n} positions."
          " The other positions are thrown away.")
    pause()

    # ------------------------------------------------------------------
    title(6, "Sifting: keep the bits where the bases match")

    if len(sifted) < 2:
        print(red("  Too few matching positions to build a key."
                  " Run again with more bits."))
        return

    alice_sifted = [alice_bits[i] for i in sifted]
    bob_sifted = [bob_bits[i] for i in sifted]

    show_row("Position", [i + 1 for i in sifted])
    show_row("Alice keeps", alice_sifted)
    show_row("Bob keeps", bob_sifted)
    pause()

    # ------------------------------------------------------------------
    title(7, "Checking for an eavesdropper")

    print("  Alice and Bob reveal some of the kept bits and compare them."
          "\n  Revealed bits are no longer secret, so they are discarded.\n")

    order = list(range(len(sifted)))
    random.shuffle(order)
    check = sorted(order[:len(sifted) // 2])
    keep = sorted(order[len(sifted) // 2:])

    alice_check = [alice_sifted[i] for i in check]
    bob_check = [bob_sifted[i] for i in check]
    errors = sum(a != b for a, b in zip(alice_check, bob_check))

    show_row("Position", [sifted[i] + 1 for i in check])
    show_row("Alice reveals", alice_check)
    show_row("Bob reveals", bob_check)
    print("  " + f"{'Equal?':<18}" + "".join(
        green(f"{'yes':>4}") if a == b else red(f"{'no':>4}")
        for a, b in zip(alice_check, bob_check)
    ))

    error_rate = errors / len(check) * 100
    print(f"\n  Errors: {errors} of {len(check)} revealed bits"
          f"  (error rate {error_rate:.0f}%)")

    # ------------------------------------------------------------------
    title(8, "Result")

    alice_key = "".join(str(alice_sifted[i]) for i in keep)
    bob_key = "".join(str(bob_sifted[i]) for i in keep)

    if errors > 0:
        print(red("  Errors found: someone measured the qubits on the way."))
        print(red("  The key is DISCARDED and the exchange starts again."))

    else:
        print(green("  No errors found. The remaining bits form the key.\n"))
        print(f"  Alice's key: {alice_key}")
        print(f"  Bob's key:   {bob_key}")

        if alice_key == bob_key:
            print(green("\n  The keys are identical."))
        else:
            print(red("\n  The keys differ: an error slipped past the check."))

    if eve_active:

        print("\n  What Eve did (hidden from Alice and Bob):\n")
        show_row("Position", positions)
        show_row("Eve's bases", [BASIS_SYMBOL[b] for b in eve_bases])
        show_row("Eve's results", eve_bits)

        if errors == 0:
            chance = 0.75 ** len(check) * 100
            print(f"\n  Eve was listening but was not caught this time."
                  f"\n  With {len(check)} revealed bits she escapes with"
                  f" probability (3/4)^{len(check)} = {chance:.0f}%."
                  "\n  Sending more bits makes her escape almost impossible.")

    print()


if __name__ == "__main__":
    main()
