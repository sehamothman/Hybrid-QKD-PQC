from getpass import getpass
from qiskit import QuantumCircuit
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2
from qiskit.transpiler.preset_passmanagers import (
    generate_preset_pass_manager
)

# 1. Connect to IBM
service = QiskitRuntimeService(
    channel="ibm_quantum_platform",
    token=getpass("Enter IBM API key: ").strip(),
    instance="auto",
    plans_preference=["open"]
)

# 2. Select a real quantum computer
backend = service.least_busy(
    operational=True,
    simulator=False
)

print("Selected QPU:", backend.name)

# 3. Construct the quantum circuit
qc = QuantumCircuit(1)
qc.h(0)
qc.measure_all()

print("\nQuantum circuit:")
print(qc.draw())

# 4. Transpile for real hardware
pm = generate_preset_pass_manager(
    backend=backend,
    optimization_level=1
)

isa_circuit = pm.run(qc)

# 5. Execute on real quantum hardware
sampler = SamplerV2(mode=backend)

job = sampler.run([isa_circuit], shots=1024)

print("Job ID:", job.job_id())
print("Waiting for quantum hardware...")

# 6. Retrieve results
result = job.result()
counts = result[0].data.meas.get_counts()

print("\nMeasurement results:", counts)

total = sum(counts.values())

for bit, count in sorted(counts.items()):
    print(f"State {bit}: {count / total * 100:.2f}%")