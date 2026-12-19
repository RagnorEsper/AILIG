"""Scalar workloads on one little-endian word. Inputs are validated by the runner."""
import sys

MASK = 2**64 - 1


def number(text):
    return ((text & 255) - 48) * 10 + ((text >> 8) & 255) - 48


def run(task, word, state):
    if task == "expr":
        state = (state + number(word)) & MASK
        for shift in (16, 40):
            op = (word >> shift) & 255
            right = number(word >> (shift + 8))
            if op == 43:
                state += right
            elif op == 45:
                state -= right
            else:
                state *= right
            state &= MASK
        return state
    for _ in range(8):
        byte = word & 255
        word >>= 8
        if task == "vm":
            op, operand = byte & 3, byte >> 2
            if op == 0:
                state += operand
            elif op == 1:
                state ^= operand
            elif op == 2:
                state *= operand
            else:
                state -= operand
            state &= MASK
        elif task == "rle":
            if state & 15 == byte:
                state += 16
            else:
                state = (state << 8) | 16 | byte
        elif task == "store":
            offset, value = (byte & 7) * 8, byte >> 3
            if value == 31:
                value = ((state >> offset) + 1) & 255
            state = (state & ~(255 << offset)) | (value << offset)
        else:
            raise ValueError(task)
    return state


if __name__ == "__main__":
    task, current, checksum = sys.argv[1], int(sys.argv[2]), 0
    for item in sys.argv[3:]:
        current = run(task, int(item), 0 if task == "rle" else current)
        checksum = (checksum * 257 + current) & MASK
    print(checksum)
