FROM python:3.11-slim

WORKDIR /workspace

RUN pip install --no-cache-dir pymodbus==3.7.3 pyyaml

CMD ["python", "tools/sim/modbus_simulator.py", "--mode", "compose"]
