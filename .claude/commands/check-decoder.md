Search backend/app/modbus/decoders.py and poller.py.
Verify:
1. decode_sunspec_scaled_value is called with signed_value=True ONLY for W/Pac tags
2. All other inverter tags use signed_value=False
3. No register is read in isolation without its scale-factor in the same request block
Report any violations.