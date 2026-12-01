import pytest

from pymitsubishi import ErrorStates
from pymitsubishi.mitsubishi_parser import calc_fcc


def _error_packet(error_code: int, short_code: int, tail: bytes = b"\0" * 9) -> bytes:
    body = b"\x62\x01\x30\x10\x04\0\0\0" + error_code.to_bytes(2, "big") + bytes([short_code]) + tail
    return b"\xfc" + body + bytes([calc_fcc(body)])


@pytest.mark.parametrize(
    "data_hex",
    [
        "fc6201301004000000800000000000000000000000d9",
    ],
)
def test_error_states(data_hex):
    state = ErrorStates.parse_error_states(bytes.fromhex(data_hex))
    assert state.error_code == 0x8000
    assert state.short_code_raw == 0x00
    assert state.short_code is None
    assert not state.is_abnormal_state


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0x00, "A0"),
        (0x46, "E6"),
        (0x49, "E9"),
        (0x4F, "EF"),
        (0x61, "F1"),
        (0xC8, "P8"),
        (0xE4, "U4"),
        (0xF0, "UO"),
        (0xF1, "UH"),
        (0xF2, "UJ"),
        (0xF3, "UL"),
        (0xF4, "UP"),
        (0xF5, "UU"),
        (0x2A, "bA"),
    ],
)
def test_decode_short_code(raw, expected):
    assert ErrorStates.decode_short_code(raw) == expected


@pytest.mark.parametrize("raw", [0x16, 0x1F, 0x56, 0xFF, -1, 0x100])
def test_decode_short_code_invalid(raw):
    assert ErrorStates.decode_short_code(raw) is None


def test_short_code_fault():
    state = ErrorStates.parse_error_states(_error_packet(0x6840, 0x46))
    assert state.error_code == 0x6840
    assert state.short_code_raw == 0x46
    assert state.short_code == "E6"
    assert state.is_abnormal_state


def test_short_code_only_is_abnormal():
    """A reported short code counts as a fault even if the 16-bit code is all clear."""
    state = ErrorStates.parse_error_states(_error_packet(0x8000, 0xC8))
    assert state.short_code == "P8"
    assert state.is_abnormal_state


def test_error_code_only_is_abnormal():
    state = ErrorStates.parse_error_states(_error_packet(0x1102, 0x00))
    assert state.short_code is None
    assert state.is_abnormal_state


def test_invalid_short_code_is_logged(caplog):
    with caplog.at_level("INFO"):
        state = ErrorStates.parse_error_states(_error_packet(0x8000, 0x1F))
    assert state.short_code is None
    assert state.is_abnormal_state
    assert "position 11" in caplog.text


def test_unexpected_tail_is_logged(caplog):
    with caplog.at_level("INFO"):
        ErrorStates.parse_error_states(_error_packet(0x8000, 0x00, tail=b"\x01" + b"\0" * 8))
    assert "position 12" in caplog.text


def test_default_instance():
    state = ErrorStates()
    assert state.error_code == ErrorStates.NO_ERROR_CODE
    assert state.short_code is None
    assert not state.is_abnormal_state
