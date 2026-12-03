"""Candidate binary32/binary64 arithmetic, independent of host floating point.

Operands and results are fixed-width lowercase hexadecimal bit strings. Every
arithmetic operation uses exact integer ratios and rounds once, nearest/even,
including gradual underflow. All NaN results use one positive quiet encoding.
This core does not expose exception flags, FMA, decimal conversion or CIR opcodes.
"""

from __future__ import annotations

from fractions import Fraction
import re


def _format(width: int) -> tuple[int, int, int]:
    if isinstance(width, bool) or not isinstance(width, int) or width not in (32, 64):
        raise ValueError("floating-point width must be 32 or 64")
    return (23, 8, 127) if width == 32 else (52, 11, 1023)


def validate_bits(width: int, bits: str) -> int:
    """Validate a bit string and return its unsigned integer representation."""
    _format(width)
    if (
        not isinstance(bits, str)
        or len(bits) != width // 4
        or any(character not in "0123456789abcdef" for character in bits)
    ):
        raise ValueError("floating-point bits must be fixed-width lowercase hexadecimal")
    return int(bits, 16)


def _hex(width: int, raw: int) -> str:
    return f"{raw:0{width // 4}x}"


def _kind(width: int, raw: int) -> str:
    fraction_bits, exponent_bits, _ = _format(width)
    fraction = raw & ((1 << fraction_bits) - 1)
    exponent = (raw >> fraction_bits) & ((1 << exponent_bits) - 1)
    if exponent == (1 << exponent_bits) - 1:
        return "nan" if fraction else "infinity"
    if exponent == 0:
        return "subnormal" if fraction else "zero"
    return "normal"


def classify(width: int, bits: str) -> str:
    """Return zero, subnormal, normal, infinity or nan, ignoring the sign."""
    return _kind(width, validate_bits(width, bits))


def _nan(width: int) -> str:
    return "7fc00000" if width == 32 else "7ff8000000000000"


def normalize_nan(width: int, bits: str) -> str:
    raw = validate_bits(width, bits)
    return _nan(width) if _kind(width, raw) == "nan" else bits


def _signed_special(width: int, sign: bool, infinity: bool = False) -> str:
    fraction_bits, exponent_bits, _ = _format(width)
    raw = ((1 << exponent_bits) - 1) << fraction_bits if infinity else 0
    return _hex(width, raw | (int(sign) << (width - 1)))


def unary(width: int, opcode: str, bits: str) -> str:
    if not isinstance(opcode, str) or opcode not in ("neg", "abs"):
        raise ValueError("unsupported floating-point unary operation")
    raw = validate_bits(width, bits)
    if _kind(width, raw) == "nan":
        return _nan(width)
    sign = 1 << (width - 1)
    return _hex(width, raw ^ sign if opcode == "neg" else raw & ~sign)


def _ratio(width: int, raw: int) -> Fraction:
    fraction_bits, exponent_bits, bias = _format(width)
    fraction = raw & ((1 << fraction_bits) - 1)
    exponent = (raw >> fraction_bits) & ((1 << exponent_bits) - 1)
    significand = fraction if exponent == 0 else (1 << fraction_bits) | fraction
    power = (1 - bias if exponent == 0 else exponent - bias) - fraction_bits
    value = Fraction(significand << power, 1) if power >= 0 else Fraction(significand, 1 << -power)
    return -value if raw >> (width - 1) else value


def _rounded_integer(numerator: int, denominator: int, power: int) -> int:
    """Round the ratio divided by 2**power to an integer, nearest/even."""
    if power < 0:
        numerator <<= -power
    else:
        denominator <<= power
    quotient, remainder = divmod(numerator, denominator)
    if 2 * remainder > denominator or (2 * remainder == denominator and quotient & 1):
        quotient += 1
    return quotient


def _rounded_bits(width: int, value: Fraction, negative_zero: bool = False) -> str:
    if value == 0:
        return _signed_special(width, negative_zero)
    sign = value < 0
    numerator, denominator = abs(value.numerator), value.denominator
    fraction_bits, _, bias = _format(width)
    minimum_exponent, maximum_exponent = 1 - bias, bias
    exponent = numerator.bit_length() - denominator.bit_length()
    if (numerator < denominator << exponent) if exponent >= 0 else (numerator << -exponent < denominator):
        exponent -= 1
    if exponent > maximum_exponent:
        return _signed_special(width, sign, infinity=True)
    if exponent < minimum_exponent:
        # The fixed subnormal quantum also covers rounding into the minimum
        # normal number: that significand is exactly its raw exponent-bit value.
        raw = _rounded_integer(numerator, denominator, minimum_exponent - fraction_bits)
    else:
        significand = _rounded_integer(numerator, denominator, exponent - fraction_bits)
        if significand == 1 << (fraction_bits + 1):
            significand >>= 1
            exponent += 1
        if exponent > maximum_exponent:
            return _signed_special(width, sign, infinity=True)
        raw = ((exponent + bias) << fraction_bits) | (significand - (1 << fraction_bits))
    return _hex(width, raw | (int(sign) << (width - 1)))


def binary(width: int, opcode: str, left: str, right: str) -> str:
    if not isinstance(opcode, str) or opcode not in ("add", "sub", "mul", "div"):
        raise ValueError("unsupported floating-point binary operation")
    left_raw, right_raw = validate_bits(width, left), validate_bits(width, right)
    left_kind, right_kind = _kind(width, left_raw), _kind(width, right_raw)
    if "nan" in (left_kind, right_kind):
        return _nan(width)
    if opcode == "sub":
        return binary(width, "add", left, _hex(width, right_raw ^ (1 << (width - 1))))
    left_sign, right_sign = bool(left_raw >> (width - 1)), bool(right_raw >> (width - 1))
    sign = left_sign != right_sign
    if opcode == "add":
        if left_kind == "infinity" and right_kind == "infinity":
            return _nan(width) if sign else _signed_special(width, left_sign, infinity=True)
        if left_kind == "infinity" or right_kind == "infinity":
            return _signed_special(width, left_sign if left_kind == "infinity" else right_sign, infinity=True)
        # Exact cancellation is +0 in RNE, except two negative zero operands.
        return _rounded_bits(width, _ratio(width, left_raw) + _ratio(width, right_raw), left_sign and right_sign)
    if opcode == "mul":
        if "infinity" in (left_kind, right_kind):
            return _nan(width) if "zero" in (left_kind, right_kind) else _signed_special(width, sign, infinity=True)
        return _rounded_bits(width, _ratio(width, left_raw) * _ratio(width, right_raw), sign)
    if (left_kind == right_kind == "infinity") or (left_kind == right_kind == "zero"):
        return _nan(width)
    if left_kind == "infinity" or right_kind == "zero":
        return _signed_special(width, sign, infinity=True)
    if right_kind == "infinity" or left_kind == "zero":
        return _signed_special(width, sign)
    return _rounded_bits(width, _ratio(width, left_raw) / _ratio(width, right_raw), sign)


def compare(width: int, opcode: str, left: str, right: str) -> bool:
    if not isinstance(opcode, str) or opcode not in ("eq", "ne", "lt", "le", "gt", "ge"):
        raise ValueError("unsupported floating-point comparison")
    left_raw, right_raw = validate_bits(width, left), validate_bits(width, right)
    left_kind, right_kind = _kind(width, left_raw), _kind(width, right_raw)
    if "nan" in (left_kind, right_kind):
        return opcode == "ne"
    left_sign, right_sign = bool(left_raw >> (width - 1)), bool(right_raw >> (width - 1))
    if left_kind == right_kind == "zero":
        order = 0
    elif left_sign != right_sign:
        order = -1 if left_sign else 1
    else:
        order = (left_raw > right_raw) - (left_raw < right_raw)
        if left_sign:
            order = -order
    return {"eq": order == 0, "ne": order != 0, "lt": order < 0, "le": order <= 0, "gt": order > 0, "ge": order >= 0}[opcode]


def predicate(width: int, opcode: str, bits: str) -> bool:
    raw = validate_bits(width, bits)
    kind = _kind(width, raw)
    if opcode == "is-sign-negative":
        return bool(raw >> (width - 1))
    if opcode == "is-finite":
        return kind not in ("nan", "infinity")
    names = {"is-nan": "nan", "is-infinite": "infinity", "is-normal": "normal", "is-subnormal": "subnormal", "is-zero": "zero"}
    if opcode not in names:
        raise ValueError("unsupported floating predicate")
    return kind == names[opcode]


def convert_width(source_width: int, target_width: int, bits: str) -> str:
    _format(target_width)
    raw = validate_bits(source_width, bits)
    kind = _kind(source_width, raw)
    if kind == "nan":
        return _nan(target_width)
    sign = bool(raw >> (source_width - 1))
    if kind == "infinity":
        return _signed_special(target_width, sign, infinity=True)
    return _rounded_bits(target_width, _ratio(source_width, raw), sign)


def from_integer(width: int, value: int) -> str:
    _format(width)
    if isinstance(value, bool) or not isinstance(value, int) or not -(1 << 127) <= value < (1 << 128):
        raise ValueError("expected integer in supported 128-bit range")
    return _rounded_bits(width, Fraction(value))


def to_integer(width: int, bits: str, signed: bool, integer_width: int) -> int:
    if not isinstance(signed, bool) or isinstance(integer_width, bool) or integer_width not in (8, 16, 32, 64, 128):
        raise ValueError("invalid integer target")
    raw = validate_bits(width, bits)
    if _kind(width, raw) in ("nan", "infinity"):
        raise ValueError("nonfinite integer conversion")
    value = int(_ratio(width, raw))  # exact truncation toward zero
    lower = -(1 << (integer_width - 1)) if signed else 0
    upper = (1 << (integer_width - int(signed))) - 1
    if not lower <= value <= upper:
        raise ValueError("integer conversion overflow")
    return value


def from_decimal(width: int, text: str) -> str:
    """Bounded ASCII decimal parsing; one exact rational rounding, no host float."""
    _format(width)
    if not isinstance(text, str) or len(text) > 128 or not re.fullmatch(r'-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]*))?', text):
        raise ValueError("invalid bounded decimal literal")
    mantissa, *exponent = re.split('[eE]', text)
    power = int(exponent[0]) if exponent else 0
    if abs(power) > 5000:
        raise ValueError("decimal exponent exceeds 5000")
    fraction = len(mantissa.split('.')[1]) if '.' in mantissa else 0
    coefficient = int(mantissa.replace('.', ''))
    power -= fraction
    value = Fraction(coefficient * 10**power) if power >= 0 else Fraction(coefficient, 10**-power)
    return _rounded_bits(width, value, text.startswith('-'))
