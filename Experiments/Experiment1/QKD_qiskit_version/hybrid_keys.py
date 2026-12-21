
import time

from bb84_qiskit import bb84_qiskit
from pqc import generate_pqc_key


def generate_keys():
    """
    Run one real key establishment:
    a QKD key from the Qiskit BB84 circuits and a PQC key from ML-KEM-768.
    Returns both keys and the seconds each one took.
    """

    # QKD key (Qiskit circuits, then sifting, error correction and
    # privacy amplification)
    start = time.perf_counter()
    result = bb84_qiskit()
    qkd_seconds = time.perf_counter() - start

    if result["status"] != "ok":
        raise RuntimeError("BB84 was aborted: " + result["reason"])

    if result["alice_key"] != result["bob_key"]:
        raise RuntimeError("Alice and Bob hold different QKD keys.")

    # PQC key (key generation, encapsulation and decapsulation)
    start = time.perf_counter()
    alice_pqc, bob_pqc = generate_pqc_key()
    pqc_seconds = time.perf_counter() - start

    if alice_pqc != bob_pqc:
        raise RuntimeError("Alice and Bob hold different PQC keys.")

    return result["alice_key"], alice_pqc, qkd_seconds, pqc_seconds


def generate_many(count):
    """Generate several real key pairs and show the progress."""

    keys = []

    for i in range(count):

        keys.append(generate_keys())

        if (i + 1) % 25 == 0 or i + 1 == count:
            print(f"  {i + 1} of {count} key pairs generated")

    return keys


if __name__ == "__main__":

    qkd_key, pqc_key, qkd_seconds, pqc_seconds = generate_keys()

    print("QKD key:", qkd_key.hex(), f"({qkd_seconds * 1000:.1f} ms)")
    print("PQC key:", pqc_key.hex(), f"({pqc_seconds * 1000:.1f} ms)")
