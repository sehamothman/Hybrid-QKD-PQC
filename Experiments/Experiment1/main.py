
from bb84 import bb84
from pqc import generate_pqc_key
from combiner import xor_combiner, hkdf_cascade


def main():

    # Generate QKD shared keys
    alice_qkd, bob_qkd, qber = bb84()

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

    print("===== HYBRID QKD-PQC SYSTEM =====")

    print("\n--- QKD ---")
    print("Keys match:", alice_qkd == bob_qkd)
    print("QBER:", qber * 100, "%")

    print("\n--- PQC ---")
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
