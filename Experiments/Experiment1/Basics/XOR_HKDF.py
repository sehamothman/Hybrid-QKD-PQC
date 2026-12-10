from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

qkd_key = bytes([0b10110010])
pqc_key = bytes([0b11001001])

xor_key = bytes(
    a ^ b for a, b in zip(qkd_key, pqc_key)
)

hybrid_key = HKDF(
    algorithm=hashes.SHA256(),
    length=32,
    salt=None,
    info=b"Hybrid-XOR-HKDF"
).derive(xor_key)

print("Hybrid Key:", hybrid_key.hex())
print("Key Length:", len(hybrid_key) * 8)