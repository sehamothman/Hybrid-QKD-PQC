# Hybrid Key Exchange for Quantum-Safe Communications

Combining QKD and Post-Quantum Cryptography (Kyber) to establish secure cryptographic keys that neither technology can achieve alone.

- **`Based on ITU-T Technical Report XSTR.hyb-qsafe (June 2026)`**


![Project Plan](/Mindmaps%20and%20Notes/hybrid-qkd-pqc.ProjectPlan.png)

## Contents

- **`Experiments/`** Practical implementations and experimental findings related to qkd and pqc.
- **`Mindmaps and Notes/`** Visual mind maps and summaries.

## Current Status:
### Experiment1:Hybrid Key Combiner Comparison (To run experiment 1 check howToRun_Experiment1.txt)

This experiment compares two hybrid key combination methods:
- XOR
- HKDF Cascade

Both methods combine a simulated BB84 key with an ML-KEM-768 shared secret to generate a single 256-bit hybrid key.


#### Limitations

1. **Ideal QKD Simulation:** Channel noise and eavesdropping are not simulated. Consequently, the Quantum Bit Error Rate (QBER) remains 0%. Error correction and privacy amplification are not implemented.

2. **Avalanche Effect:** The observed results reflect the mathematical properties of XOR and HKDF. They do not constitute proof of cryptographic security.

3. **Key Compromise:** The experiment uses a single random guess to demonstrate key compromise behavior rather than conducting a comprehensive security analysis.

4. **Memory Measurement:** Measurements capture Python-tracked allocations only, excluding native memory allocations made by OpenSSL during HKDF operations.

### Experiment 2: Upcoming ().