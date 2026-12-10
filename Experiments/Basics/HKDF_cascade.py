
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# Example input keys (8 bits each)
qkd_key = bytes([0b10110010])
pqc_key = bytes([0b11001001])

# Stage 1: Derive an intermediate key from QKD
intermediate_key = HKDF(
    algorithm=hashes.SHA256(),
    length=32,
    salt=None,
    info=b"Hybrid-QKD-PQC-v1-stage1"
).derive(qkd_key)

# Stage 2: Combine the intermediate key with PQC
hybrid_key = HKDF(
    algorithm=hashes.SHA256(),
    length=32,
    salt=intermediate_key,
    info=b"Hybrid-QKD-PQC-v1-stage2"
).derive(pqc_key)

print("QKD Key:", qkd_key.hex())
print("PQC Key:", pqc_key.hex())
print("Intermediate Key:", intermediate_key.hex())
print("Hybrid Key:", hybrid_key.hex())
print("Key Length:", len(hybrid_key) * 8, "bits")
