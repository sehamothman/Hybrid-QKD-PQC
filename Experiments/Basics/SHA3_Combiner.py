import hashlib

qkd_key = bytes([0b10110010])
pqc_key = bytes([0b11001001])

hybrid_key = hashlib.sha3_256(
    qkd_key + pqc_key
).digest()

print("Hybrid Key:", hybrid_key.hex())
print("Key Length:", len(hybrid_key) * 8)