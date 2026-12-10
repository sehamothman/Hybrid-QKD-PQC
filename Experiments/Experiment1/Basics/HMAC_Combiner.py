import hmac
import hashlib

qkd_key = bytes([0b10110010])
pqc_key = bytes([0b11001001])

hybrid_key = hmac.new(
    key=qkd_key,
    msg=pqc_key,
    digestmod=hashlib.sha256
).digest()

print("Hybrid Key:", hybrid_key.hex())
print("Key Length:", len(hybrid_key) * 8)