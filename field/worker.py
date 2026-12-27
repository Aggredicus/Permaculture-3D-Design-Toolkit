"""Bounded Linux child process. Only the fixed project interpreter runs here."""
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

from .project import run, MAX_BYTES
sys.stdout.buffer.write(run(sys.stdin.buffer.read(MAX_BYTES+1), sys.argv[1]))
