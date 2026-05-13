"""Pure decode functions for Modbus register values.

No pymodbus import. No network I/O. No filesystem I/O. No side effects.
These are the only functions that may touch raw register integers.
"""
from __future__ import annotations

import struct

# SunSpec NOT_IMPLEMENTED sentinel for both uint16 (0x8000 = 32768)
# and int16 (-32768, which is 0x8000 when read back as uint16 by pymodbus).
_SUNSPEC_NOT_IMPLEMENTED = 0x8000
# SunSpec NOT_IMPLEMENTED for uint16 data registers (e.g. Iac, Uac, Freq) and
# uint32 accumulators (e.g. WH). When the inverter is in standby or the register
# is not populated, it returns these values; without filtering they would scale
# into bogus engineering units (e.g. 0xFFFF * 10^-1 = 6553.5).
_SUNSPEC_NOT_IMPLEMENTED_UINT16 = 0xFFFF
_SUNSPEC_NOT_IMPLEMENTED_UINT32 = 0xFFFFFFFF


def to_int16(raw: int) -> int:
    """Interpret a uint16 register value as signed int16.

    Use ONLY for SunSpec scale-factor registers (A_SF, V_SF, W_SF, ...) and
    for tags whose data_type is int16 (e.g. INVx_Pac via the W register).
    """
    return raw if raw < 32768 else raw - 65536


def to_uint32(high: int, low: int) -> int:
    """Combine two 16-bit registers into uint32 (big-endian word order).

    Use for acc32 tags such as INVx_Energy (WH register).
    """
    return (high << 16) | low


def decode_sunspec_scaled_value(
    raw_value: int,
    raw_sf: int,
    signed_value: bool = False,
) -> float | None:
    """Apply SunSpec scale factor: value * 10^SF.

    Args:
        raw_value:    Raw uint16 register value from pymodbus.
        raw_sf:       Raw scale-factor register (uint16, interpreted as int16).
        signed_value: True for int16 tags (W/Pac). False for uint16 tags
                      (Iac, Uac, Freq, Idc, Udc).

    Returns:
        Scaled engineering value, or None if the raw register holds the
        SunSpec NOT_IMPLEMENTED sentinel (0x8000). Caller must handle None.
    """
    if raw_sf == _SUNSPEC_NOT_IMPLEMENTED:
        return None
    if raw_value == _SUNSPEC_NOT_IMPLEMENTED:
        return None
    if not signed_value and raw_value == _SUNSPEC_NOT_IMPLEMENTED_UINT16:
        return None
    value = to_int16(raw_value) if signed_value else raw_value
    return value * (10.0 ** to_int16(raw_sf))


def decode_acc32_scaled(high: int, low: int, raw_sf: int) -> float | None:
    """Decode acc32 (two registers, big-endian word order) with scale factor.

    Use for INVx_Energy (WH tag). acc32 is always unsigned.

    Returns None when raw_sf holds the SunSpec NOT_IMPLEMENTED sentinel
    (0x8000), matching decode_sunspec_scaled_value behaviour. Without this
    guard, 10**-32768 underflows to 0.0, silently producing 0 kWh instead
    of None for an unimplemented scale-factor register.
    """
    if raw_sf == _SUNSPEC_NOT_IMPLEMENTED:
        return None
    combined = to_uint32(high, low)
    if combined == _SUNSPEC_NOT_IMPLEMENTED_UINT32:
        return None
    return combined * (10.0 ** to_int16(raw_sf))


def decode_float32_be(registers: list[int]) -> float:
    """Decode two Modbus registers as IEEE 754 float32, big-endian word order.

    Use for all SDM630 tags.

    Args:
        registers: Two-element list [reg_high, reg_low] from pymodbus
                   result.registers.

    Raises:
        ValueError: if fewer than 2 registers were supplied.
    """
    if len(registers) < 2:
        raise ValueError(
            f"decode_float32_be requires 2 registers, got {len(registers)}"
        )
    raw = struct.pack(">HH", registers[0], registers[1])
    return struct.unpack(">f", raw)[0]


def decode_pvmet_int16_sf_minus1(raw: int) -> float:
    """PVmet75 helper: int16 register with fixed scale factor -1.

    Used for PVmet_Ambient_Temp (40072) and PVmet_Module_Temp (40092).
    """
    return to_int16(raw) * (10.0 ** -1)


def decode_pvmet_uint16_sf0(raw: int) -> float:
    """PVmet75 helper: uint16 register with fixed scale factor 0.

    Used for PVmet_Irradiance_GHI (40085) and PVmet_Irradiance_POA (40086).
    """
    return float(raw)
