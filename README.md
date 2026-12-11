# Hybrid Key Exchange for Quantum-Safe Communications

Combining QKD and Post-Quantum Cryptography (Kyber) to establish secure cryptographic keys that neither technology can achieve alone.

- **`Based on ITU-T Technical Report XSTR.hyb-qsafe (June 2026)`**


![Project Plan](/Mindmaps%20and%20Notes/hybrid-qkd-pqc.ProjectPlan.png)

## Contents

- **`Experiments/`** Practical implementations and experimental findings related to qkd and pqc.
- **`Mindmaps and Notes/`** Visual mind maps and summaries.

## Current Status:
- **Experiment 1:  compares two hybrid key combiners, XOR and HKDF Cascade, that merge a simulated BB84 (QKD) key with an ML-KEM-768 (PQC) key into a single 256-bit key, evaluating their execution time, memory usage, avalanche effect, and behavior under key compromise.**


-- Limitations of Experiment 1 : --

1- There is no channel noise and no eavesdropper, so the QBER is always 0%. Error correction and privacy amplification are not implemented.

2- The avalanche results follow from the design (XOR is linear, HKDF is hash-based) and are not proof of cryptographic security.

3- The key-compromise test uses a single random guess, so it is a demonstration, not a security analysis.

4-Memory measurements cover Python-tracked allocations only, not memory used natively by OpenSSL inside HKDF.



- **Experiment 2:**
