"""Does a built program run at all? For macOS and Windows. python3 tests/smoke.py path/to/PixelPet: starts it, asks it for its state, starts it again, ends it."""
import os
import subprocess
import sys
import tempfile
import time

program = sys.argv[1]
env = {**os.environ, "XDG_CONFIG_HOME": tempfile.mkdtemp()}
pet = subprocess.Popen([program], env=env)
try:
    end = time.monotonic() + 60
    while subprocess.run([program, "--tell", "status"], env=env, timeout=30).returncode:
        assert pet.poll() is None, f"ended with {pet.returncode}"
        assert time.monotonic() < end, "does not answer"
        time.sleep(1)
    time.sleep(5)
    assert pet.poll() is None, f"ended with {pet.returncode}"
    again = subprocess.run([program], env=env, timeout=30).returncode
    assert again == 1, f"a second start ended with {again}"
    assert subprocess.run([program, "--tell", "status"], env=env, timeout=30).returncode == 0, "silent after a second start"
finally:
    pet.kill()
print("ok")
