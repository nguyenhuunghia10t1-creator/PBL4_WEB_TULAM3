"""Tests for backend/app/modbus/decoders.py — Step 2.1."""
from __future__ import annotations

import pytest

from app.modbus.decoders import (
    decode_acc32_scaled,
    decode_float32_be,
    decode_pvmet_int16_sf_minus1,
    decode_pvmet_uint16_sf0,
    decode_sunspec_scaled_value,
    to_int16,
    to_uint32,
)


class TestToInt16:
    def test_zero(self) -> None:
        assert to_int16(0) == 0

    def test_positive_max(self) -> None:
        assert to_int16(32767) == 32767

    def test_negative_min(self) -> None:
        assert to_int16(32768) == -32768

    def test_minus_two(self) -> None:
        assert to_int16(65534) == -2

    def test_minus_one(self) -> None:
        assert to_int16(65535) == -1


class TestToUint32:
    def test_simple(self) -> None:
        assert to_uint32(0x0001, 0x0002) == 65538

    def test_max(self) -> None:
        assert to_uint32(0xFFFF, 0xFFFF) == 4_294_967_295

    def test_zero(self) -> None:
        assert to_uint32(0, 0) == 0


class TestDecodeSunspecScaledValue:
    def test_signed_pac_positive(self) -> None:
        # raw_w=1234, raw_w_sf=65534 (= -2 as int16)  →  1234 * 10^-2 = 12.34
        assert decode_sunspec_scaled_value(
            1234, 65534, signed_value=True
        ) == pytest.approx(12.34)

    def test_unsigned_uac(self) -> None:
        # raw_v=2214, raw_v_sf=65535 (= -1 as int16)  →  2214 * 10^-1 = 221.4
        assert decode_sunspec_scaled_value(
            2214, 65535, signed_value=False
        ) == pytest.approx(221.4)

    def test_signed_pac_negative(self) -> None:
        # raw_w=65036 (= -500 as int16), raw_w_sf=65535 (= -1) → -500 * 0.1 = -50.0
        assert decode_sunspec_scaled_value(
            65036, 65535, signed_value=True
        ) == pytest.approx(-50.0)

    def test_not_implemented_unsigned_returns_none(self) -> None:
        # 0x8000 is the SunSpec NOT_IMPLEMENTED sentinel for uint16
        assert decode_sunspec_scaled_value(
            0x8000, 65535, signed_value=False
        ) is None

    def test_not_implemented_signed_returns_none(self) -> None:
        # to_int16(0x8000) == -32768 → NOT_IMPLEMENTED for int16 too
        assert decode_sunspec_scaled_value(
            0x8000, 65535, signed_value=True
        ) is None

    def test_sf_zero(self) -> None:
        # raw=850, sf=0 → 850.0
        assert decode_sunspec_scaled_value(
            850, 0, signed_value=False
        ) == pytest.approx(850.0)

    def test_sf_sentinel_returns_none(self) -> None:
        # raw_sf == 0x8000 (NOT_IMPLEMENTED) → cannot compute value → None
        assert decode_sunspec_scaled_value(
            1234, 0x8000, signed_value=False
        ) is None

    def test_sf_sentinel_with_signed_value_returns_none(self) -> None:
        assert decode_sunspec_scaled_value(
            500, 0x8000, signed_value=True
        ) is None


class TestDecodeAcc32Scaled:
    def test_100_000_no_scale(self) -> None:
        # high=0x0001, low=0x86A0 → 0x000186A0 = 100_000;  sf=0 → 100_000.0
        assert decode_acc32_scaled(0x0001, 0x86A0, 0) == pytest.approx(100_000.0)

    def test_with_negative_sf(self) -> None:
        # raw=100_000, sf=-1 → 10_000.0
        assert decode_acc32_scaled(0x0001, 0x86A0, 65535) == pytest.approx(10_000.0)

    def test_zero(self) -> None:
        assert decode_acc32_scaled(0, 0, 0) == pytest.approx(0.0)

    def test_sf_sentinel_returns_none(self) -> None:
        # raw_sf == 0x8000 (NOT_IMPLEMENTED) → cannot scale → None.
        # Without this guard, 10**-32768 underflows to 0.0 and Energy
        # silently reports 0 kWh instead of unknown.
        assert decode_acc32_scaled(0x0001, 0x86A0, 0x8000) is None

    def test_sf_sentinel_returns_none_when_value_is_zero(self) -> None:
        # Defence-in-depth: even with zero data, sentinel SF must yield None
        # (not 0.0 from underflow) so callers see "unknown", not "zero".
        assert decode_acc32_scaled(0, 0, 0x8000) is None


class TestDecodeFloat32Be:
    def test_440(self) -> None:
        assert decode_float32_be([0x43DC, 0x0000]) == pytest.approx(440.0)

    def test_zero(self) -> None:
        assert decode_float32_be([0x0000, 0x0000]) == pytest.approx(0.0)

    def test_negative_1500(self) -> None:
        assert decode_float32_be([0xC4BB, 0x8000]) == pytest.approx(-1500.0)

    def test_one_register_raises(self) -> None:
        with pytest.raises(ValueError):
            decode_float32_be([0x43DC])

    def test_empty_raises(self) -> None:
        with pytest.raises(ValueError):
            decode_float32_be([])


class TestPvmetHelpers:
    def test_int16_sf_minus1_positive(self) -> None:
        # 25.3 °C
        assert decode_pvmet_int16_sf_minus1(253) == pytest.approx(25.3)

    def test_int16_sf_minus1_negative(self) -> None:
        # 65516 = -20 as int16  →  -2.0 °C
        assert decode_pvmet_int16_sf_minus1(65516) == pytest.approx(-2.0)

    def test_uint16_sf0(self) -> None:
        assert decode_pvmet_uint16_sf0(850) == pytest.approx(850.0)

    def test_uint16_sf0_zero(self) -> None:
        assert decode_pvmet_uint16_sf0(0) == pytest.approx(0.0)
