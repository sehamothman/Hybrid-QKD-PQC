# Hybrid Key Exchange for Quantum-Safe Communications

An experimental comparison of hybrid key exchange methods combining simulated Quantum Key Distribution (BB84) and Post-Quantum Cryptography (ML-KEM-768) to derive 256-bit hybrid keys. The project also evaluates BB84 measurement disturbance on real IBM quantum hardware under normal operation and controlled intercept-resend eavesdropping.

**Based on ITU-T Technical Report XSTR.hyb-qsafe (June 2026).**

## 1. Post-Quantum Cryptography (PQC): ML-KEM-768

ML-KEM establishes a shared secret using classical computation and lattice-based cryptography. The shared secret is never transmitted directly.

```mermaid
sequenceDiagram
    participant A as Alice
    participant B as Bob
    Note over A: 1. Key generation
    A->>A: Generate public key (pk) and private key (sk)
    Note over A: Keep private key secret
    A->>B: 2. Send public key (pk)
    Note over B: 3. Encapsulation
    B->>B: Encapsulate using pk and randomness
    Note over B: Outputs: ciphertext (ct) and 256-bit secret
    B->>A: 4. Send ciphertext (ct)
    Note over A: 5. Decapsulation
    A->>A: Recover shared secret using sk and ct
    Note over A,B: Alice and Bob hold the same 256-bit PQC secret
```

**How the secret is created.** ML-KEM is built on the *learning with errors* problem: a set of linear equations is easy to solve, but becomes extremely hard once a little random noise is added to each one. Alice's private key is a short secret vector `s`, and her public key is `t = A·s + noise`. Bob hides a random 32-byte value inside a ciphertext using the public key and fresh noise. Alice removes the noise with `s` and recovers the same value, and both sides hash it into the 256-bit secret. Nobody chooses this key: it is the output of the calculation.

In ML-KEM-768 the public key is 1184 bytes, the private key 2400 bytes and the ciphertext 1088 bytes.

## 2. Quantum Key Distribution (QKD): BB84

BB84 establishes a shared key through quantum state preparation, measurement and classical post-processing. Experiment 1 simulates the quantum channel on a classical computer; Experiment 3 emulates BB84 state preparation and measurement on real IBM quantum hardware.

### Quantum state preparation

| Basis | Bit 0 | Bit 1 |
|---|---|---|
| Z (computational, shown as `+`) | `\|0>` — no gate | `\|1>` — X gate |
| X (Hadamard, shown as `x`) | `\|+>` — H gate | `\|->` — X then H |

The X gate flips the computational basis state. The Hadamard (H) gate transforms between the Z and X bases.

**Why 2048 qubits for a 256-bit key.** Most of the transmitted bits are used up along the way, so Alice sends far more qubits than the key length:

`2048 qubits sent → about 1000 after sifting → about 750 after the eavesdropping check → 256-bit key`

The final key is the output of privacy amplification, not a part of the bits Alice chose.


### BB84 protocol flow

```mermaid
sequenceDiagram
    participant A as Alice
    participant B as Bob

    A->>A: 1. Generate random bits and bases (Z or X)
    A->>A: 2. Prepare quantum states using X and H gates

    Note over A: Z basis - states |0> and |1>
    Note over A: X basis - states |+> and |->

    A->>B: 3. Transmit qubits through simulated quantum channel

    B->>B: 4. Choose random measurement bases
    Note over B: Z basis - measure directly
    Note over B: X basis - apply H gate then measure

    A->>B: 5. Announce preparation bases
    B->>A: Announce measurement bases

    Note over A,B: 6. Key sifting
    Note over A,B: Keep matching bases and discard mismatched bases

    A->>B: 7. Reveal sample bits
    B->>A: Compare sample values

    Note over A,B: QBER = disagreements / compared bits
    Note over A,B: Discard revealed sample bits

    alt QBER exceeds 11% threshold
        Note over A,B: Abort key exchange
    else QBER is acceptable
        A->>B: 8. Exchange error correction information
        B->>A: Reconcile remaining bits

        Note over A,B: 9. Privacy amplification
        Note over A,B: Compress key using Toeplitz hashing

        alt Sufficient estimated secret bits
            Note over A,B: Final 256-bit QKD key
        else Insufficient secret bits
            Note over A,B: No 256-bit key produced
        end
    end
```

The classical channel is public and must be authenticated in a real BB84 deployment. Authentication is not modelled in this project. The flow above describes Experiment 1 and its terminal walkthroughs, while the live web demo (section 9) uses simplified post-processing.


## 3. Hybrid QKD + PQC Architecture

After sections 1 and 2, Alice and Bob each hold two independent 256-bit keys: one from BB84 and one from ML-KEM-768. A hybrid key is derived from both with the goal of retaining secrecy if one component remains secure. This property depends on the combiner, input assumptions and threat model; the experiments do not prove it. Each party combines its own QKD key and ML-KEM shared secret using the same combiner. XOR and HKDF Cascade are alternative methods, not sequential operations.

```mermaid
flowchart TD
    QKD["BB84 simulation<br/>256-bit QKD key"]
    PQC["ML-KEM-768<br/>256-bit PQC secret"]
    XOR["XOR combiner"]
    HKDF["HKDF Cascade"]
    K1["256-bit hybrid key"]
    K2["256-bit hybrid key"]
    EVAL["Comparative evaluation<br/>Security and performance"]
    QKD --> XOR
    PQC --> XOR
    QKD --> HKDF
    PQC --> HKDF
    XOR --> K1 --> EVAL
    HKDF --> K2 --> EVAL
    classDef qkd fill:#D5E8DF,stroke:#729E89,color:#203D30;
    classDef pqc fill:#F3DCD5,stroke:#C38F80,color:#59382F;
    classDef combiner fill:#E5DFF2,stroke:#A495C1,color:#403354;
    classDef evaluation fill:#DCE8F3,stroke:#829FBA,color:#29435B;
    class QKD qkd;
    class PQC pqc;
    class XOR,HKDF,K1,K2 combiner;
    class EVAL evaluation;
```

### The two combiners

| | XOR | HKDF Cascade |
|---|---|---|
| Operation | `K = K_QKD ⊕ K_PQC`, bit by bit | Two runs of HKDF-SHA256, one after the other |
| How the keys are mixed | Each output bit depends on one bit of each input | Every output bit depends on all bits of both inputs, through a hash |
| Needs both keys to rebuild | Yes | Yes |
| Hides the structure of the inputs | No | Yes |

**HKDF** stands for *HMAC-based Key Derivation Function* (RFC 5869). It turns secret input material into a uniform key in two steps: *extract* mixes the input with a salt into one fixed-size value, and *expand* stretches that value into the output key, labelled with an `info` string.

In the cascade, the QKD key goes through HKDF first, and its output becomes the salt for a second HKDF run on the PQC secret:

```mermaid
flowchart LR
    Q["256-bit QKD key"] --> S1["Stage 1<br/>HKDF-SHA256"]
    S1 -->|"intermediate key, used as salt"| S2["Stage 2<br/>HKDF-SHA256"]
    P["256-bit PQC secret"] --> S2
    S2 --> K["256-bit hybrid key"]
    classDef qkd fill:#D5E8DF,stroke:#729E89,color:#203D30;
    classDef pqc fill:#F3DCD5,stroke:#C38F80,color:#59382F;
    classDef combiner fill:#E5DFF2,stroke:#A495C1,color:#403354;
    class Q qkd;
    class P pqc;
    class S1,S2,K combiner;
```

Both combiners are implemented in `combiner.py`, in both versions of Experiment 1.

The two combiners are compared in Experiment 1 (section 6), where the security and performance results are shown, and the comparison is extended to eight combiners in Experiment 2 (section 7).

## 4. Repository Structure

- **`Experiments/`** Practical implementations and experimental findings related to qkd and pqc.
  - **`Experiment1/QKD_probability-based version/`** Experiment 1 with BB84 simulated by classical probabilities.
  - **`Experiment1/QKD_qiskit_version/`** Experiment 1 with BB84 as Qiskit circuits, the terminal walkthroughs and the `comparative_evaluation/` graphs.
  - **`Experiment1/Basics/`** Stand-alone examples of the individual combiners.
  - **`Exteriment2/`** Experiment 2, the comparison of eight combiners.
  - **`Experiment3/`** BB84 hardware emulation on IBM Kingston, with and without Eve, and JSON measurement results.
- **`Interactive (QKD+PQC)/`**  Live Interactive Hybrid Key Exchange Demo.
- **`Mindmaps and Notes/`** Visual mind maps and summaries.

## 5. Current Status

| | Topic | Status |
|---|---|---|
| 1 | Experiment 1 : Hybrid Key Combiner Comparison | ✅ Completed|
| 2 | Experiment 2 : Extended Hybrid Key Combiner Comparison | ✅ Completed|
| 3 | Experiment 3 : BB84 Evaluation on Real Quantum Hardware | ✅ Initial experiments completed |
| 4 | Live Interactive Hybrid Key Exchange Demo | 🟢 In progress |

---
## 6. 🔬 Experiment 1: Hybrid Key Combiner Comparison

> [!NOTE]
> This experiment compares two hybrid key combination methods, **XOR** and **HKDF Cascade**. Both combine a simulated BB84 key with an ML-KEM-768 shared secret to generate a single 256-bit hybrid key.
>
> The BB84 simulation includes channel noise, an intercept-resend eavesdropper, QBER estimation with an 11% abort threshold, error correction and privacy amplification.

**Two versions of the BB84 simulation**

The BB84 protocol is implemented twice, in two folders under `Experiments/Experiment1/`:

| Folder | How the qubits are simulated | Used for |
|---|---|---|
| `QKD_probability-based version/` | **Classical probabilities** in Python and NumPy. No quantum circuits are built: every measurement outcome is drawn with the probability quantum theory gives (same basis returns the bit, different basis returns a random bit). | The full experiment: combiner comparison, performance, security, channel study and the web interface. It is fast enough for thousands of sessions. |
| `QKD_qiskit_version/` | **Quantum circuits** in Qiskit, run on the Qiskit Aer simulator: X and H gates for Alice, a mid-circuit measurement for the intercept-resend attack, a depolarizing channel for noise, then an H gate and a measurement for Bob. | The same experiment with keys from simulated quantum circuits: full chain, performance and security, plus validation of the probability-based model, a step-by-step BB84 walkthrough (`bb84_interactive.py`) and a walkthrough of the whole hybrid exchange with graphs (`hybrid_interactive.py`). |
| `Basics/` | Not a BB84 simulation: short stand-alone examples of the individual key combiners. | to learn basics. |

Random basis selection, key sifting, error correction and privacy amplification are identical in both versions. Only the transmission and measurement of the qubits differs.

The two versions also differ in what the combiners are tested on. In the probability-based version, the performance and security tests feed the combiners random 32-byte keys. In the Qiskit version, every test first runs a BB84 session and an ML-KEM-768 exchange and combines those two keys.

**Terminal walkthroughs (Qiskit version).** In `bb84_interactive.py` and `hybrid_interactive.py`, pressing Enter generates random bits and bases. Typing a file name such as `alice_bits.txt` reads them from a text file of at least 2048 values (`0`/`1` for bits, `+`/`x` for bases). `python bb84_interactive.py --make-files` creates example files. If Qiskit cannot be loaded, the walkthroughs fall back to the probability simulation.

> [!TIP]
> To run each version, see the `howToRun_Experiment1.txt` file inside its folder.

> [!IMPORTANT]
> **QKD channel results** (2048 qubits per session, 200 sessions per setting)
> - **Full interception was detected in every tested session:** when Eve intercepts every qubit, the QBER averages 25% and every session is aborted.
> - **Light eavesdropping often stays below the alarm:** under about 30% interception the 11% threshold rarely fires, and the key shrinks or is not produced at all.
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

> [!IMPORTANT]
> **Combiner comparison with Qiskit keys** (200 key pairs from Qiskit BB84 and ML-KEM-768)
> - **Avalanche:** one flipped input bit changes 0.39% of the XOR key and 50.0% of the HKDF Cascade key, the same as with random input keys.
> - **Key compromise:** knowing one key and guessing the other recovered the hybrid key in 0 of 10,000 attempts, for both combiners.
> - **Cost:** a combiner call takes microseconds, while generating the QKD key takes at least tens of milliseconds, so the choice of combiner has almost no effect on the total time.

### Interactive walkthrough of the whole exchange

`Experiments/Experiment1/QKD_qiskit_version/hybrid_interactive.py` walks through the complete architecture of section 3 in the terminal:

| Part | What it shows |
|:---:|---|
| 1 | **QKD:** a full BB84 session of 2048 qubits, ending with a 256-bit key. Bits and bases are random, or read from a text file. Eve can be switched on. |
| 2 | **PQC:** ML-KEM-768 key generation, encapsulation and decapsulation. |
| 3 | **Combining:** the XOR hybrid key and the two stages of HKDF Cascade. |
| 4 | **Comparing:** one flipped input bit, a partly known key, and the speed of each combiner, followed by a summary table. |
| 5 | **Graphs:** the comparison is saved as three graphs in `comparative_evaluation/`. |

### Comparative evaluation of XOR and HKDF Cascade (one walkthrough session)

This is the last box of the architecture diagram, "Comparative evaluation: security and performance". The graphs below come from one run of the walkthrough and are measured on the QKD and PQC keys of that session.

![Avalanche effect](Experiments/Experiment1/QKD_qiskit_version/comparative_evaluation/1_security_avalanche.png)

*Every bit of the QKD key and of the PQC key is flipped in turn (512 flips per combiner). XOR changes exactly 1 output bit; HKDF Cascade changes 127.5 of 256 bits on average (49.8%). The error bar is one standard deviation.*

![Partial key leakage](Experiments/Experiment1/QKD_qiskit_version/comparative_evaluation/2_security_leakage.png)

*The attacker knows the PQC secret and the first bits of the QKD key, and guesses the rest (300 guesses per level). With 128 bits known, 75.0% of the XOR hybrid key is predicted, against 49.8% for HKDF Cascade, which is the level of pure guessing.*

![Time per call](Experiments/Experiment1/QKD_qiskit_version/comparative_evaluation/3_performance_time.png)

*Median time per call over 7 batches of 2000 calls: 5.8 microseconds for XOR and 19.1 microseconds for HKDF Cascade on the laptop used. The values depend on the machine.*

| | XOR | HKDF Cascade |
|---|---|---|
| Hybrid key length | 256 bits | 256 bits |
| Bits changed by one flipped input bit | 1 of 256 | 127.5 of 256 |
| Hybrid key bits predicted with 128 QKD bits known | 75.0% | 49.8% |
| Time per call | 5.8 µs | 19.1 µs |

XOR is faster, but HKDF Cascade hides the structure of its inputs at a cost of a few microseconds. These are measurements on a single session and are not a proof of security. The repeated measurements are in the result boxes above and in Experiment 2.

> [!WARNING]
> **Limitations**
> 1. **Simulation Only (Experiment 1):** Both BB84 versions run on a classical computer. The Qiskit version uses a circuit simulator, not quantum hardware, and no photons or optical channel are involved.
> 2. **Simplified QKD Post-Processing:** Error correction is a simplified Cascade without backtracking, and privacy amplification uses Toeplitz hashing with an asymptotic key-length estimate. Finite-key effects, photon loss and authentication of the classical channel are not modelled.
> 3. **Avalanche Effect:** The observed results reflect the mathematical properties of XOR and HKDF. They do not constitute proof of cryptographic security.
> 4. **Key Compromise:** The probability-based version uses a single random guess, and the Qiskit version 10,000 random guesses, to demonstrate key compromise behavior. Neither is a comprehensive security analysis.
> 5. **Memory Measurement:** Measurements capture Python-tracked allocations only, excluding native memory allocations made by OpenSSL during HKDF operations.

## 7. 🧪 Experiment 2: Extended Hybrid Key Combiner Comparison

> [!NOTE]
> This experiment extends Experiment 1 from two combiners to eight: **XOR**, **XOR + HKDF**, **SHA-256 Concat**, **SHA3-256 Concat**, **HMAC-SHA256**, **KMAC256**, **HKDF Concat** and **HKDF Cascade**. Each takes two 256-bit keys and returns one 256-bit hybrid key.

> [!TIP]
> To run this experiment, see `howToRun_Experiment2.txt`.

> [!IMPORTANT]
> **Security results**
> - **Avalanche:** flipping one input bit changes 0.39% of the XOR key (one bit) and 49.9 to 50.1% of the key for the seven hash-based combiners.
> - **Partial leakage:** an attacker who knows the PQC key and half of the QKD key bits predicts 75% of the XOR hybrid key, and approximately 50% in this guessing experiment for the hash-based combiners.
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

## 8. ⚛️ Experiment 3: BB84 Evaluation on Real Quantum Hardware

> [!NOTE]
> This experiment extends the simulation-based BB84 evaluation to **IBM Kingston (`ibm_kingston`)**, a 156-qubit superconducting quantum processor, using Qiskit and Qiskit IBM Runtime. It compares normal operation with a controlled full intercept-resend attack. The experiment evaluates the quantum preparation and measurement stages, not the complete hybrid key exchange.

### Experimental workflow

```mermaid
flowchart TD
    A[Generate Alice bits and bases] --> B[Prepare states using X and H gates]
    B --> C{Eve enabled?}
    C -->|No| F[Bob measures in his selected basis]
    C -->|Yes| D[Eve selects a random basis and measures]
    D --> E[Restore post-measurement state in Eve basis]
    E --> F
    F --> G[Keep matching Alice and Bob bases]
    G --> H[Calculate QBER and bit agreement]
    H --> I[Save measurements to JSON]
```

Alice prepares each state using X and H gates. Bob independently selects a Z or X measurement basis. In the eavesdropping scenario, Eve performs a mid-circuit measurement in a randomly selected basis, and the post-measurement state is restored to that basis before Bob measures it. All operations are executed on the same quantum processor.

### Experimental configuration

| Parameter | Value |
|---|---|
| Backend | `ibm_kingston` |
| Quantum states per scenario | 256 |
| Qubits per circuit | 1 |
| Shots per circuit | 1 |
| Random seed | 42 |
| Transpiler optimization level | 1 |
| Interception rates tested | 0% and 100% |
| Software | Qiskit 2.6.3, Qiskit IBM Runtime 0.53.0 |

The same Alice bits and Alice–Bob basis selections are used in both scenarios. QBER is calculated as the number of incorrect sifted bits divided by the total number of sifted bits.

### Hardware results

| Metric | Without Eve | With Eve |
|---|---:|---:|
| Prepared states | 256 | 256 |
| Sifted bits | 122 | 122 |
| Sifting rate | 47.66% | 47.66% |
| Correct sifted bits | 121 | 88 |
| Incorrect sifted bits | 1 | 34 |
| Ideal theoretical QBER | 0% | 25% |
| **Measured QBER** | **0.82%** | **27.87%** |
| Alice–Bob bit agreement | 99.18% | 72.13% |
| Alice–Eve sifted bit agreement | N/A | 70.49% |
| 95% Wilson interval for QBER | 0.14–4.50% | 20.68–36.41% |



> [!IMPORTANT]
> **Key finding:** Full intercept-resend emulation increased the measured QBER from 0.82% to 27.87%, an increase of 27.05 percentage points. The theoretical 25% QBER lies within the approximate 95% Wilson confidence interval of the hardware result, assuming independent binomial observations.

### Effect of Eve's basis selection

The following breakdown uses only the 122 sifted bits in the eavesdropping experiment.

| Eve's basis relative to Alice | Sifted bits | Alice–Bob errors | Measured QBER | Ideal conditional QBER |
|---|---:|---:|---:|---:|
| Matching | 56 | 2 | 3.57% | 0% |
| Different | 66 | 32 | 48.48% | 50% |

When Eve selects the wrong basis, the measured error rate approaches the theoretical 50%. With uniformly random Eve bases and full interception, the ideal overall QBER is 0.5 × 0.5 = 25%.

### Files and execution

| File | Purpose |
|---|---|
| `setup_ibm.py` | Verify and save IBM Quantum credentials locally |
| `first_quantum_circuit.py` | Initial Hadamard and measurement hardware test |
| `bb84_hardware.py` | BB84 baseline without Eve |
| `bb84_eavesdropping.py` | BB84 with full intercept-resend emulation |
| `bb84_hardware_results.json` | Baseline measurement data |
| `bb84_eavesdropping_results.json` | Eavesdropping measurement data |

From the repository root, using Windows PowerShell and Python 3.13:

```powershell
cd Experiments/Experiment3
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install qiskit==2.6.3 qiskit-ibm-runtime==0.53.0 numpy
python setup_ibm.py
python bb84_hardware.py
python bb84_eavesdropping.py
```

An IBM Quantum account, valid API key and access to the selected backend are required. Enter credentials only in the local terminal when prompted. Do not commit API keys or local credentials to GitHub. Hardware jobs may queue and consume the account's quantum runtime allowance.

### Hardware job records

| Scenario | IBM job ID | Date (UTC) |
|---|---|---|
| Without Eve | `dcklq11kg2os73emisrg` | 2026-12-21 |
| With Eve | `dcklt2kf4m3s73cgdrk0` | 2026-12-21 |

> [!WARNING]
> **Limitations**
> 1. **Hardware emulation:** Alice, Eve and Bob are represented within circuits on the same superconducting processor. No physical optical QKD link or remote quantum transmission is implemented.
> 2. **Preliminary sample:** One hardware run per scenario and 122 sifted bits per run limit statistical precision. The confidence intervals do not account for correlated hardware errors or calibration drift.
> 3. **Hardware noise:** Mid-circuit measurement and additional gates can introduce errors; the difference between scenarios cannot be attributed exclusively to ideal measurement disturbance.
> 4. **No secret key generation:** Fixed-seed inputs and recorded measurement bits are for reproducibility. Authentication, error correction, privacy amplification and integration with ML-KEM are not implemented in Experiment 3.
> 5. **Scope:** Partial interception rates, repeated hardware trials and full hybrid hardware integration remain future work. These measurements are not a proof of cryptographic security.

## 9. 📡 Interactive (QKD+PQC): Live Interactive Hybrid Key Exchange Demo

> [!NOTE]
> A live web demo in which the audience takes part in a hybrid key exchange from their phones.

| Step | What happens |
|:---:|---|
| 1️ | Participants scan a QR code and are paired automatically: the first to join becomes **Alice** (sender), the second becomes **Bob** (receiver). |
| 2️ | Alice types a secret message. The server runs a simulated BB84 exchange and an ML-KEM-768 key encapsulation. |
| 3️ | Both keys are combined with HKDF-SHA256 into a 256-bit session key, and the message is encrypted with AES-256-GCM. |
| 4️ | Bob's phone shows the decrypted message. Both phones show their own QKD key, PQC key and hybrid key, which are identical on the two sides. The projected screen shows the QBER, Kyber ciphertext size, a short fingerprint of each key and the ciphertext, but never the message or a full key. |

> [!CAUTION]
> **Play Eve:** either participant can launch an intercept-resend attack on the quantum channel. The QBER rises to about 25%, the attack is detected, the key is discarded and a fresh exchange is run.

> [!TIP]
>1. To run this experiment, see `howToRun_Interactiveversion.txt`.

>2. Open `http://localhost:5000/screen` for the projected screen and `https://pursuit-outshine-clover.ngrok-free.dev/` for participants. For phones on another network, expose port 5000 with a tunnel such as `ngrok http 5000`; the QR code on the screen then points to the tunnel address automatically.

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


## 10. Final Key Findings

1. Full intercept-resend attacks produced approximately 25% QBER and triggered an abort in every tested session; partial interception was not always detected by the threshold.
2. The probability-based and Qiskit models agreed within 0.40 percentage points across the tested settings, while Qiskit was approximately 40 times slower.
3. Channel noise reduced the estimated available secret key length, sometimes preventing a 256-bit key from being produced.
4. XOR changed only one output bit when one input bit was flipped, whereas the seven hash-based combiners changed approximately half of their output bits. The result was the same with random input keys and with keys from Qiskit BB84 and ML-KEM-768.
5. In the partial-leakage experiment, hash-based combiners resisted the tested bit-guessing strategy better than XOR. These observations are empirical, not a proof of hybrid cryptographic security.
6. Both XOR and HKDF Cascade took only microseconds per call, far less than generating the keys they combine, so the stronger mixing of HKDF Cascade comes at a negligible cost in the full exchange.

7. On real IBM quantum hardware, the BB84 QBER increased from 0.82% without Eve to 27.87% under full intercept-resend emulation, consistent with the ideal 25% prediction within sampling uncertainty.
8. When Eve selected the wrong basis, the measured QBER was 48.48%, close to the ideal conditional prediction of 50%.

The project combines educational simulations, hardware-based BB84 emulation and a live demonstration. It is not a production-ready authenticated key exchange system. See the limitations under each experiment.