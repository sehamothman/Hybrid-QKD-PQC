# The big picture : use already implemented libraries.
#keygen makes a pair of keys.
#encaps locks a secret.
#decaps unlocks it.

from pqcrypto.kem.ml_kem_768 import (
    keygen,
    encaps,
    decaps
)


def generate_pqc_key():

    # Step 1: Alice generates a key pair
    public_key, private_key = keygen()

    # Step 2: Bob encapsulates the shared secret
    ciphertext, bob_secret = encaps(public_key)

    # Step 3: Alice decapsulates the shared secret
    alice_secret = decaps(private_key, ciphertext)

    return alice_secret, bob_secret


if __name__ == "__main__":

    alice_key, bob_key = generate_pqc_key()

    print("===== ML-KEM-768 =====")

    print("Alice's PQC key:", alice_key.hex())
    print("Bob's PQC key:  ", bob_key.hex())

    print("Keys match:", alice_key == bob_key)
    print("Key length:", len(alice_key) * 8, "bits")