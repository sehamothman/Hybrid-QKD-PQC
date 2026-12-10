import hashlib

qkd_key = bytes([0b10110010])
pqc_key = bytes([0b11001001])

combined_key = qkd_key + pqc_key

hybrid_key = hashlib.sha256(combined_key).digest()

print("Hybrid Key:", hybrid_key.hex())
print("Key Length:", len(hybrid_key) * 8)