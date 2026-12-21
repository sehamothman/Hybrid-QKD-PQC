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
print("Number of physical qubits:", backend.num_qubits)


# ==========================================
# 3. Alice generates random bits and bases
# ==========================================

# Basis 0 = Z
# Basis 1 = X

alice_bits = rng.integers(0, 2, N_BITS)
alice_bases = rng.integers(0, 2, N_BITS)


# ==========================================
# 4. Bob selects random measurement bases
# ==========================================

bob_bases = rng.integers(0, 2, N_BITS)


# ==========================================
# 5. Construct BB84 quantum circuits
# ==========================================

circuits = []

for bit, alice_basis, bob_basis in zip(
    alice_bits, alice_bases, bob_bases
):

    qc = QuantumCircuit(1, 1)

    # Alice encodes her bit
    if bit == 1:
        qc.x(0)

    # Alice selects her basis
    if alice_basis == 1:
        qc.h(0)

    # Separate preparation and measurement
    qc.barrier()

    # Bob selects his measurement basis
    if bob_basis == 1:
        qc.h(0)

    # Bob measures the quantum state
    qc.measure(0, 0)

    circuits.append(qc)

print("BB84 circuits created:", len(circuits))


# ==========================================
# 6. Transpile for real quantum hardware
# ==========================================

pm = generate_preset_pass_manager(
    backend=backend,
    optimization_level=1,
    seed_transpiler=42
)

isa_circuits = pm.run(circuits)


# ==========================================
# 7. Execute on IBM quantum hardware
# ==========================================

sampler = SamplerV2(mode=backend)

job = sampler.run(
    isa_circuits,
    shots=1
)

print("Job ID:", job.job_id())
print("Waiting for quantum hardware...")

result = job.result()


# ==========================================
# 8. Extract Bob's measured bits
# ==========================================

bob_bits = []

for pub_result in result:

    counts = pub_result.data.c.get_counts()

    measured_bit = int(next(iter(counts)))

    bob_bits.append(measured_bit)

bob_bits = np.array(bob_bits)


# ==========================================
# 9. Basis reconciliation (sifting)
# ==========================================

matching_bases = alice_bases == bob_bases

alice_sifted = alice_bits[matching_bases]
bob_sifted = bob_bits[matching_bases]

sifted_length = len(alice_sifted)

if sifted_length == 0:
    raise RuntimeError("No matching bases found.")


# ==========================================
# 10. Calculate QBER
# ==========================================

errors = int(np.sum(alice_sifted != bob_sifted))

qber = errors / sifted_length

agreement_rate = 1 - qber

sifting_rate = sifted_length / N_BITS


# ==========================================
# 11. Display experimental results
# ==========================================

print("\n========== BB84 RESULTS ==========")

print("Backend:", backend.name)
print("Eavesdropping: Disabled")
print("Transmitted bits:", N_BITS)
print("Sifted bits:", sifted_length)
print("Incorrect bits:", errors)

print(f"Sifting rate: {sifting_rate * 100:.2f}%")
print(f"QBER: {qber * 100:.2f}%")
print(f"Agreement rate: {agreement_rate * 100:.2f}%")

print("==================================")


# ==========================================
# 12. Save experimental results
# ==========================================

results = {
    "experiment": "BB84 without eavesdropping",
    "environment": "Real quantum hardware",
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
    "alice_bits": alice_bits.tolist(),
    "alice_bases": alice_bases.tolist(),
    "bob_bits": bob_bits.tolist(),
    "bob_bases": bob_bases.tolist()
}

with open("bb84_hardware_results.json", "w") as file:
    json.dump(results, file, indent=4)

print("\nResults saved to bb84_hardware_results.json")