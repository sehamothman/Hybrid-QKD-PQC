
import random

import numpy as np

from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error

from bb84 import bb84_run


CHUNK = 128        # qubits simulated together in one circuit

_simulators = {}   # one simulator per noise level, created when first needed


def build_circuit(alice_bits, alice_bases, bob_bases, intercepted,
                  eve_bases, with_noise=False):
    """
    Build the BB84 circuit: one qubit per transmitted bit.

    Alice : X gate if the bit is 1, H gate for the diagonal basis
    Eve   : measures in her basis, which also re-prepares the qubit
    Noise : an identity gate marks the channel (noise is attached to it)
    Bob   : H gate for the diagonal basis, then a measurement
    """

    n = len(alice_bits)

    qubits = QuantumRegister(n, "q")
    eve_register = ClassicalRegister(n, "eve")
    bob_register = ClassicalRegister(n, "bob")

    circuit = QuantumCircuit(qubits, eve_register, bob_register)

    for i in range(n):

        # Alice prepares the qubit
        if alice_bits[i]:
            circuit.x(i)
        if alice_bases[i]:
            circuit.h(i)

        # Eve intercepts, measures and resends
        if intercepted[i]:
            if eve_bases[i]:
                circuit.h(i)
            circuit.measure(qubits[i], eve_register[i])
            if eve_bases[i]:
                circuit.h(i)

        # The channel
        if with_noise:
            circuit.id(i)

        # Bob measures
        if bob_bases[i]:
            circuit.h(i)
        circuit.measure(qubits[i], bob_register[i])

    return circuit


def get_simulator(noise):

    if noise not in _simulators:

        options = {"method": "stabilizer"}

        if noise > 0:
            # A depolarizing channel of strength 2 * noise flips a
            # measurement with probability noise in both bases
            noise_model = NoiseModel()
            noise_model.add_all_qubit_quantum_error(
                depolarizing_error(2 * noise, 1), ["id"]
            )
            options["noise_model"] = noise_model

        _simulators[noise] = AerSimulator(**options)

    return _simulators[noise]


def qiskit_channel(alice_bits, alice_bases, bob_bases, noise,
                   eve_fraction, rng):
    """
    Send the qubits to Bob as quantum circuits on the Qiskit Aer simulator.
    Has the same inputs and output as bb84.classical_channel.
    """

    num_bits = len(alice_bits)

    # Eve's choices are classical: which qubits to attack and in which basis
    intercepted = [rng.random() < eve_fraction for _ in range(num_bits)]
    eve_bases = [rng.getrandbits(1) for _ in range(num_bits)]

    circuits = []

    for start in range(0, num_bits, CHUNK):

        end = start + CHUNK

        circuits.append(build_circuit(
            alice_bits[start:end], alice_bases[start:end],
            bob_bases[start:end], intercepted[start:end],
            eve_bases[start:end], with_noise=noise > 0,
        ))

    # Every qubit is sent once, so each circuit runs for a single shot
    result = get_simulator(noise).run(
        circuits, shots=1, memory=True, seed_simulator=rng.getrandbits(31)
    ).result()

    bob_bits = []

    for index in range(len(circuits)):

        # The result looks like "bob_bits eve_bits", last qubit first
        bob_word = result.get_memory(index)[0].split(" ")[0]
        bob_bits.extend(int(character) for character in reversed(bob_word))

    return np.array(bob_bits)


def bb84_qiskit(num_bits=2048, key_length=256, noise=0.0,
                eve_fraction=0.0, rng=None):
    """One BB84 session whose quantum part runs as Qiskit circuits."""

    return bb84_run(num_bits, key_length, noise, eve_fraction, rng=rng,
                    channel=qiskit_channel)


if __name__ == "__main__":

    print("Example circuit for four qubits")
    print("Qubits 1 and 3 are intercepted by Eve; noise acts on the I gates\n")

    example = build_circuit(
        alice_bits=[1, 0, 1, 0], alice_bases=[0, 1, 1, 0],
        bob_bases=[0, 1, 0, 1], intercepted=[False, True, False, True],
        eve_bases=[0, 0, 1, 1], with_noise=True,
    )
    print(example.draw("text"))

    rng = random.Random(517)

    for title, settings in [
        ("No eavesdropper, no noise", {}),
        ("3 % channel noise", {"noise": 0.03}),
        ("Eve intercepts every qubit", {"eve_fraction": 1.0}),
    ]:

        result = bb84_qiskit(rng=rng, **settings)

        print(f"\n--- {title} ---")
        print("Status:", result["status"], result["reason"])
        print("Estimated QBER:", round(result["qber"] * 100, 2), "%")

        if result["status"] == "ok":
            print("Key:", result["alice_key"].hex())
            print("Keys match:", result["alice_key"] == result["bob_key"])
