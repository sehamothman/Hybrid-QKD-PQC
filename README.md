# Hybrid Key Exchange for Quantum-Safe Communications

Combining QKD and Post-Quantum Cryptography (Kyber) to establish secure cryptographic keys that neither technology can achieve alone.

- **`Based on ITU-T Technical Report XSTR.hyb-qsafe (June 2026)`**


![Project Plan](/Mindmaps%20and%20Notes/hybrid-qkd-pqc.ProjectPlan.png)

## Contents

- **`Experiments/`** Practical implementations and experimental findings related to qkd and pqc.
- **`Mindmaps and Notes/`** Visual mind maps and summaries.

## Current Status:


![Experiment 1](https://img.shields.io/badge/Experiment_1-Complete-2ea44f?style=for-the-badge)
![Experiment 2](https://img.shields.io/badge/Experiment_2-Live_Demo-8957e5?style=for-the-badge)

![BB84](https://img.shields.io/badge/QKD-BB84_(simulated)-1f6feb)
![ML-KEM-768](https://img.shields.io/badge/PQC-ML--KEM--768-d29922)
![Python](https://img.shields.io/badge/Python-3.10+-3776ab?logo=python&logoColor=white)

---

### 🔬 Experiment 1: Hybrid Key Combiner Comparison

> [!NOTE]
> This experiment compares two hybrid key combination methods, **XOR** and **HKDF Cascade**. Both combine a simulated BB84 key with an ML-KEM-768 shared secret to generate a single 256-bit hybrid key.

> [!TIP]
> To run this experiment, see `howToRun_Experiment1.txt`.

> [!WARNING]
> **Limitations**
> 1. **Ideal QKD Simulation:** Channel noise and eavesdropping are not simulated. Consequently, the Quantum Bit Error Rate (QBER) remains 0%. Error correction and privacy amplification are not implemented.
> 2. **Avalanche Effect:** The observed results reflect the mathematical properties of XOR and HKDF. They do not constitute proof of cryptographic security.
> 3. **Key Compromise:** The experiment uses a single random guess to demonstrate key compromise behavior rather than conducting a comprehensive security analysis.
> 4. **Memory Measurement:** Measurements capture Python-tracked allocations only, excluding native memory allocations made by OpenSSL during HKDF operations.

---

### 📡 Experiment 2: Live Interactive Hybrid Key Exchange Demo

> [!NOTE]
> A live web demo in which the audience takes part in a hybrid key exchange from their phones.

| Step | What happens |
|:---:|---|
| 1️⃣ | Participants scan a QR code and are paired automatically: the first to join becomes **Alice** (sender), the second becomes **Bob** (receiver). |
| 2️⃣ | Alice types a secret message. The server runs a simulated BB84 exchange and an ML-KEM-768 key encapsulation. |
| 3️⃣ | Both keys are combined with HKDF-SHA256 into a 256-bit session key, and the message is encrypted with AES-256-GCM. |
| 4️⃣ | Bob's phone shows the decrypted message. The projected screen shows the QBER, Kyber ciphertext size, key fingerprint and ciphertext, but never the message. |

> [!CAUTION]
> **Play Eve:** either participant can launch an intercept-resend attack on the quantum channel. The QBER rises to about 25%, the attack is detected, the key is discarded and a fresh exchange is run.

> [!TIP]
> **How to run**
> ```
> cd Experiments/Experiment2/hybrid_demo
> pip install -r requirements.txt
> python app.py
> ```
> Open `http://localhost:5000/screen` for the projected screen and `http://localhost:5000/` for participants. For phones on another network, expose port 5000 with a tunnel such as `ngrok http 5000`.

<details>
<summary><b>📁 Files</b></summary>

| File | Purpose |
|---|---|
| `hybrid.py` | BB84 simulation, ML-KEM-768, key combiner and encryption |
| `app.py` | Flask-SocketIO server (pairing, roles, live updates) |
| `templates/phone.html` | Participant page |
| `templates/screen.html` | Projected screen with the QR code |

</details>

> [!WARNING]
> **Limitations**
> 1. **Simulated QKD:** BB84 is modelled in software on an ideal channel with no noise or photon loss, so the QBER is 0% unless Eve is active. Error correction is not implemented, and privacy amplification is a single SHA-256 hash.
> 2. **Single Attack Model:** Eve performs a full intercept-resend attack only. Partial interception and attacks on the ML-KEM side are not modelled.
> 3. **No Authentication:** The BB84 classical channel and the ML-KEM public key are not authenticated, so a man-in-the-middle attack is not prevented.
> 4. **Not End-to-End:** The server performs both Alice's and Bob's computations and therefore sees all keys and messages. The phones act only as an interface.
> 5. **Demonstration-Grade Implementation:** The demo uses the educational `kyber-py` library and the Flask development server, keeps all sessions in memory and was not tested with a large audience.