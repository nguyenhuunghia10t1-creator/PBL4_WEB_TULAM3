"""Quick SunSpec diagnostic — run from `backend/`:

    python -m scripts.diagnose_inverter 192.168.10.31 126

Reads:
  1. SunSpec marker "SunS" at common bases (0, 40000, 50000)
  2. Common Model header + manufacturer/model strings
  3. Inverter Model ID at the next block
  4. Raw values of the registers our poller reads (Pac, Uac, Freq, Udc, Idc)

Prints both raw hex and decoded — so you can see if the inverter is returning
0xFFFF "Not Implemented" sentinels or real values.
"""
from __future__ import annotations

import asyncio
import sys

from pymodbus.client import AsyncModbusTcpClient

SUNS_MARKER = (0x5375, 0x6E53)  # "SunS"


async def read(client, addr: int, count: int, slave: int) -> list[int] | str:
    try:
        r = await client.read_holding_registers(address=addr, count=count, slave=slave)
        if r.isError():
            return f"ERROR: {r}"
        return list(r.registers)
    except Exception as e:  # noqa: BLE001
        return f"EXC: {e}"


def hexs(regs) -> str:
    if isinstance(regs, str):
        return regs
    return " ".join(f"{r:04X}" for r in regs)


def is_all_ff(regs) -> bool:
    return isinstance(regs, list) and all(r == 0xFFFF for r in regs)


def regs_to_string(regs: list[int]) -> str:
    by = bytearray()
    for r in regs:
        by.append((r >> 8) & 0xFF)
        by.append(r & 0xFF)
    return by.rstrip(b"\x00").decode("ascii", errors="replace").strip()


async def main(ip: str, slave: int) -> None:
    print(f"\n=== Diagnose {ip} slave={slave} ===\n")
    client = AsyncModbusTcpClient(host=ip, port=502, timeout=3.0)
    ok = await client.connect()
    if not ok:
        print(f"  [FAIL] Cannot TCP connect to {ip}:502")
        return
    print(f"  [OK] TCP connected\n")

    # 1) Hunt for SunSpec marker
    print("--- 1) SunSpec marker scan (looking for 'SunS' = 5375 6E53) ---")
    found_base = None
    for base in (0, 40000, 50000):
        regs = await read(client, base, 2, slave)
        marker = "MATCH" if isinstance(regs, list) and tuple(regs) == SUNS_MARKER else (
            "all FF" if is_all_ff(regs) else "NO"
        )
        print(f"  base {base:>5}: raw={hexs(regs)}  -> {marker}")
        if marker == "MATCH":
            found_base = base

    if found_base is None:
        print("\n  >>> No SunSpec marker found at standard bases.")
        print("  >>> Either: (a) wrong slave_id, (b) SunSpec not enabled on this device,")
        print("      (c) device uses non-standard base. Stop here and check inverter menu.")
        client.close()
        return

    print(f"\n  >>> SunSpec base = {found_base}\n")

    # 2) Common Model header (right after marker)
    cm_addr = found_base + 2
    print(f"--- 2) Common Model header at {cm_addr} ---")
    header = await read(client, cm_addr, 2, slave)
    print(f"  raw={hexs(header)}")
    if isinstance(header, list) and len(header) == 2:
        cm_id, cm_len = header
        print(f"  Model ID = {cm_id} (expect 1)   Length = {cm_len} (expect 65 or 66)")

        # Read the rest of the common block to get Mn / Md / Vr / SN
        body = await read(client, cm_addr + 2, min(cm_len, 66), slave)
        if isinstance(body, list) and len(body) >= 64:
            mn = regs_to_string(body[0:16])
            md = regs_to_string(body[16:32])
            opt = regs_to_string(body[32:40])
            vr = regs_to_string(body[40:48])
            sn = regs_to_string(body[48:64])
            print(f"  Manufacturer : {mn!r}")
            print(f"  Model        : {md!r}")
            print(f"  Options      : {opt!r}")
            print(f"  Version      : {vr!r}")
            print(f"  Serial       : {sn!r}")

            # 3) Next model header
            next_addr = cm_addr + 2 + cm_len
            nxt = await read(client, next_addr, 2, slave)
            print(f"\n--- 3) Next model header at {next_addr} ---")
            print(f"  raw={hexs(nxt)}")
            if isinstance(nxt, list) and len(nxt) == 2:
                print(f"  Model ID = {nxt[0]}   Length = {nxt[1]}")
                print(f"  Inverter models: 101=int+SF AC1ph, 102=AC split, 103=AC 3ph,")
                print(f"                   111=float 1ph, 112=split, 113=float 3ph,")
                print(f"                   160=Multi-MPPT")

    # 4) Read the EXACT registers the poller reads
    print(f"\n--- 4) Direct read of poller registers (these should NOT be all FF) ---")
    targets = [
        ("Pac (W)",    199, 1),
        ("Pac SF",     200, 1),
        ("Uac (V)",    195, 1),
        ("Uac SF",     198, 1),
        ("Freq (Hz)",  201, 1),
        ("Freq SF",    202, 1),
        ("Status",     199 + 8, 1),  # operating state-ish
        ("Alarm 1/2",  225, 2),
        ("Idc MPPT1",  640, 1),
        ("Udc MPPT1",  641, 1),
        ("Pdc MPPT1",  642, 1),
    ]
    for name, addr, count in targets:
        regs = await read(client, addr, count, slave)
        flag = "  <-- all FF (Not Implemented)" if is_all_ff(regs) else ""
        print(f"  addr {addr:>4} ({name:14s}): {hexs(regs)}{flag}")

    client.close()
    print()


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python -m scripts.diagnose_inverter <ip> <slave_id>")
        sys.exit(1)
    asyncio.run(main(sys.argv[1], int(sys.argv[2])))
