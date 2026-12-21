
"""
Interactive hybrid key exchange in the terminal.

Part 1: QKD   - BB84, first by hand with a few bits, then a full 256-bit key
Part 2: PQC   - ML-KEM-768, step by step
Part 3: Combine the two keys with XOR and with HKDF Cascade
Part 4: Compare the two combiners live

Run:  python hybrid_interactive.py
"""

import secrets
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pqcrypto.kem.ml_kem_768 import keygen, encaps, decaps

import bb84_interactive
from bb84_interactive import (
    ask, ask_number, pause, green, red, cyan, USE_QISKIT
)
from bb84 import bb84_run
from combiner import xor_combiner, hkdf_cascade


GUESSES = 2000        # attacker guesses in the leakage test
TIMED_CALLS = 2000    # combiner calls in the speed test


def part(number, text):
    print("\n" + cyan("#" * 64))
    print(cyan(f"  PART {number}: {text}"))
    print(cyan("#" * 64) + "\n")


def short(data, length=24):
    """First bytes of a long value, as hex."""
    return data[:length].hex() + "..."


def to_bits(key):
    return "".join(f"{byte:08b}" for byte in key)


def changed_bits(key1, key2):
    return sum(bin(a ^ b).count("1") for a, b in zip(key1, key2))


def show_difference(label, before, after):
    """Print two keys and mark the hex digits that changed."""

    before_hex, after_hex = before.hex(), after.hex()

    marks = "".join(
        "^" if a != b else " " for a, b in zip(before_hex, after_hex)
    )

    print(f"  {label}")
    print(f"    before: {before_hex}")
    print(f"    after:  {after_hex}")
    print("            " + red(marks))
    print(f"    changed bits: {changed_bits(before, after)} of 256\n")


def flip_bit(key, position):
    """Flip one bit; position 1 is the first bit of the key."""

    modified = bytearray(key)
    index = position - 1
    modified[index // 8] ^= 0x80 >> (index % 8)

    return bytes(modified)


# ----------------------------------------------------------------------
def qkd_part():

    part(1, "QUANTUM KEY DISTRIBUTION (BB84)")

    print("  Alice and Bob build their first key from quantum states.")

    if not ask("\n  Play a small BB84 round by hand first? (Y/n): "
               ).lower().startswith("n"):
        bb84_interactive.main()
        pause()

    print("\n  A real key needs many more qubits than we can type."
          "\n  The computer now repeats the same steps with 2048 qubits"
          "\n  and adds error correction and privacy amplification.")

    eve = ask("\n  Should Eve listen on the quantum channel? (y/N): "
              ).lower().startswith("y")

    while True:

        if USE_QISKIT:
            from bb84_qiskit import qiskit_channel
            result = bb84_run(eve_fraction=1.0 if eve else 0.0,
                              channel=qiskit_channel)
        else:
            result = bb84_run(eve_fraction=1.0 if eve else 0.0)

        print()
        print("  Qubits sent:          ", result["transmitted_bits"])
        print("  Bases matched (kept): ", result["sifted_bits"])
        print("  Bits revealed to test:", result["sample_bits"])
        print("  Error rate (QBER):    ",
              f"{result['qber'] * 100:.1f} %")

        if result["status"] == "ok":
            break

        print(red("\n  " + result["reason"]))
        print(red("  The key is discarded."))
        print("\n  Alice and Bob start again on a clean channel.")
        eve = False
        pause()

    alice_key, bob_key = result["alice_key"], result["bob_key"]

    print(green("\n  No eavesdropper detected."))
    print("\n  Alice's QKD key:", alice_key.hex())
    print("  Bob's QKD key:  ", bob_key.hex())
    print(green("  Keys match:") if alice_key == bob_key
          else red("  Keys differ:"), alice_key == bob_key)

    pause()

    return alice_key


# ----------------------------------------------------------------------
def pqc_part():

    part(2, "POST-QUANTUM CRYPTOGRAPHY (ML-KEM-768)")

    print("  The second key comes from a mathematical problem that even"
          "\n  a quantum computer is believed unable to solve.\n")

    print(cyan("  Step 1: Alice generates a key pair"))
    public_key, private_key = keygen()
    print(f"    Public key  ({len(public_key)} bytes, sent to Bob):"
          f"  {short(public_key)}")
    print(f"    Private key ({len(private_key)} bytes, kept secret):"
          f" {short(private_key)}")
    pause()

    print(cyan("\n  Step 2: Bob locks a random secret with the public key"))
    ciphertext, bob_key = encaps(public_key)
    print(f"    Ciphertext ({len(ciphertext)} bytes, sent to Alice):"
          f" {short(ciphertext)}")
    print(f"    Bob's secret: {bob_key.hex()}")
    pause()

    print(cyan("\n  Step 3: Alice unlocks it with her private key"))
    alice_key = decaps(private_key, ciphertext)
    print(f"    Alice's secret: {alice_key.hex()}")

    print(green("\n  Keys match:") if alice_key == bob_key
          else red("\n  Keys differ:"), alice_key == bob_key)
    print("\n  An eavesdropper saw only the public key and the ciphertext.")

    pause()

    return alice_key


# ----------------------------------------------------------------------
def combine_part(qkd_key, pqc_key):

    part(3, "COMBINING THE TWO KEYS")

    print("  Alice and Bob now hold two 256-bit keys:\n")
    print("    QKD key:", qkd_key.hex())
    print("    PQC key:", pqc_key.hex())
    print("\n  A hybrid key should stay safe even if one of them is broken.")
    pause()

    # Method 1: XOR
    print(cyan("\n  Method 1: XOR"))
    print("  Each bit of the QKD key is XORed with the same bit of the"
          "\n  PQC key (equal bits give 0, different bits give 1).\n")

    xor_key = xor_combiner(qkd_key, pqc_key)

    print("    first 16 bits of the QKD key:", to_bits(qkd_key)[:16])
    print("    first 16 bits of the PQC key:", to_bits(pqc_key)[:16])
    print("    XOR                         :", to_bits(xor_key)[:16])
    print("\n    XOR hybrid key:", xor_key.hex())
    pause()

    # Method 2: HKDF Cascade
    print(cyan("\n  Method 2: HKDF Cascade"))
    print("  The keys pass through a key derivation function in two"
          " stages.\n")

    intermediate = HKDF(
        algorithm=hashes.SHA256(), length=32, salt=None,
        info=b"Hybrid-QKD-PQC-v1-stage1"
    ).derive(qkd_key)

    hkdf_key = hkdf_cascade(qkd_key, pqc_key)

    print("    Stage 1: HKDF(QKD key)                 ->",
          intermediate.hex()[:32] + "...")
    print("    Stage 2: HKDF(PQC key, salt = stage 1) -> hybrid key")
    print("\n    HKDF Cascade hybrid key:", hkdf_key.hex())
    pause()

    return xor_key, hkdf_key


# ----------------------------------------------------------------------
def compare_part(qkd_key, pqc_key, xor_key, hkdf_key):

    part(4, "COMPARING XOR AND HKDF CASCADE")

    # Test 1: avalanche effect
    print(cyan("  Test 1: Change one bit of the QKD key\n"))

    position = ask_number(
        "Which bit of the QKD key should be flipped? (1 to 256)",
        secrets.randbelow(256) + 1, 1, 256,
    )

    modified = flip_bit(qkd_key, position)
    xor_changed = xor_combiner(modified, pqc_key)
    hkdf_changed = hkdf_cascade(modified, pqc_key)

    print()
    show_difference("XOR hybrid key", xor_key, xor_changed)
    show_difference("HKDF Cascade hybrid key", hkdf_key, hkdf_changed)

    avalanche_xor = changed_bits(xor_key, xor_changed)
    avalanche_hkdf = changed_bits(hkdf_key, hkdf_changed)

    print("  XOR changes exactly the same single bit."
          "\n  HKDF Cascade changes about half of the key.")
    pause()

    # Test 2: partial leakage
    print(cyan("\n  Test 2: The attacker learns part of one key\n"))
    print("  Suppose the PQC key is broken, and the attacker also knows"
          "\n  the first bits of the QKD key and guesses the rest.\n")

    known = ask_number(
        "How many bits of the QKD key does the attacker know? (0 to 256)",
        128, 0, 256,
    )

    keep_mask = ((1 << known) - 1) << (256 - known)
    secret = int.from_bytes(qkd_key, "big")

    xor_correct = hkdf_correct = 0

    for _ in range(GUESSES):

        guess = (
            (secret & keep_mask)
            | (secrets.randbits(256) & ~keep_mask & ((1 << 256) - 1))
        ).to_bytes(32, "big")

        xor_correct += 256 - changed_bits(
            xor_combiner(guess, pqc_key), xor_key)
        hkdf_correct += 256 - changed_bits(
            hkdf_cascade(guess, pqc_key), hkdf_key)

    leak_xor = xor_correct / (GUESSES * 256) * 100
    leak_hkdf = hkdf_correct / (GUESSES * 256) * 100

    print(f"\n  Hybrid key bits the attacker predicts "
          f"(average of {GUESSES} guesses):")
    print(f"    XOR:          {leak_xor:5.1f} %")
    print(f"    HKDF Cascade: {leak_hkdf:5.1f} %")
    print("\n  50 % is pure guessing. With XOR, every known input bit"
          "\n  reveals one bit of the hybrid key. With HKDF Cascade the"
          "\n  attacker learns nothing until the whole key is known.")
    pause()

    # Test 3: speed
    print(cyan("\n  Test 3: Speed\n"))

    speeds = {}

    for name, function in [("XOR", xor_combiner),
                           ("HKDF Cascade", hkdf_cascade)]:

        start = time.perf_counter()

        for _ in range(TIMED_CALLS):
            function(qkd_key, pqc_key)

        speeds[name] = (time.perf_counter() - start) / TIMED_CALLS * 1e6

    print(f"    XOR:          {speeds['XOR']:6.1f} microseconds per call")
    print(f"    HKDF Cascade: {speeds['HKDF Cascade']:6.1f} "
          "microseconds per call")
    pause()

    # Summary
    print(cyan("\n  SUMMARY\n"))

    rows = [
        ("", "XOR", "HKDF Cascade"),
        ("Key length", "256 bits", "256 bits"),
        ("Bits changed by a 1-bit flip", f"{avalanche_xor} of 256",
         f"{avalanche_hkdf} of 256"),
        (f"Bits predicted, {known} known", f"{leak_xor:.1f} %",
         f"{leak_hkdf:.1f} %"),
        ("Time per call", f"{speeds['XOR']:.1f} us",
         f"{speeds['HKDF Cascade']:.1f} us"),
    ]

    for label, xor_value, hkdf_value in rows:
        print(f"    {label:<30}{xor_value:>12}{hkdf_value:>16}")

    print("\n  Both give a 256-bit key that needs both inputs."
          "\n  XOR is faster, but HKDF Cascade hides the structure of its"
          "\n  inputs, at a cost of a few microseconds.\n")


def main():

    print(cyan("\n  HYBRID KEY EXCHANGE - INTERACTIVE"))
    print("  QKD (BB84)  +  PQC (ML-KEM-768)  ->  XOR and HKDF Cascade")

    qkd_key = qkd_part()
    pqc_key = pqc_part()
    xor_key, hkdf_key = combine_part(qkd_key, pqc_key)
    compare_part(qkd_key, pqc_key, xor_key, hkdf_key)


if __name__ == "__main__":
    main()
