
import hashlib
import math
import secrets

import numpy as np


QBER_THRESHOLD = 0.11     # BB84 is aborted above 11 % errors
SAMPLE_FRACTION = 0.25    # share of the sifted bits sacrificed to estimate QBER
VERIFY_BITS = 32          # length of the tag used to confirm that keys match
MAX_PASSES = 40           # upper limit of error-correction passes


class QKDAbort(ValueError):
    """Raised when BB84 cannot deliver a key (too many errors or too few bits)."""


def binary_entropy(p):

    if p <= 0 or p >= 1:
        return 0.0

    return -p * math.log2(p) - (1 - p) * math.log2(1 - p)


def parity(bits, positions):

    return int(bits[positions].sum() & 1)


def verification_tag(bits):

    digest = hashlib.sha256(np.packbits(bits).tobytes()).digest()

    return digest[:VERIFY_BITS // 8]


def error_correction(alice_bits, bob_bits, qber, rng):
    """
    Simplified Cascade: Alice and Bob compare block parities over the public
    channel and Bob fixes one error in every block whose parity differs.
    Returns Bob's corrected bits, the number of leaked bits and a success flag.
    Every disclosed parity and every tag bit counts as leaked.
    """

    bob_bits = bob_bits.copy()
    n = len(alice_bits)
    leaked = 0

    def keys_match():
        return verification_tag(alice_bits) == verification_tag(bob_bits)

    # No errors seen in the sample: the keys probably match already
    if qber == 0:
        leaked += VERIFY_BITS
        if keys_match():
            return bob_bits, leaked, True

    # First block size follows the usual Cascade rule (about 0.73 / QBER)
    block_size = max(2, math.ceil(0.73 / max(qber, 0.01)))

    for pass_number in range(1, MAX_PASSES + 1):

        order = list(range(n))
        rng.shuffle(order)
        order = np.array(order)

        for start in range(0, n, block_size):

            block = order[start:start + block_size]
            leaked += 1

            if parity(alice_bits, block) == parity(bob_bits, block):
                continue

            # Binary search for one wrong bit inside this block
            while len(block) > 1:
                half = block[:len(block) // 2]
                leaked += 1
                if parity(alice_bits, half) != parity(bob_bits, half):
                    block = half
                else:
                    block = block[len(block) // 2:]

            bob_bits[block[0]] ^= 1

        # Blocks double in size for the first four passes, then stay fixed
        if pass_number < 4:
            block_size = min(block_size * 2, max(2, n // 2))

        # After four passes, confirm with a short tag; repeat if it differs
        if pass_number >= 4:
            leaked += VERIFY_BITS
            if keys_match():
                return bob_bits, leaked, True

    return bob_bits, leaked, False


def privacy_amplification(bits, key_length, seed):
    """Compress the corrected bits with a Toeplitz (universal) hash matrix."""

    n = len(bits)
    rows = np.arange(key_length).reshape(-1, 1)
    columns = np.arange(n).reshape(1, -1)
    toeplitz = seed[rows - columns + n - 1]

    return (toeplitz.astype(np.int64) @ bits.astype(np.int64)) % 2


def classical_channel(alice_bits, alice_bases, bob_bases, noise,
                      eve_fraction, rng):
    """
    Send the qubits to Bob using classical probabilities: the outcome of
    every measurement is drawn with the probability quantum theory gives.
    Returns the bits Bob measures.
    """

    num_bits = len(alice_bits)
    bob_bits = np.zeros(num_bits, dtype=int)

    for i in range(num_bits):

        bit, basis = alice_bits[i], alice_bases[i]

        # Eve intercepts this qubit, measures it and resends it
        if rng.random() < eve_fraction:
            eve_basis = rng.getrandbits(1)
            if eve_basis != basis:
                bit = rng.getrandbits(1)
            basis = eve_basis

        # Bob measures; a different basis gives a random result
        if bob_bases[i] != basis:
            bit = rng.getrandbits(1)

        # Channel noise flips the measured bit
        if rng.random() < noise:
            bit ^= 1

        bob_bits[i] = bit

    return bob_bits


def bb84_run(num_bits=2048, key_length=256, noise=0.0,
             eve_fraction=0.0, rng=None, channel=None):
    """
    Simulate one BB84 session and return a dictionary describing it.

    noise        : probability that the channel flips a bit (0.03 = 3 %)
    eve_fraction : share of the qubits Eve intercepts and resends (0 to 1)
    rng          : random generator; the default uses the operating system.
                   Pass random.Random(seed) for repeatable experiments.
    channel      : how the qubits are sent. The default is classical_channel;
                   bb84_qiskit.qiskit_channel runs real quantum circuits.
    """

    if channel is None:
        channel = classical_channel

    if rng is None:
        rng = secrets.SystemRandom()

    # Step 1: Alice generates random bits
    alice_bits = np.array([rng.getrandbits(1) for _ in range(num_bits)])

    # Step 2: Alice randomly selects bases
    alice_bases = np.array([rng.getrandbits(1) for _ in range(num_bits)])

    # Step 3: Bob randomly selects bases
    bob_bases = np.array([rng.getrandbits(1) for _ in range(num_bits)])

    # Step 4: The qubits travel through the channel and Bob measures them
    bob_bits = channel(
        alice_bits, alice_bases, bob_bases, noise, eve_fraction, rng
    )

    # Step 5: Sifting - keep the positions where the bases match
    matching = alice_bases == bob_bases
    alice_sifted = alice_bits[matching]
    bob_sifted = bob_bits[matching]

    result = {
        "status": "aborted", "reason": "", "transmitted_bits": num_bits,
        "sifted_bits": len(alice_sifted), "sample_bits": 0, "raw_key_bits": 0,
        "qber": 0.0, "errors_before_correction": 0, "leaked_bits": 0,
        "secret_bits": 0, "alice_key": None, "bob_key": None,
    }

    # Step 6: Parameter estimation - disclose a random sample, then discard it
    sample_size = int(len(alice_sifted) * SAMPLE_FRACTION)

    if sample_size == 0:
        result["reason"] = "Not enough matching bits."
        return result

    order = list(range(len(alice_sifted)))
    rng.shuffle(order)
    sample, keep = np.array(order[:sample_size]), np.array(order[sample_size:])

    qber = float(np.mean(alice_sifted[sample] != bob_sifted[sample]))
    alice_raw, bob_raw = alice_sifted[keep], bob_sifted[keep]

    result.update(
        sample_bits=sample_size, raw_key_bits=len(alice_raw), qber=qber,
        errors_before_correction=int(np.sum(alice_raw != bob_raw)),
    )

    if qber > QBER_THRESHOLD:
        result["reason"] = (
            f"QBER {qber * 100:.1f}% is above the "
            f"{QBER_THRESHOLD * 100:.0f}% threshold: possible eavesdropping."
        )
        return result

    # Step 7: Error correction (simplified Cascade)
    bob_corrected, leaked, success = error_correction(
        alice_raw, bob_raw, qber, rng
    )
    result["leaked_bits"] = leaked

    if not success:
        result["reason"] = "Error correction failed."
        return result

    # Step 8: How many secret bits remain (asymptotic estimate)
    secret_bits = math.floor(
        len(alice_raw) * (1 - binary_entropy(qber)) - leaked
    )
    result["secret_bits"] = max(secret_bits, 0)

    if secret_bits < key_length:
        result["reason"] = (
            f"Not enough secret bits: {max(secret_bits, 0)} available, "
            f"{key_length} needed."
        )
        return result

    # Step 9: Privacy amplification with a public random seed
    seed = np.array([
        rng.getrandbits(1) for _ in range(len(alice_raw) + key_length - 1)
    ])
    alice_final = privacy_amplification(alice_raw, key_length, seed)
    bob_final = privacy_amplification(bob_corrected, key_length, seed)

    # Step 10: Convert bits into bytes
    result.update(
        status="ok",
        alice_key=np.packbits(alice_final).tobytes(),
        bob_key=np.packbits(bob_final).tobytes(),
    )

    return result


def bb84(num_bits=2048, key_length=256, noise=0.0, eve_fraction=0.0,
         channel=None):
    """Return Alice's key, Bob's key and the estimated QBER (as before)."""

    result = bb84_run(num_bits, key_length, noise, eve_fraction,
                      channel=channel)

    if result["status"] != "ok":
        raise QKDAbort(result["reason"])

    return result["alice_key"], result["bob_key"], result["qber"]


if __name__ == "__main__":

    alice_key, bob_key, qber = bb84()

    print("Alice's key:", alice_key.hex())
    print("Bob's key:  ", bob_key.hex())

    print("Keys match:", alice_key == bob_key)
    print("Key length:", len(alice_key) * 8, "bits")
    print("QBER:", qber * 100, "%")

    print("\n--- With 3 % channel noise ---")
    result = bb84_run(noise=0.03)
    print("Status:", result["status"], result["reason"])
    print("Estimated QBER:", round(result["qber"] * 100, 2), "%")
    print("Errors corrected:", result["errors_before_correction"])
    print("Leaked bits:", result["leaked_bits"])
    print("Keys match:", result["alice_key"] == result["bob_key"])

    print("\n--- With Eve intercepting every qubit ---")
    result = bb84_run(eve_fraction=1.0)
    print("Status:", result["status"], "-", result["reason"])
