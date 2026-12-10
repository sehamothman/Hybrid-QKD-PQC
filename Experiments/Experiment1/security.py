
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
