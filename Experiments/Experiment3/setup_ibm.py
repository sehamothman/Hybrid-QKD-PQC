from getpass import getpass
from qiskit_ibm_runtime import QiskitRuntimeService

api_key = getpass("Enter IBM API key: ").strip()

print("Number of characters entered:", len(api_key))

# Verify authentication before saving
service = QiskitRuntimeService(
    channel="ibm_quantum_platform",
    token=api_key,
    instance="auto",
    plans_preference=["open"]
)

print("Authentication successful!")

# Save the verified API key locally
QiskitRuntimeService.save_account(
    channel="ibm_quantum_platform",
    token=api_key,
    instance="auto",
    plans_preference=["open"],
    set_as_default=True,
    overwrite=True
)

print("IBM account saved successfully!")