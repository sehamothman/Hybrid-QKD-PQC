qkd_key = 0b10110010
pqc_key = 0b11001001

hybrid_key = qkd_key ^ pqc_key

print(format(hybrid_key, "08b"))

## OUTPUT : 01111011