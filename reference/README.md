# Single-board Phase 2 starter

This kit runs offline. No hardware control or board connection is implemented in the starter. Read Codex-Phase2.md for the complete implementation request, including the wired loopback backend. In Codex, open this directory and ask it to execute Codex-Phase2.md, starting with the offline tests.

Use a Python 3.11+ virtual environment. Run the following from the extracted directory.

    python -m pip install -r requirements.txt
    python rp_phase2.py --ceiling 2.25 --out run_225
    python rp_phase2.py --ceiling 2 --out run_200
    python rp_phase2.py --ceiling 2.5 --out run_250

The script checks isolated peaks and frequency slices using assertions. Keep assertions enabled. An existing output directory will have its three matching output files overwritten. The results directory contains the supplied baseline. The NPZ arrays have shape (32,512), with one chirp per row. out1, out2 and leak_only are normalised waveform templates. in1, in2 and background are noisy, quantised synthetic traces. All ranges are virtual. Frequency shifts are injected between chirps. A dB value is 20 log10 of amplitude relative to the maximum of the raw map.

The model assumes matched timing and leakage, with idealised additive noise. It omits antenna physics, analogue transfer functions, DAC hold, ADC decimation filter response and cable mismatch. A sample peak near 2.34 m after subtraction does not establish measurement accuracy. The negative peak shift near zero reflects interference between returns. Zero padding interpolates the grid. It does not resolve the two raw static returns. No physical ceiling detection or ADC capture was performed.
