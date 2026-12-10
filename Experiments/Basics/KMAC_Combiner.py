from Crypto.Hash import KMAC256
import secrets

qkd_key = secrets.token_bytes(32)
pqc_key = secrets.token_bytes(32)

kmac = KMAC256.new(
    key=qkd_key,
    data=pqc_key,
    mac_len=32,
    custom=b"Hybrid-QKD-PQC"
)

hybrid_key = kmac.digest()

print("Hybrid Key:", hybrid_key.hex())
print("Key Length:", len(hybrid_key) * 8)