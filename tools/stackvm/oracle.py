"""Small bytecode machine, independent list-based reference."""
from random import Random


def model(program):
    stack = []
    pc = 0
    status = 6
    for _ in range(32):
        if pc >= len(program):
            status = 5
            break
        ins = program[pc]
        if ins == 0:
            status = 1
            break
        if ins not in (32,48,64,80,128,144) and ins >> 4 not in (1,6,7):
            status = 2
            break
        if ins >> 4 in (6,7) and ins % 16 >= len(program):
            status = 5
            break
        if ins in (32,48) or ins >> 4 == 7:
            if not stack:
                status = 3
                break
        if ins in (64,80,128,144) and len(stack) < 2:
            status = 3
            break
        if (ins == 48 or ins >> 4 == 1) and len(stack) == 6:
            status = 4
            break
        pc += 1
        if ins >> 4 == 1:
            stack.append(ins % 16)
        elif ins == 32:
            stack.pop()
        elif ins == 48:
            stack.append(stack[-1])
        elif ins >> 4 == 6:
            pc = ins % 16
        elif ins >> 4 == 7:
            if stack.pop() == 0:
                pc = ins % 16
        elif ins == 128:
            stack[-2:] = stack[-2:][::-1]
        else:
            b, a = stack.pop(), stack.pop()
            stack.append({64:a+b,80:a-b,144:a*b}[ins] % 256)
    packed = int.from_bytes(bytes([1,*stack]),"big")
    return status << 60 | pc << 56 | packed


def vectors(seed):
    codes = ["", "00","10","60","6100","6200","7000","7f00","10730000","11730000",
             "13307511506100","1f307511506100","10115000","1f1f90309000",
             "1112805000","11122000","1011121314151600","1011121314153000",
             "106200","116f00","116100","1011121314152000","11ff00"]
    programs = [bytes.fromhex(s) for s in codes]
    programs += [bytes([op,0]) for op in range(256)]
    rng = Random(seed)
    ops = [*range(16,32),32,48,64,80,128,144,*range(96,104),*range(112,120)]
    for _ in range(48):
        programs.append(bytes([rng.randrange(16,32),rng.randrange(16,32),*rng.choices(ops,k=5),0]))
    return [[p.hex(),model(p)] for p in dict.fromkeys(programs)]
