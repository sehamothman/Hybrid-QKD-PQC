# Hybrid Key Exchange for Quantum-Safe Communications

Combining QKD and Post-Quantum Cryptography (Kyber) to establish secure cryptographic keys that neither technology can achieve alone.

- **`Based on ITU-T Technical Report XSTR.hyb-qsafe (June 2026)`**



```mermaid
flowchart TD
    QKD["QKD<br/>BB84 Simulation"]
    PQC["PQC<br/>ML-KEM-768"]
    XOR["XOR"]
    HKDF["HKDF Cascade"]
    EVAL["Comparative Evaluation<br/>Security & Performance"]

    QKD -->|256 bits| XOR
    QKD -->|256 bits| HKDF
    PQC -->|256 bits| XOR
    PQC -->|256 bits| HKDF

    XOR --> EVAL
    HKDF --> EVAL

    classDef qkd fill:#D5E8DF,stroke:#729E89,color:#203D30;
    classDef pqc fill:#F3DCD5,stroke:#C38F80,color:#59382F;
    classDef combiner fill:#E5DFF2,stroke:#A495C1,color:#403354;
    classDef evaluation fill:#DCE8F3,stroke:#829FBA,color:#29435B;

    class QKD qkd;
    class PQC pqc;
    class XOR,HKDF combiner;
    class EVAL evaluation;
```


## Contents

- **`Experiments/`** Practical implementations and experimental findings related to qkd and pqc.
- **`Interactive (QKD+PQC)/`**  Live Interactive Hybrid Key Exchange Demo.
- **`Mindmaps and Notes/`** Visual mind maps and summaries.

## Current Status

| | Topic | Status |
|---|---|---|
| 1 | Experiment 1 : Hybrid Key Combiner Comparison | ✅ Completed|
| 2 | Experiment 2 : Extended Hybrid Key Combiner Comparison | ✅ Completed|
| 3 | Live Interactive Hybrid Key Exchange Demo | 🟢 In progress|

---
### 🔬 Experiment 1: Hybrid Key Combiner Comparison

> [!NOTE]
> This experiment compares two hybrid key combination methods, **XOR** and **HKDF Cascade**. Both combine a simulated BB84 key with an ML-KEM-768 shared secret to generate a single 256-bit hybrid key.
>
> The BB84 simulation includes channel noise, an intercept-resend eavesdropper, QBER estimation with an 11% abort threshold, error correction and privacy amplification.

**Two versions of the BB84 simulation**

The BB84 protocol is implemented twice, in two folders under `Experiments/Experiment1/`:

| Folder | How the qubits are simulated | Used for |
|---|---|---|
| `QKD_probability-based version/` | **Classical probabilities** in Python and NumPy. No quantum circuits are built: every measurement outcome is drawn with the probability quantum theory gives (same basis returns the bit, different basis returns a random bit). | The full experiment: combiner comparison, performance, security, channel study and the web interface. It is fast enough for thousands of sessions. |
| `QKD_qiskit_version/` | **Quantum circuits** in Qiskit, run on the Qiskit Aer simulator: X and H gates for Alice, a mid-circuit measurement for the intercept-resend attack, a depolarizing channel for noise, then an H gate and a measurement for Bob. |The same experiment with keys from real circuits: full chain, performance and security, plus validation of the probability-based model and a step-by-step BB84 walkthrough in the terminal (`bb84_interactive.py`).|
| `Basics/` | Not a BB84 simulation: short stand-alone examples of the individual key combiners. | to learn basics. |

Random basis selection, key sifting, error correction and privacy amplification are identical in both versions. Only the transmission and measurement of the qubits differs.

> [!TIP]
> To run each version, see the `howToRun_Experiment1.txt` file inside its folder.

> [!IMPORTANT]
> **QKD channel results** (2048 qubits per session, 200 sessions per setting)
> - **Full eavesdropping is always detected:** when Eve intercepts every qubit, the QBER averages 25% and every session is aborted.
> - **Light eavesdropping stays below the alarm:** under about 30% interception the 11% threshold rarely fires, and the key shrinks or is not produced at all.
> - **Noise reduces the key:** the secret bits per session fall from about 735 with no noise to about 250 at 4% noise, just under the 256 bits required.

![QKD channel results](Experiments/Experiment1/QKD_probability-based%20version/results/qkd_channel.png)

*(a) Estimated QBER against the share of qubits Eve intercepts. (b) Share of sessions that raise the QBER alarm or establish a 256-bit key. (c) Secret bits remaining after error correction against channel noise; aborted sessions count as zero.*

> [!IMPORTANT]
> **The two versions agree** (2048 qubits per session, 50 sessions per setting and version)
> - Over ten settings of eavesdropping and channel noise, the error rates of the probability-based model and the Qiskit circuits differ by at most 0.40 percentage points, which is within random variation.
> - Both follow the theoretical prediction, for example 25% errors when Eve intercepts every qubit.
> - The Qiskit version is about 40 times slower, which is why the probability-based version is used for the large experiments.

![Simulator validation](Experiments/Experiment1/QKD_qiskit_version/results/qiskit_validation.png)

*Error rate of the sifted bits for the probability-based model and the Qiskit circuits; points are means over 50 sessions, bars one standard deviation, and the dashed line is the theoretical prediction.*

> [!WARNING]
> **Limitations**
> 1. **Simulation Only:** Both BB84 versions run on a classical computer. The Qiskit version uses a circuit simulator, not quantum hardware, and no photons or optical channel are involved.
> 2. **Simplified QKD Post-Processing:** Error correction is a simplified Cascade without backtracking, and privacy amplification uses Toeplitz hashing with an asymptotic key-length estimate. Finite-key effects, photon loss and authentication of the classical channel are not modelled.
> 3. **Avalanche Effect:** The observed results reflect the mathematical properties of XOR and HKDF. They do not constitute proof of cryptographic security.
> 4. **Key Compromise:** The experiment uses a single random guess to demonstrate key compromise behavior rather than conducting a comprehensive security analysis.
> 5. **Memory Measurement:** Measurements capture Python-tracked allocations only, excluding native memory allocations made by OpenSSL during HKDF operations.

### 🧪 Experiment 2: Extended Hybrid Key Combiner Comparison

> [!NOTE]
> This experiment extends Experiment 1 from two combiners to eight: **XOR**, **XOR + HKDF**, **SHA-256 Concat**, **SHA3-256 Concat**, **HMAC-SHA256**, **KMAC256**, **HKDF Concat** and **HKDF Cascade**. Each takes two 256-bit keys and returns one 256-bit hybrid key.

> [!TIP]
> To run this experiment, see `howToRun_Experiment2.txt`.

> [!IMPORTANT]
> **Security results**
> - **Avalanche:** flipping one input bit changes 0.39% of the XOR key (one bit) and 49.9 to 50.1% of the key for the seven hash-based combiners.
> - **Partial leakage:** an attacker who knows the PQC key and half of the QKD key bits predicts 75% of the XOR hybrid key, and 50% (no information) for the hash-based combiners.
> - **Structure:** XOR and XOR + HKDF return one fixed key when both inputs are equal, and the same key when the inputs are swapped. The other six combiners do neither.

![Combiner security results](/Experiments/Exteriment2/results/security.png)

*(a) Share of hybrid key bits changed after one bit of the QKD or PQC key is flipped; points are means over 5000 key pairs, bars one standard deviation. (b) Share of hybrid key bits an attacker predicts when the PQC key and part of the QKD key are known; 1000 key pairs per level.*

![Combiner performance](/Experiments/Exteriment2/results/performance.png)

> [!WARNING]
> **Limitations**
> 1. **Statistical Evidence:** The tests show how the combiners behave on random inputs. They do not constitute proof of cryptographic security.
> 2. **Simple Attacker Model:** The attacker knows bits at random positions and makes a single random guess for the rest. Adaptive and brute-force attacks are not modelled.
> 3. **Ideal Inputs:** The combiners receive independent, uniformly random 32-byte keys rather than the outputs of the BB84 simulation and ML-KEM-768.
> 4. **No Context Binding:** None of the combiners include the ML-KEM ciphertext, public key or a session identifier, as standardized hybrid key derivation does.
> 5. **Performance Measurement:** Timings include Python interpreter overhead, and memory covers Python-tracked allocations only.

### 📡 Interactive (QKD+PQC): Live Interactive Hybrid Key Exchange Demo

> [!NOTE]
> A live web demo in which the audience takes part in a hybrid key exchange from their phones.

| Step | What happens |
|:---:|---|
| 1️ | Participants scan a QR code and are paired automatically: the first to join becomes **Alice** (sender), the second becomes **Bob** (receiver). |
| 2️ | Alice types a secret message. The server runs a simulated BB84 exchange and an ML-KEM-768 key encapsulation. |
| 3️ | Both keys are combined with HKDF-SHA256 into a 256-bit session key, and the message is encrypted with AES-256-GCM. |
| 4️ | Bob's phone shows the decrypted message. The projected screen shows the QBER, Kyber ciphertext size, key fingerprint and ciphertext, but never the message. |

> [!CAUTION]
> **Play Eve:** either participant can launch an intercept-resend attack on the quantum channel. The QBER rises to about 25%, the attack is detected, the key is discarded and a fresh exchange is run.

> [!TIP]
>1. To run this experiment, see `howToRun_Interactiveversion.txt`.

>2. Open `http://localhost:5000/screen` for the projected screen and `https://pursuit-outshine-clover.ngrok-free.dev/` for participants. For phones on another network, expose port 5000 with a tunnel such as `ngrok http 5000`.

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


## Final Key Findings: 
- 1-
- 2-
- 3- 
- 4-
- 5-