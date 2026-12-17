"""
hybrid.py - the hybrid key exchange (QKD + CRYSTALS-Kyber) for ONE pair.

This file knows nothing about phones or web pages. It only does the crypto:

    1. QKD      : a simulation of the BB84 protocol        -> key number 1
    2. Kyber    : real ML-KEM-768 (the NIST name for Kyber) -> key number 2
    3. Combine  : HKDF(key1 + key2)                         -> session key
    4. Encrypt  : AES-256-GCM with the session key

If you already have your own simulation, replace bb84() with it.
"""
import hashlib
import secrets

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from kyber_py.ml_kem import ML_KEM_768

QBER_LIMIT = 0.11  # above 11% errors BB84 is considered tapped


def bb84(n_qubits=512, eve=False):
    """Simulate BB84. Returns Alice's key, Bob's key and the error rate."""
    coin = lambda: secrets.randbelow(2)

    alice_bits = [coin() for _ in range(n_qubits)]
    alice_bases = [coin() for _ in range(n_qubits)]   # 0 = "+", 1 = "x"
    bob_bases = [coin() for _ in range(n_qubits)]
    bob_bits = []

    for i in range(n_qubits):
        bit, basis = alice_bits[i], alice_bases[i]

        if eve:                       # Eve measures the photon and resends it
            eve_basis = coin()
            if eve_basis != basis:    # wrong basis -> her result is random
                bit = coin()
            basis = eve_basis         # the photon now carries Eve's basis

        if bob_bases[i] != basis:     # Bob picked a different basis -> random
            bit = coin()
        bob_bits.append(bit)

    # Sifting: keep only the positions where Alice and Bob used the same basis
    sifted = [i for i in range(n_qubits) if alice_bases[i] == bob_bases[i]]

    # Sacrifice half of the sifted bits to measure the error rate (QBER)
    half = len(sifted) // 2
    check, keep = sifted[:half], sifted[half:]
    errors = sum(alice_bits[i] != bob_bits[i] for i in check)
    qber = errors / len(check)

    # Privacy amplification (simplified): hash the remaining bits to 32 bytes
    to_key = lambda bits: hashlib.sha256(
        "".join(str(bits[i]) for i in keep).encode()).digest()

    return {
        "alice_key": to_key(alice_bits),
        "bob_key": to_key(bob_bits),
        "qubits": n_qubits,
        "sifted": len(sifted),
        "qber": qber,
        "tapped": qber > QBER_LIMIT,
    }


def combine(qkd_key, kyber_key):
    """Mix both keys. The result is safe if at least ONE of them is safe."""
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                info=b"hybrid-qkd-kyber-demo").derive(qkd_key + kyber_key)


def run_exchange(message, eve=False):
    """Run the whole exchange for one message. Returns a report (a dict)."""
    report = {"eve": eve}

    # ---- 1. QKD ----------------------------------------------------------
    qkd = bb84(eve=eve)
    report.update(qubits=qkd["qubits"], sifted=qkd["sifted"],
                  qber=round(qkd["qber"] * 100, 1))
    if qkd["tapped"]:
        report["status"] = "aborted"       # key is thrown away, nothing sent
        return report

    # ---- 2. Kyber --------------------------------------------------------
    public_key, private_key = ML_KEM_768.keygen()          # Bob
    alice_kyber, kyber_ct = ML_KEM_768.encaps(public_key)  # Alice
    bob_kyber = ML_KEM_768.decaps(private_key, kyber_ct)   # Bob
    report["kyber_ct_bytes"] = len(kyber_ct)

    # ---- 3. Combine ------------------------------------------------------
    alice_session = combine(qkd["alice_key"], alice_kyber)
    bob_session = combine(qkd["bob_key"], bob_kyber)
    report["key_fingerprint"] = alice_session.hex()[:16]
    report["qkd_fingerprint"] = qkd["alice_key"].hex()[:16]
    report["kyber_fingerprint"] = alice_kyber.hex()[:16]

    # The full keys, for each participant's own phone only
    report["alice_keys"] = {"qkd": qkd["alice_key"].hex(),
                            "kyber": alice_kyber.hex(),
                            "hybrid": alice_session.hex()}
    report["bob_keys"] = {"qkd": qkd["bob_key"].hex(),
                          "kyber": bob_kyber.hex(),
                          "hybrid": bob_session.hex()}

    # ---- 4. Alice encrypts, Bob decrypts ---------------------------------
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(alice_session).encrypt(nonce, message.encode(), None)
    plaintext = AESGCM(bob_session).decrypt(nonce, ciphertext, None).decode()

    report.update(status="ok", ciphertext=ciphertext.hex(), plaintext=plaintext)
    return report


if __name__ == "__main__":      # quick test:  python hybrid.py
    print("No Eve :", run_exchange("hello Bob"))
    print("Eve    :", run_exchange("hello Bob", eve=True))
