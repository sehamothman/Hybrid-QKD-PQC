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

The classical channel is public and must be authenticated in a real BB84 deployment. Authentication is not modelled in this project. The flow above describes Experiment 1 and its terminal walkthroughs, while the interactive demonstration (Experiment 4) uses simplified post-processing.


## 3. Hybrid QKD + PQC Architecture

After successful key establishment, Alice and Bob each hold two 256-bit keys: one from BB84 and one from ML-KEM-768. A hybrid key is derived from both with the goal of retaining secrecy if one component remains secure. This property depends on the combiner, input assumptions and threat model; the experiments do not prove it. Each party combines its own QKD key and ML-KEM shared secret using the same combiner. XOR and HKDF Cascade are alternative methods, not sequential operations.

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

Experiment 1 compares these two combiners; Experiment 2 extends the comparison to eight methods.

## 4. Repository Structure

- **`Experiments/`** Practical implementations and experimental findings related to qkd and pqc.
  - **`Experiment1/QKD_probability-based version/`** Experiment 1 with BB84 simulated by classical probabilities.
  - **`Experiment1/QKD_qiskit_version/`** Experiment 1 with BB84 as Qiskit circuits, the terminal walkthroughs and the `comparative_evaluation/` graphs.
  - **`Experiment1/Basics/`** Stand-alone examples of the individual combiners.
  - **`Exteriment2/`** Experiment 2, the comparison of eight combiners.
  - **`Experiment3/`** BB84 hardware emulation on IBM Kingston, including variable interception rates and measurement results.
- **`Interactive (QKD+PQC)/`**  Experiment 4: interactive hybrid key exchange demonstration.
- **`Mindmaps and Notes/`** Visual mind maps and summaries.

## 5. Experimental Evaluation

| Experiment | Objective | Implementation | Evaluation metrics | Key results | Status |
|---|---|---|---|---|---|
| **1. Hybrid key combiner comparison** | Compare XOR and HKDF Cascade using simulated BB84 and ML-KEM-768. | Python, NumPy and Qiskit Aer; 2,048 states per BB84 session. | QBER, secret key length, avalanche, partial leakage, time and memory. | The two BB84 models agreed within 0.40 percentage points across tested settings. Full interception produced about 25% QBER and triggered an abort in every tested session. XOR changed 0.39% of output bits versus about 50% for HKDF Cascade. In one walkthrough, XOR took 5.8 µs per call versus 19.1 µs for HKDF Cascade. With the PQC key and half the QKD bits known, the tested guessing strategy predicted 75.0% of XOR output bits versus 49.8% for HKDF Cascade. | Completed |
| **2. Extended combiner comparison** | Compare eight key combination methods. | XOR, XOR + HKDF, SHA-256 Concat, SHA3-256 Concat, HMAC-SHA256, KMAC256, HKDF Concat and HKDF Cascade; random 256-bit input keys. | Avalanche, partial leakage, structural properties, time and memory. | The seven hash-based methods achieved 49.9–50.1% avalanche and about 50% output-bit prediction in the leakage test. XOR and XOR + HKDF produced fixed outputs for equal inputs and unchanged outputs when inputs were swapped. | Completed |
| **3. BB84 on real quantum hardware** | Measure the effect of intercept-resend eavesdropping on BB84. | Qiskit IBM Runtime; IBM Kingston (156-qubit processor); one qubit and one shot per circuit. | QBER, sifting rate, bit agreement and alarm behavior. | Initial 256-state tests gave 0.82% QBER without Eve and 27.87% with full interception. The extended study used 1,024 states at each of eight interception rates (8,192 circuits). QBER rose from 1.00% to 27.31%; the first observed 11% threshold crossing was at 40% interception. | Initial and variable-rate tests completed |
| **4. Interactive hybrid key exchange demonstration** | Demonstrate hybrid key establishment and encrypted messaging between two participants. | Flask-SocketIO, simulated BB84, ML-KEM-768, HKDF-SHA256 and AES-256-GCM. | Key agreement, message encryption/decryption and simulated attack response. | The demo illustrates matching 256-bit session keys, encrypted messaging and rejection of a simulated full intercept-resend exchange followed by a fresh exchange. No quantitative evaluation is reported. | In progress |

Execution instructions, scripts and detailed results are available in the experiment folders. The interactive demo instructions are in `Interactive (QKD+PQC)/howToRun_Interactiveversion.txt`.

<details>
<summary>Experiment 1: Supporting figures</summary>

![QKD channel results](Experiments/Experiment1/QKD_probability-based%20version/results/qkd_channel.png)

*QKD channel behavior under interception and noise (200 sessions per setting).*

![Simulator validation](Experiments/Experiment1/QKD_qiskit_version/results/qiskit_validation.png)

*Probability-based and Qiskit simulation comparison (50 sessions per setting and version).*

![Avalanche effect](Experiments/Experiment1/QKD_qiskit_version/comparative_evaluation/1_security_avalanche.png)

*Single-session avalanche comparison (512 input-bit flips per combiner).*

![Partial key leakage](Experiments/Experiment1/QKD_qiskit_version/comparative_evaluation/2_security_leakage.png)

*Single-session partial leakage comparison (300 guesses per level).*

![Time per call](Experiments/Experiment1/QKD_qiskit_version/comparative_evaluation/3_performance_time.png)

*Single-session median execution time (seven batches of 2,000 calls).*

</details>

<details>
<summary>Experiment 2: Supporting figures</summary>

![Combiner security results](/Experiments/Exteriment2/results/security.png)

*Eight-combiner security comparison (5,000 key pairs for avalanche; 1,000 per leakage level).*

![Combiner performance](/Experiments/Exteriment2/results/performance.png)

*Eight-combiner performance comparison.*

</details>

### Experiment 3: Hardware workflow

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

## 6. Main Findings

- **Combiner trade-off:** HKDF Cascade provides stronger diffusion and better resistance to the tested partial-leakage guessing strategy than XOR, with a small additional execution cost relative to key generation.
- **Simulation agreement:** The probability-based model closely matched Qiskit Aer across the tested settings and was about 40 times faster.
- **Quantum hardware:** Measured QBER generally increased with interception, consistent with BB84 theory. Low interception rates did not always trigger the configured alarm.
- **Key availability:** Channel noise and eavesdropping reduce the estimated secret key length and can prevent the generation of a 256-bit QKD key.

## 7. Limitations and Future Work

- **Security evidence:** Avalanche and leakage tests are empirical, not formal security proofs. The attacker models are simplified, and the combiners do not bind the full session context.
- **QKD model:** Error correction and privacy amplification are simplified; finite-key security, photon loss and classical-channel authentication are not fully modelled.
- **Hardware scope:** IBM Kingston emulates Alice, Eve and Bob on the same processor, not a physical optical QKD link. Hardware noise and measurement disturbance cannot yet be separated reliably. More independent trials and simulator comparisons are needed.
- **Key generation:** Experiment 3 uses fixed-seed inputs and recorded measurements for reproducibility; it does not generate secure secret keys or integrate hardware-derived keys with ML-KEM.
- **Performance:** Timings depend on the execution environment, and memory measurements exclude native allocations.
- **Interactive demo:** The server handles both parties' keys and messages. Authentication, full QKD post-processing and large-scale testing are missing; it is not an end-to-end secure or production-ready system.

Future work will focus on simulator-to-hardware comparison, repeated hardware trials and hardware-assisted hybrid key exchange.