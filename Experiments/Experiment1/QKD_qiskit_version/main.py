
from bb84_qiskit import bb84_qiskit
from pqc import generate_pqc_key
from combiner import xor_combiner, hkdf_cascade


def main():

    # Generate QKD shared keys with Qiskit quantum circuits
    result = bb84_qiskit()

    if result["status"] != "ok":
        print("BB84 was aborted:", result["reason"])
        return

    alice_qkd, bob_qkd, qber = (
        result["alice_key"], result["bob_key"], result["qber"]
    )

    # Generate PQC shared keys
    alice_pqc, bob_pqc = generate_pqc_key()

    # Verify initial key agreement
    assert alice_qkd == bob_qkd
    assert alice_pqc == bob_pqc

    # XOR combination
    alice_xor = xor_combiner(alice_qkd, alice_pqc)
    bob_xor = xor_combiner(bob_qkd, bob_pqc)

    # HKDF Cascade combination
    alice_hkdf = hkdf_cascade(alice_qkd, alice_pqc)
    bob_hkdf = hkdf_cascade(bob_qkd, bob_pqc)

    print("===== HYBRID QKD-PQC SYSTEM (QISKIT VERSION) =====")

    print("\n--- QKD (Qiskit circuits) ---")
    print("Qubits sent:", result["transmitted_bits"])
    print("Sifted bits:", result["sifted_bits"])
    print("QKD key:", alice_qkd.hex())
    print("Keys match:", alice_qkd == bob_qkd)
    print("QBER:", qber * 100, "%")

    print("\n--- PQC (ML-KEM-768) ---")
    print("PQC key:", alice_pqc.hex())
    print("Keys match:", alice_pqc == bob_pqc)

    print("\n--- XOR ---")
    print("Hybrid key:", alice_xor.hex())
    print("Keys match:", alice_xor == bob_xor)
    print("Key length:", len(alice_xor) * 8, "bits")

    print("\n--- HKDF Cascade ---")
    print("Hybrid key:", alice_hkdf.hex())
    print("Keys match:", alice_hkdf == bob_hkdf)
    print("Key length:", len(alice_hkdf) * 8, "bits")


if __name__ == "__main__":
    main()
