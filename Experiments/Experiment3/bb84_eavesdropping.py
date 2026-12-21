
import json
import numpy as np

from getpass import getpass
from datetime import datetime, timezone

from qiskit import QuantumCircuit
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2
from qiskit.transpiler.preset_passmanagers import (
    generate_preset_pass_manager
)


# ==========================================
# 1. Experimental configuration
# ==========================================

N_BITS = 256
BACKEND_NAME = "ibm_kingston"

rng = np.random.default_rng(42)


# ==========================================
# 2. Connect to IBM Quantum
# ==========================================

service = QiskitRuntimeService(
    channel="ibm_quantum_platform",
    token=getpass("Enter IBM API key: ").strip(),
    instance="auto",
    plans_preference=["open"]
)

backend = service.backend(BACKEND_NAME)

print("Quantum processor:", backend.name)
print("Physical qubits:", backend.num_qubits)


# ==========================================
# 3. Alice, Bob and Eve select their bases
# ==========================================

# Basis 0 = Z
# Basis 1 = X

alice_bits = rng.integers(0, 2, N_BITS)
alice_bases = rng.integers(0, 2, N_BITS)
bob_bases = rng.integers(0, 2, N_BITS)

eve_bases = rng.integers(0, 2, N_BITS)


# ==========================================
# 4. Construct quantum circuits
# ==========================================

circuits = []

for bit, a_basis, b_basis, e_basis in zip(
    alice_bits,
    alice_bases,
    bob_bases,
    eve_bases
):

    # One qubit and two classical bits
    # c[0] = Eve's measurement
    # c[1] = Bob's measurement

    qc = QuantumCircuit(1, 2)

    # -------- Alice --------

    if bit == 1:
        qc.x(0)

    if a_basis == 1:
        qc.h(0)

    qc.barrier()

    # -------- Eve --------

    # Rotate into Eve's measurement basis
    if e_basis == 1:
        qc.h(0)

    # Intermediate measurement
    qc.measure(0, 0)

    # Restore the post-measurement state
    # to Eve's selected basis
    if e_basis == 1:
        qc.h(0)

    qc.barrier()

    # -------- Bob --------

    if b_basis == 1:
        qc.h(0)

    qc.measure(0, 1)

    circuits.append(qc)

print("BB84 circuits created:", len(circuits))

print("\nExample quantum circuit:")
print(circuits[0].draw())


# ==========================================
# 5. Transpile circuits
# ==========================================

pm = generate_preset_pass_manager(
    backend=backend,
    optimization_level=1,
    seed_transpiler=42
)

isa_circuits = pm.run(circuits)


# ==========================================
# 6. Execute on real IBM quantum hardware
# ==========================================

sampler = SamplerV2(mode=backend)

job = sampler.run(
    isa_circuits,
    shots=1
)

print("\nJob ID:", job.job_id())
print("Waiting for quantum hardware...")

result = job.result()


# ==========================================
# 7. Extract measurement results
# ==========================================

eve_bits = []
bob_bits = []

for pub_result in result:

    counts = pub_result.data.c.get_counts()

    measured = next(iter(counts))

    # Qiskit ordering: c[1] c[0]
    bob_bit = int(measured[0])
    eve_bit = int(measured[1])

    bob_bits.append(bob_bit)
    eve_bits.append(eve_bit)

bob_bits = np.array(bob_bits)
eve_bits = np.array(eve_bits)


# ==========================================
# 8. Basis reconciliation
# ==========================================

matching_bases = alice_bases == bob_bases

alice_sifted = alice_bits[matching_bases]
bob_sifted = bob_bits[matching_bases]
eve_sifted = eve_bits[matching_bases]

sifted_length = len(alice_sifted)

if sifted_length == 0:
    raise RuntimeError("No matching bases found.")


# ==========================================
# 9. Calculate security metrics
# ==========================================

errors = int(np.sum(alice_sifted != bob_sifted))

qber = errors / sifted_length

agreement_rate = 1 - qber

sifting_rate = sifted_length / N_BITS

eve_agreement = float(
    np.mean(alice_sifted == eve_sifted)
)

eve_correct_basis = float(
    np.mean(alice_bases == eve_bases)
)


# ==========================================
# 10. Display results
# ==========================================

print("\n========== BB84 RESULTS ==========")

print("Backend:", backend.name)
print("Eavesdropping: Enabled")
print("Attack: Intercept-resend")
print("Interception rate: 100%")

print("Transmitted bits:", N_BITS)
print("Sifted bits:", sifted_length)
print("Incorrect bits:", errors)

print(f"Sifting rate: {sifting_rate * 100:.2f}%")
print(f"QBER: {qber * 100:.2f}%")
print(f"Agreement rate: {agreement_rate * 100:.2f}%")

print(
    f"Eve's correct basis rate: "
    f"{eve_correct_basis * 100:.2f}%"
)

print(
    f"Eve's bit agreement rate: "
    f"{eve_agreement * 100:.2f}%"
)

print("==================================")


# ==========================================
# 11. Save experimental results
# ==========================================

results = {
    "experiment": "BB84 with eavesdropping",
    "environment": "Real quantum hardware",
    "attack": "Intercept-resend",
    "interception_rate_percent": 100,
    "backend": backend.name,
    "job_id": job.job_id(),
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "random_seed": 42,
    "transmitted_bits": N_BITS,
    "sifted_bits": sifted_length,
    "incorrect_bits": errors,
    "sifting_rate_percent": sifting_rate * 100,
    "qber_percent": qber * 100,
    "agreement_rate_percent": agreement_rate * 100,
    "eve_correct_basis_percent": eve_correct_basis * 100,
    "eve_agreement_percent": eve_agreement * 100,
    "alice_bits": alice_bits.tolist(),
    "alice_bases": alice_bases.tolist(),
    "bob_bits": bob_bits.tolist(),
    "bob_bases": bob_bases.tolist(),
    "eve_bits": eve_bits.tolist(),
    "eve_bases": eve_bases.tolist()
}

with open("bb84_eavesdropping_results.json", "w") as file:
    json.dump(results, file, indent=4)

print("\nResults saved to bb84_eavesdropping_results.json")
