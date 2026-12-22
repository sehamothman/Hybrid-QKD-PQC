
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# FIRST CHECK: It only confirms that each key is 32 bytes, which is 256 bits. If either is the wrong length, the program stops with an error. This guards against mistakes, such as passing in a key that was cut short.
def validate_keys(qkd_key, pqc_key):
    if len(qkd_key) != 32 or len(pqc_key) != 32:
        raise ValueError("Both keys must be 32 bytes.")


# Method 1: XOR
def xor_combiner(qkd_key, pqc_key):

    validate_keys(qkd_key, pqc_key)

    return bytes(
        #Zip: pairs the keys up, first byte with first byte, second with second, and so on.
        a ^ b for a, b in zip(qkd_key, pqc_key)
    )


# Method 2: HKDF Cascade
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
    hybrid_key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=intermediate_key,
        info=b"Hybrid-QKD-PQC-v1-stage2"
    ).derive(pqc_key)

    return hybrid_key
