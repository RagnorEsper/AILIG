"""Linux launcher that applies limits before replacing itself with the worker."""
import os
import resource
import sys


def main():
    memory, cpu = map(int, sys.argv[1:3])
    executable = sys.argv[3]
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    os.execv(executable, [executable])


if __name__ == "__main__":
    main()
