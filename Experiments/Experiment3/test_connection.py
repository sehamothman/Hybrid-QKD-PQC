from getpass import getpass
from qiskit_ibm_runtime import QiskitRuntimeService

api_key = getpass("Enter your NEW IBM API key: ").strip()

print("Number of characters entered:", len(api_key))

if not api_key:
    raise ValueError("No API key was entered!")

service = QiskitRuntimeService(
    channel="ibm_quantum_platform",
    token=api_key,
    plans_preference=["open"]
)

print("Connected successfully!")

for backend in service.backends(
    simulator=False,
    operational=True
):
    print(f"{backend.name}: {backend.num_qubits} qubits")