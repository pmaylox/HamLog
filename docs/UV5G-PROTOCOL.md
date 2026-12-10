# UV-5G identification
Protocol reference: https://github.com/kk7ds/chirp/blob/master/chirp/drivers/uv5r.py (UV5R_MODEL_UV5G and _do_ident). Experimental independently implemented handshake only; no memory read or write commands. Power-cycle radio after test. FTDI bulk input strips two status bytes per packet. Hardware validation pending.
