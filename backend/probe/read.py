"""Probe Modbus holding registers tu REPL.

Cach dung:
    py -3 -i backend\\probe\\read.py
    >>> read("192.168.10.31", 126, 40199)
    [3000]
    >>> read("192.168.10.31", 126, 40188, qty=2)
    [2, 65535]
    >>> read("192.168.10.32", 126, 40195)
    [2305]
"""
from pymodbus.client import ModbusTcpClient


def read(ip, slave, addr, qty=1, port=502, timeout=3.0):
    """Doc holding registers (FC03), tra raw list[int]. Loi -> string mo ta."""
    c = ModbusTcpClient(ip, port=port, timeout=timeout)
    if not c.connect():
        return f"connect failed to {ip}:{port}"
    try:
        r = c.read_holding_registers(address=addr, count=qty, slave=slave)
        if r.isError():
            return f"read error: {r}"
        return list(r.registers)
    finally:
        c.close()


print('Use: read(ip, slave, addr, qty=1)')
print('Ex:  read("192.168.10.31", 126, 40199)')
