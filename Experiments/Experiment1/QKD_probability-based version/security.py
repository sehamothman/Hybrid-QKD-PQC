# Security experiments for the two hybrid key combiners (XOR and HKDF Cascade)
#
# Both tests use random 32-byte values as the QKD key and the PQC key.
#
# Test 1: Avalanche effect
#   Question : if one bit of an input key is flipped, how many bits of the
#              hybrid key change?
#   Method   : 10,000 random key pairs. For each pair, one random bit of the
#              QKD key is flipped, then one random bit of the PQC key, and the
#              changed output bits are counted (Hamming distance).
#   Ideal    : about 50 % of the 256 output bits change.
#   Output   : results/avalanche_results.csv   (every trial)
#              results/avalanche_summary.csv   (mean, std, min, max)
#              results/avalanche.png           (bar chart)
#
# Test 2: Key compromise demonstration
#   Question : can an attacker rebuild the hybrid key with only one of the
#              two input keys?
#   Method   : one random key pair and three scenarios:
#                1. QKD key known, PQC key guessed at random
#                2. PQC key known, QKD key guessed at random
#                3. both keys known
#   Expected : False, False, True for both combiners.
#   Output   : printed on screen only.
#
# Note: these tests show how the combiners behave. They are not a proof of
# cryptographic security, and Test 2 uses a single random guess.


# avalanche_results.csv, avalanche_summary.csv, avalanche.png
import secrets
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from combiner import xor_combiner, hkdf_cascade


ITERATIONS = 10000

Path("results").mkdir(exist_ok=True)

methods = {
    "XOR": xor_combiner,
    "HKDF Cascade": hkdf_cascade
}


def hamming_distance(key1, key2):

    return sum(
        bin(a ^ b).count("1")
        for a, b in zip(key1, key2)
    )


def flip_one_bit(key):

    modified = bytearray(key)

    position = secrets.randbelow(len(key) * 8)

    modified[position // 8] ^= (
        1 << (position % 8)
    )

    return bytes(modified)


# Experiment 1: Avalanche effect

records = []

for i in range(ITERATIONS):

    qkd_key = secrets.token_bytes(32)
    pqc_key = secrets.token_bytes(32)

    modified_qkd = flip_one_bit(qkd_key)
    modified_pqc = flip_one_bit(pqc_key)

    for name, function in methods.items():

        original = function(qkd_key, pqc_key)

        changed_qkd = function(
            modified_qkd, pqc_key
        )

        changed_pqc = function(
            qkd_key, modified_pqc
        )

        for source, changed in [
            ("QKD", changed_qkd),
            ("PQC", changed_pqc)
        ]:

            distance = hamming_distance(
                original, changed
            )

            records.append({
                "Iteration": i + 1,
                "Method": name,
                "Modified_key": source,
                "Changed_bits": distance,
                "Avalanche_percent":
                    distance / 256 * 100
            })

df = pd.DataFrame(records)

df.to_csv(
    "results/avalanche_results.csv",
    index=False
)

summary = df.groupby(
    ["Method", "Modified_key"]
)["Avalanche_percent"].agg(
    ["mean", "std", "min", "max"]
)

print("===== AVALANCHE RESULTS =====")
print(summary)

summary.to_csv("results/avalanche_summary.csv")

# Generate graph
df.groupby(
    ["Method", "Modified_key"]
)["Avalanche_percent"].mean().unstack().plot(
    kind="bar",
    rot=0
)

plt.axhline(50, linestyle="--", label="50% reference")
plt.ylabel("Avalanche effect (%)")
plt.title("XOR vs. HKDF Cascade")
plt.legend()
plt.tight_layout()
plt.savefig("results/avalanche.png", dpi=300)
plt.close()


# Experiment 2: Key compromise demonstration

print("\n===== KEY COMPROMISE =====")

qkd_key = secrets.token_bytes(32)
pqc_key = secrets.token_bytes(32)

for name, function in methods.items():

    original = function(qkd_key, pqc_key)

    print("\n---", name, "---")

    # Attacker knows QKD but guesses PQC
    attempt1 = function(
        qkd_key, secrets.token_bytes(32)
    )

    print("QKD compromised:", attempt1 == original)

    # Attacker knows PQC but guesses QKD
    attempt2 = function(
        secrets.token_bytes(32), pqc_key
    )

    print("PQC compromised:", attempt2 == original)

    # Attacker knows both keys
    attempt3 = function(qkd_key, pqc_key)

    print("Both compromised:", attempt3 == original)
