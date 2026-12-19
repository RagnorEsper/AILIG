"""Produce installed memory cases from the independent Python simulators."""
import json
from pathlib import Path

from ailig import device_memory_0_4, dma_memory_0_4, mmu_memory_0_4
from ailig.canonical import canonical_hash

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'conformance/installed_memory_0_4.json'
MODELS = {
    'device': ('device_trace', device_memory_0_4.execute),
    'dma': ('dma_trace', dma_memory_0_4.execute),
    'dma-irq': ('dma_irq', dma_memory_0_4.execute_irq),
    'dma-queues': ('dma_queues', dma_memory_0_4.execute_queues),
    'mmu': ('mmu', mmu_memory_0_4.execute),
}


def generate():
    cases = {}

    def add(model, name, path='', value=None, reject=False):
        stem, execute = MODELS[model]
        program = json.loads((ROOT / f'examples/m5_{stem}.json').read_bytes())
        steps = [int(k) if k.isdigit() else k for k in path.split('.') if k]
        if steps:
            node = program
            for key in steps[:-1]:
                node = node[key]
            if steps[-1] not in node:
                raise KeyError(path)
            node[steps[-1]] = value
        try:
            receipt = execute(program)
        except ValueError:
            if not reject:
                raise
            digest = None
        else:
            if reject:
                raise ValueError(f'unexpected acceptance: {name}')
            digest = canonical_hash(receipt)
        cases[model + '/' + name] = dict(example=stem, path=steps, value=value,
                                         input_sha256=canonical_hash(program), receipt=digest)

    for model in MODELS:
        add(model, 'base')
    for model, path, bits in [('device', 'operations.0.value', 32), ('dma', 'operations.0.value', 16),
                              ('dma-irq', 'dma.operations.0.value', 16),
                              ('dma-queues', 'queues.1.dma.operations.0.value', 16),
                              ('mmu', 'operations.2.value', 8)]:
        for value in (0, 1, 2 ** (bits - 1), 2 ** bits - 1):
            add(model, str(value), path, value)
        add(model, 'overflow', path, 2 ** bits, True)
        add(model, 'boolean', path, True, True)
    for model, name, path, value in [
        ('device', 'authority', 'operations.0.authority', 'memory.volatile-read'),
        ('device', 'alignment', 'operations.0.offset', 1),
        ('dma', 'epoch', 'operations.0.epoch', 1),
        ('dma', 'direction', 'direction', 'to-device'),
        ('dma-irq', 'ack', 'timeline.10.vector', 41),
        ('dma-irq', 'latency', 'latency', 0),
        ('dma-queues', 'duplicate', 'queues.1.vector', 40),
        ('dma-queues', 'unknown', 'timeline.0.vector', 99),
        ('mmu', 'rights', 'operations.0.rights', 'rwx'),
        ('mmu', 'token', 'operations.7.token', 2),
    ]:
        add(model, name, path, value, True)
    return dict(schema='ailig.installed-memory/0.4', cases=cases)


if __name__ == '__main__':
    OUTPUT.write_bytes((json.dumps(generate(), indent=2) + '\n').encode())
