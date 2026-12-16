
import hashlib
import hmac

from Crypto.Hash import KMAC256
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def validate_keys(qkd_key, pqc_key):
    if len(qkd_key) != 32 or len(pqc_key) != 32:
        raise ValueError("Both keys must be 32 bytes.")


# Method 1: XOR
def xor_combiner(qkd_key, pqc_key):

    validate_keys(qkd_key, pqc_key)

    return bytes(
        a ^ b for a, b in zip(qkd_key, pqc_key)
    )


# Method 2: SHA-256 over the concatenated keys
def sha256_concat(qkd_key, pqc_key):

    validate_keys(qkd_key, pqc_key)

    return hashlib.sha256(qkd_key + pqc_key).digest()


# Method 3: SHA3-256 over the concatenated keys
def sha3_concat(qkd_key, pqc_key):

    validate_keys(qkd_key, pqc_key)

    return hashlib.sha3_256(qkd_key + pqc_key).digest()


# Method 4: HMAC-SHA256 keyed with the QKD key
def hmac_combiner(qkd_key, pqc_key):

    validate_keys(qkd_key, pqc_key)

    return hmac.new(
        key=qkd_key,
        msg=pqc_key,
        digestmod=hashlib.sha256
    ).digest()


# Method 5: KMAC256 keyed with the QKD key
def kmac_combiner(qkd_key, pqc_key):

    validate_keys(qkd_key, pqc_key)

    return KMAC256.new(
        key=qkd_key,
        data=pqc_key,
        mac_len=32,
        custom=b"Hybrid-QKD-PQC"
    ).digest()


# Method 6: HKDF over the concatenated keys
def hkdf_concat(qkd_key, pqc_key):

    validate_keys(qkd_key, pqc_key)

    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"Hybrid-Concatenation"
    ).derive(qkd_key + pqc_key)


# Method 7: HKDF Cascade (same as Experiment 1)
def hkdf_cascade(qkd_key, pqc_key):

    validate_keys(qkd_key, pqc_key)

    # Stage 1: Derive intermediate key from QKD
    intermediate_key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"Hybrid-QKD-PQC-v1-stage1"
    ).derive(qkd_key)

    # Stage 2: Combine with PQC key
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=intermediate_key,
        info=b"Hybrid-QKD-PQC-v1-stage2"
    ).derive(pqc_key)


# Method 8: XOR first, then HKDF
def xor_hkdf(qkd_key, pqc_key):

    validate_keys(qkd_key, pqc_key)

    xor_key = bytes(
        a ^ b for a, b in zip(qkd_key, pqc_key)
    )

    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"Hybrid-XOR-HKDF"
    ).derive(xor_key)


COMBINERS = {
    "XOR": xor_combiner,
    "XOR + HKDF": xor_hkdf,
    "SHA-256 Concat": sha256_concat,
    "SHA3-256 Concat": sha3_concat,
    "HMAC-SHA256": hmac_combiner,
    "KMAC256": kmac_combiner,
    "HKDF Concat": hkdf_concat,
    "HKDF Cascade": hkdf_cascade,
}


if __name__ == "__main__":

    import secrets

    qkd_key = secrets.token_bytes(32)
    pqc_key = secrets.token_bytes(32)

    for name, function in COMBINERS.items():
        hybrid_key = function(qkd_key, pqc_key)
        print(f"{name:16}", hybrid_key.hex(), len(hybrid_key) * 8, "bits")
