import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from qiskit import QuantumCircuit
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager

# 1. Configuration
N_BITS = 1024
BATCH_SIZE = 256
RANDOM_SEED = 42
BACKEND_NAME = 'ibm_kingston'
INTERCEPTION_RATES = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0]
QBER_THRESHOLD = 0.11
RESULTS_DIR = Path(__file__).resolve().parent / 'results'


def main():
    RESULTS_DIR.mkdir(exist_ok=True)
    # Separate runs to avoid overwriting previous measurements.
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run_dir = RESULTS_DIR / run_id
    run_dir.mkdir()
    rng = np.random.default_rng(RANDOM_SEED)

    # 2. Connect using saved IBM credentials
    service = QiskitRuntimeService()
    backend = service.backend(BACKEND_NAME)
    print('Connected to IBM Quantum')
    print('Backend:', backend.name)
    print('Physical qubits:', backend.num_qubits)
    print('Results directory:', run_dir)

    # 3. Shared random schedule for all interception rates
    alice_bits = rng.integers(0, 2, N_BITS)
    alice_bases = rng.integers(0, 2, N_BITS)
    bob_bases = rng.integers(0, 2, N_BITS)
    eve_bases = rng.integers(0, 2, N_BITS)
    interception_order = rng.permutation(N_BITS)
    matching_bases = alice_bases == bob_bases
    alice_sifted = alice_bits[matching_bases]
    sifted_length = len(alice_sifted)
    if not sifted_length:
        raise RuntimeError('No matching bases found.')
    print('Quantum states per setting:', N_BITS)
    print('Sifted bits:', sifted_length)

    pm = generate_preset_pass_manager(
        backend=backend, optimization_level=1, seed_transpiler=RANDOM_SEED
    )
    sampler = SamplerV2(mode=backend)
    all_results = []
    csv_fields = [
        'backend', 'job_id', 'interception_rate_percent',
        'actual_interception_rate_percent', 'transmitted_bits',
        'intercepted_bits', 'sifted_bits', 'incorrect_bits',
        'sifting_rate_percent', 'theoretical_qber_percent',
        'schedule_expected_qber_percent', 'measured_qber_percent',
        'agreement_rate_percent', 'threshold_exceeded', 'eve_agreement_percent'
    ]

    # 4. Run each interception setting
    for rate in INTERCEPTION_RATES:
        print('\n' + '=' * 50)
        print(f'Interception rate: {rate * 100:.0f}%')
        intercepted = np.zeros(N_BITS, dtype=bool)
        n_intercepted = int(round(rate * N_BITS))
        intercepted[interception_order[:n_intercepted]] = True
        circuits = []
        for i in range(N_BITS):
            qc = QuantumCircuit(1, 2)
            # Alice prepares a BB84 state.
            if alice_bits[i] == 1:
                qc.x(0)
            if alice_bases[i] == 1:
                qc.h(0)
            qc.barrier()
            # Eve emulates intercept-resend on the same qubit.
            if intercepted[i]:
                if eve_bases[i] == 1:
                    qc.h(0)
                qc.measure(0, 0)
                if eve_bases[i] == 1:
                    qc.h(0)
            qc.barrier()
            # Bob measures in his selected basis.
            if bob_bases[i] == 1:
                qc.h(0)
            qc.measure(0, 1)
            circuits.append(qc)

        print('Circuits created:', len(circuits))
        bob_bits = []
        eve_bits = []
        job_ids = []
        total_batches = (len(circuits) + BATCH_SIZE - 1) // BATCH_SIZE

        # 5. Split workload into separate jobs to avoid error 1520.
        for start in range(0, len(circuits), BATCH_SIZE):
            batch = circuits[start:start + BATCH_SIZE]
            batch_number = start // BATCH_SIZE + 1
            print(f'\nBatch {batch_number}/{total_batches}')
            print('Circuits in batch:', len(batch))
            isa_batch = pm.run(batch)
            job = sampler.run(isa_batch, shots=1)
            job_id = job.job_id()
            job_ids.append(job_id)
            print('Job ID:', job_id)
            with (run_dir / 'hardware_jobs.txt').open('a', encoding='utf-8') as f:
                f.write(f'{rate * 100:.0f}% - Batch {batch_number}: {job_id}\n')
            print('Waiting for quantum hardware...')
            batch_result = list(job.result())
            if len(batch_result) != len(batch):
                raise RuntimeError('Incomplete batch results.')
            batch_bob, batch_eve = [], []
            for offset, pub_result in enumerate(batch_result):
                counts = pub_result.data.c.get_counts()
                if sum(counts.values()) != 1 or len(counts) != 1:
                    raise RuntimeError('Expected exactly one shot per circuit.')
                measured = next(iter(counts))
                if len(measured) != 2 or any(c not in '01' for c in measured):
                    raise RuntimeError(f'Unexpected measurement format: {measured}')
                # Qiskit displays c[1] before c[0].
                batch_bob.append(int(measured[0]))
                batch_eve.append(int(measured[1]) if intercepted[start + offset] else -1)
            bob_bits.extend(batch_bob)
            eve_bits.extend(batch_eve)
            # Save completed batch measurements for recovery/inspection.
            checkpoint = {
                'job_id': job_id, 'start_index': start,
                'interception_rate_percent': rate * 100,
                'bob_bits': batch_bob, 'eve_bits': batch_eve
            }
            (run_dir / f'rate_{rate*100:.0f}_batch_{batch_number}.json').write_text(
                json.dumps(checkpoint, indent=2), encoding='utf-8'
            )
            print('Batch completed successfully.')

        if len(bob_bits) != N_BITS:
            raise RuntimeError('Incomplete measurement results.')
        bob_bits = np.array(bob_bits)
        eve_bits = np.array(eve_bits)

        # 6. Sifting and QBER
        incorrect_bits = int(np.sum(alice_sifted != bob_bits[matching_bases]))
        qber = incorrect_bits / sifted_length
        theoretical_qber = rate / 4
        wrong_eve_basis = intercepted & matching_bases & (alice_bases != eve_bases)
        schedule_expected_qber = float(0.5 * np.sum(wrong_eve_basis) / sifted_length)
        eve_mask = intercepted & matching_bases
        eve_agreement = (float(np.mean(alice_bits[eve_mask] == eve_bits[eve_mask])) * 100
                         if np.any(eve_mask) else None)
        record = {
            'backend': backend.name, 'job_id': ', '.join(job_ids), 'job_ids': job_ids,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'random_seed': RANDOM_SEED, 'batch_size': BATCH_SIZE,
            'interception_rate_percent': rate * 100,
            'actual_interception_rate_percent': n_intercepted / N_BITS * 100,
            'transmitted_bits': N_BITS, 'intercepted_bits': n_intercepted,
            'sifted_bits': sifted_length, 'incorrect_bits': incorrect_bits,
            'sifting_rate_percent': sifted_length / N_BITS * 100,
            'theoretical_qber_percent': theoretical_qber * 100,
            'schedule_expected_qber_percent': schedule_expected_qber * 100,
            'measured_qber_percent': qber * 100,
            'agreement_rate_percent': (1 - qber) * 100,
            'threshold_exceeded': qber > QBER_THRESHOLD,
            'eve_agreement_percent': eve_agreement,
            'alice_bits': alice_bits.tolist(), 'alice_bases': alice_bases.tolist(),
            'bob_bits': bob_bits.tolist(), 'bob_bases': bob_bases.tolist(),
            'eve_bits': eve_bits.tolist(), 'eve_bases': eve_bases.tolist(),
            'intercepted': intercepted.tolist()
        }
        all_results.append(record)
        print('\nRESULTS')
        print('Transmitted states:', N_BITS)
        print('Intercepted states:', n_intercepted)
        print('Sifted bits:', sifted_length)
        print('Incorrect bits:', incorrect_bits)
        print(f'Theoretical QBER: {theoretical_qber * 100:.2f}%')
        print(f'Measured QBER: {qber * 100:.2f}%')
        print(f'Agreement rate: {(1-qber)*100:.2f}%')
        print('11% threshold exceeded:', record['threshold_exceeded'])
        # 7. Save after every completed interception setting.
        (run_dir / 'interception_results.json').write_text(
            json.dumps(all_results, indent=4), encoding='utf-8'
        )
        with (run_dir / 'interception_results.csv').open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=csv_fields, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(all_results)
        print('Results saved.')

    # 8. Final comparison
    print('\n' + '=' * 65)
    print('FINAL BB84 INTERCEPTION ANALYSIS')
    print(f"{'Interception':<15}{'Expected QBER':<17}{'Measured QBER':<17}{'Alarm':<10}")
    for r in all_results:
        print(f"{r['interception_rate_percent']:<14.0f}%"
              f"{r['theoretical_qber_percent']:<16.2f}%"
              f"{r['measured_qber_percent']:<16.2f}%"
              f"{str(r['threshold_exceeded']):<10}")
    print('\nAll experiments completed.')
    print('Results directory:', run_dir)


if __name__ == '__main__':
    main()
