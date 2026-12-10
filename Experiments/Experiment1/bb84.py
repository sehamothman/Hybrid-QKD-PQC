
import numpy as np
import secrets


def bb84(num_bits=2048, key_length=256):

    # Step 1: Alice generates random bits
    alice_bits = np.array([
        secrets.randbelow(2) for _ in range(num_bits)
    ])

    # Step 2: Alice randomly selects bases
    alice_bases = np.array([
        secrets.randbelow(2) for _ in range(num_bits)
    ])

    # Step 3: Bob randomly selects bases
    bob_bases = np.array([
        secrets.randbelow(2) for _ in range(num_bits)
    ])

    # Step 4: Bob measures the transmitted states
    bob_bits = np.array([
        alice_bits[i]
        if alice_bases[i] == bob_bases[i]
        else secrets.randbelow(2)
        for i in range(num_bits)
    ])

    # Step 5: Identify matching bases
    matching = alice_bases == bob_bases

    # Step 6: Sift the keys
    alice_key = alice_bits[matching]
    bob_key = bob_bits[matching]

    # Step 7: Calculate simulated QBER
    qber = np.mean(alice_key != bob_key)

    # Step 8: Check the available key length
    if len(alice_key) < key_length:
        raise ValueError("Not enough matching bits.")

    # Step 9: Select 256 bits
    alice_key = alice_key[:key_length]
    bob_key = bob_key[:key_length]

    # Step 10: Convert bits into bytes
    alice_key = np.packbits(alice_key).tobytes()
    bob_key = np.packbits(bob_key).tobytes()

    return alice_key, bob_key, qber


if __name__ == "__main__":

    alice_key, bob_key, qber = bb84()

    print("Alice's key:", alice_key.hex())
    print("Bob's key:  ", bob_key.hex())

    print("Keys match:", alice_key == bob_key)
    print("Key length:", len(alice_key) * 8, "bits")
    print("QBER:", qber * 100, "%")
