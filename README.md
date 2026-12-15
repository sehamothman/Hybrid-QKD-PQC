# Hybrid Key Exchange for Quantum-Safe Communications

Combining QKD and Post-Quantum Cryptography (Kyber) to establish secure cryptographic keys that neither technology can achieve alone.

- **`Based on ITU-T Technical Report XSTR.hyb-qsafe (June 2026)`**


![Project Plan](/Mindmaps%20and%20Notes/hybrid-qkd-pqc.ProjectPlan.png)

## Contents

- **`Experiments/`** Practical implementations and experimental findings related to qkd and pqc.
- **`Mindmaps and Notes/`** Visual mind maps and summaries.

## Current Status:
### Experiment 1: Hybrid Key Combiner Comparison (To run experiment 1 check howToRun_Experiment1.txt)

This experiment compares two hybrid key combination methods:
- XOR
- HKDF Cascade

Both methods combine a simulated BB84 key with an ML-KEM-768 shared secret to generate a single 256-bit hybrid key.


#### Limitations

1. **Ideal QKD Simulation:** Channel noise and eavesdropping are not simulated. Consequently, the Quantum Bit Error Rate (QBER) remains 0%. Error correction and privacy amplification are not implemented.

2. **Avalanche Effect:** The observed results reflect the mathematical properties of XOR and HKDF. They do not constitute proof of cryptographic security.

3. **Key Compromise:** The experiment uses a single random guess to demonstrate key compromise behavior rather than conducting a comprehensive security analysis.

4. **Memory Measurement:** Measurements capture Python-tracked allocations only, excluding native memory allocations made by OpenSSL during HKDF operations.

### Experiment 2: Live Interactive Hybrid Key Exchange Demo  (Ongoing)

This experiment is a live web demo in which the audience takes part in a hybrid key exchange from their phones.

- Participants scan a QR code and are paired automatically: the first to join becomes **Alice** (sender), the second becomes **Bob** (receiver).
- Alice types a secret message. For each message the server runs a simulated BB84 exchange and an ML-KEM-768 key encapsulation, combines both keys with HKDF-SHA256 into a 256-bit session key, and encrypts the message with AES-256-GCM.
- Bob's phone shows the decrypted message. The projected screen shows a live card for each pair with the QBER, the Kyber ciphertext size, a key fingerprint and the ciphertext, but never the message itself.
- Either participant can press **Play Eve** to run an intercept-resend attack on the quantum channel. The QBER rises to about 25%, the attack is detected, the key is discarded and a fresh exchange is run.

**Files (`Experiments/Experiment2/hybrid_demo`)**

- `hybrid.py`: BB84 simulation, ML-KEM-768, key combiner and encryption.
- `app.py`: Flask-SocketIO server (pairing, roles, live updates).
- `templates/phone.html`: participant page.
- `templates/screen.html`: projected screen with the QR code.

**How to run**

    cd Experiments/Experiment2/hybrid_demo
    pip install -r requirements.txt
    python app.py

Open `http://localhost:5000/screen` for the projected screen and `http://localhost:5000/` for participants. For phones on another network, expose port 5000 with a tunnel such as `ngrok http 5000`.

**Limitations**

1. **Simulated QKD:** BB84 is modelled in software on an ideal channel with no noise or photon loss, so the QBER is 0% unless Eve is active. Error correction is not implemented, and privacy amplification is a single SHA-256 hash.
2. **Single Attack Model:** Eve performs a full intercept-resend attack only. Partial interception and attacks on the ML-KEM side are not modelled.
3. **No Authentication:** The BB84 classical channel and the ML-KEM public key are not authenticated, so a man-in-the-middle attack is not prevented.
4. **Not End-to-End:** The server performs both Alice's and Bob's computations and therefore sees all keys and messages. The phones act only as an interface.
5. **Demonstration-Grade Implementation:** The demo uses the educational `kyber-py` library and the Flask development server, keeps all sessions in memory and was not tested with a large audience.