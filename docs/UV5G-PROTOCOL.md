# UV-5G identification
Protocol reference: https://github.com/kk7ds/chirp/blob/master/chirp/drivers/uv5r.py (UV5R_MODEL_UV5G and _do_ident). Experimental independently implemented handshake only; no memory read or write commands. Power-cycle radio after test. FTDI bulk input strips two status bytes per packet. Hardware validation pending.

## Phase 4C — Active channel investigation (2026-12-18)
Tablet testing reported successful Advanced Read (6144 bytes, 54 occupied channels), stored-channel repeater and simplex autofill, and a full 60-second passive capture with zero payload bytes. This does not establish that live telemetry is unsupported.

Next: review documented model-specific settings and compare read-only captures with known A/B selections, repeating each state and power-cycling as required. Treat any persisted channel setting as a snapshot, not live telemetry. Do not issue undocumented commands, write memory, or control PTT. Keep manual stored-channel autofill as fallback. Backup integrity comparison remains deferred. No active-channel address or query has been verified.
