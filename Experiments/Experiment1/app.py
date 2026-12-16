import time
import secrets
import tracemalloc
from pathlib import Path
import pandas as pd
import streamlit as st
from bb84 import bb84
from pqc import generate_pqc_key
from combiner import xor_combiner, hkdf_cascade

st.set_page_config(page_title='Hybrid QKD–PQC', page_icon='🔐', layout='wide')
METHODS = {'XOR': xor_combiner, 'HKDF Cascade': hkdf_cascade}
RESULTS = Path(__file__).resolve().parent / 'results'
RESULTS.mkdir(exist_ok=True)
st.title('Hybrid QKD–PQC Laboratory')
st.caption('BB84 simulation · ML-KEM-768 · XOR vs. HKDF Cascade')
page = st.sidebar.radio('Navigation', ['Overview', 'Key Establishment', 'Performance Analysis', 'Security Analysis', 'Experimental Results'])
st.sidebar.info('Research prototype — classical BB84 simulation with optional channel noise and eavesdropping, not a deployed QKD system.')

if page == 'Overview':
    st.header('System architecture')
    st.graphviz_chart('''digraph { rankdir=TB; node [shape=box]; Q [label="BB84 simulation\\n256 bits"]; P [label="ML-KEM-768\\n256 bits"]; X [label="XOR"]; H [label="HKDF Cascade"]; Q -> X; Q -> H; P -> X; P -> H; X -> A; H -> B; A [label="Hybrid key: 256 bits"]; B [label="Hybrid key: 256 bits"]; }''')
    st.write('Compare the computational cost and security properties of two hybrid key combiners.')

elif page == 'Key Establishment':
    st.header('Generate shared keys')
    bits = st.selectbox('Transmitted BB84 bits', [1024, 2048, 4096, 8192], index=1)
    selected = st.multiselect('Combination methods', list(METHODS), default=list(METHODS))
    noise = st.slider('Channel noise (%)', 0, 15, 0) / 100
    eve = st.slider('Qubits intercepted by Eve (%)', 0, 100, 0) / 100
    st.caption('Above 11% QBER the session is aborted. Noisy sessions need more transmitted bits to yield a 256-bit key.')
    if st.button('Generate hybrid keys', type='primary', disabled=not selected):
        st.session_state.pop('key_result', None)
        try:
            start = time.perf_counter_ns()
            aq, bq, qber = bb84(num_bits=bits, noise=noise, eve_fraction=eve)
            ap, bp = generate_pqc_key()
            if aq != bq or ap != bp:
                raise ValueError('Input key agreement failed.')
            rows = []
            for name in selected:
                a = METHODS[name](aq, ap)
                b = METHODS[name](bq, bp)
                rows.append({'Method': name, 'Agreement': a == b, 'Key bits': len(a)*8})
            st.session_state.key_result = (float(qber), rows, (time.perf_counter_ns()-start)/1e6)
        except Exception as e:
            st.error(str(e))
    if 'key_result' in st.session_state:
        qber, rows, elapsed = st.session_state.key_result
        a,b,c = st.columns(3)
        a.metric('QBER', f'{qber*100:.2f}%')
        b.metric('Input key agreement', 'Passed')
        c.metric('Local run time', f'{elapsed:.2f} ms')
        st.dataframe(pd.DataFrame(rows), use_container_width=True)
        st.caption('Timing includes both simulated participants and all selected combiners. Secret keys are not displayed or saved.')

elif page == 'Performance Analysis':
    st.header('Combiner performance')
    n = st.selectbox('Iterations per method', [100, 1000, 10000], index=1)
    st.caption('Independent random 32-byte inputs isolate combiner cost. Memory measures Python-tracked allocations only.')
    if st.button('Run benchmark', type='primary'):
        rows = []
        q,p = secrets.token_bytes(32), secrets.token_bytes(32)
        for fn in METHODS.values():
            for _ in range(100): fn(q,p)
        with st.spinner('Running benchmark...'):
            for i in range(n):
                q,p = secrets.token_bytes(32), secrets.token_bytes(32)
                order = list(METHODS.items())
                if i % 2: order.reverse()
                for name,fn in order:
                    t = time.perf_counter_ns()
                    fn(q,p)
                    rows.append({'Iteration': i+1, 'Method': name, 'Time_us': (time.perf_counter_ns()-t)/1000})
            df = pd.DataFrame(rows)
            summary = df.groupby('Method')['Time_us'].agg(Mean='mean', Median='median', Std='std', P95=lambda x:x.quantile(.95))
            for name,fn in METHODS.items():
                peaks = []
                for _ in range(100):
                    tracemalloc.start()
                    try:
                        fn(q,p)
                        peaks.append(tracemalloc.get_traced_memory()[1])
                    finally: tracemalloc.stop()
                summary.loc[name,'Peak_memory_bytes'] = pd.Series(peaks).median()
            df.to_csv(RESULTS/'ui_execution_times.csv', index=False)
            summary.to_csv(RESULTS/'ui_performance_summary.csv')
            st.session_state.performance = summary
    if 'performance' in st.session_state:
        summary = st.session_state.performance
        st.dataframe(summary)
        st.subheader('Mean execution time (µs)')
        st.bar_chart(summary['Mean'])
        st.subheader('Python-tracked peak memory (bytes)')
        st.bar_chart(summary['Peak_memory_bytes'])

elif page == 'Security Analysis':
    st.header('Avalanche effect')
    n = st.selectbox('Trials', [100, 1000, 10000], index=1)
    def flip(k):
        b = bytearray(k)
        i = secrets.randbelow(256)
        b[i//8] ^= 1 << (i%8)
        return bytes(b)
    if st.button('Run avalanche experiment', type='primary'):
        rows = []
        with st.spinner('Running trials...'):
            for i in range(n):
                q,p = secrets.token_bytes(32), secrets.token_bytes(32)
                q2,p2 = flip(q),flip(p)
                for name,fn in METHODS.items():
                    original = fn(q,p)
                    for source,changed in [('QKD',fn(q2,p)),('PQC',fn(q,p2))]:
                        distance = sum(bin(a^b).count('1') for a,b in zip(original,changed))
                        rows.append({'Iteration':i+1,'Method':name,'Modified_key':source,'Changed_bits':distance,'Avalanche_percent':distance/256*100})
            df = pd.DataFrame(rows)
            summary = df.groupby(['Method','Modified_key'])['Avalanche_percent'].agg(['mean','std','min','max'])
            df.to_csv(RESULTS/'ui_avalanche_results.csv',index=False)
            summary.to_csv(RESULTS/'ui_avalanche_summary.csv')
            st.session_state.avalanche = summary
    if 'avalanche' in st.session_state:
        summary = st.session_state.avalanche
        st.dataframe(summary)
        st.bar_chart(summary['mean'].unstack())
    st.caption('Avalanche behavior is not proof of cryptographic security.')
    st.subheader('Key compromise demonstration')
    q_known = st.checkbox('Attacker knows QKD key')
    p_known = st.checkbox('Attacker knows PQC key')
    if st.button('Test reconstruction'):
        q,p = secrets.token_bytes(32),secrets.token_bytes(32)
        aq = q if q_known else secrets.token_bytes(32)
        ap = p if p_known else secrets.token_bytes(32)
        st.dataframe(pd.DataFrame([{'Method':name,'Reconstructed':fn(q,p)==fn(aq,ap)} for name,fn in METHODS.items()]))
    st.info('Unknown inputs are replaced by one random guess. Failure to reconstruct does not establish security against an attacker.')

else:
    st.header('Experimental results')
    files = sorted(RESULTS.glob('*.csv'))
    if not files: st.info('Run an experiment first.')
    for path in files:
        with st.expander(path.name):
            st.dataframe(pd.read_csv(path).head(100))
            st.download_button('Download CSV', path.read_bytes(), file_name=path.name, mime='text/csv', key=path.name)
