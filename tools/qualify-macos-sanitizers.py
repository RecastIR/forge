"""Exercise each sanitizer runtime with the selected Xcode and deployment target."""

import json
from pathlib import Path
import subprocess
import sys


def observe(executable, folder):
    with subprocess.Popen([executable], stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        try:
            stdout, stderr = process.communicate(timeout=20)
            status = "passed" if process.returncode == 0 and stdout == b"entered main\n" and not stderr else "failed"
        except subprocess.TimeoutExpired:
            status = "timeout"
            sample = folder / f"{executable.name}-sample.txt"
            try:
                subprocess.run(["/usr/bin/sample", str(process.pid), "1", "-file", sample], timeout=10)
            except (OSError, subprocess.TimeoutExpired) as error:
                print(f"Could not sample {executable.name}: {error}", flush=True)
            finally:
                process.kill()
                stdout, stderr = process.communicate()
    return dict(status=status, exit=process.returncode, stdout=stdout.decode(errors="replace"),
                stderr=stderr.decode(errors="replace"))


def main(folder):
    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "probe.c"
    # write(2) makes entry into main visible even if the exit handlers stall.
    source.write_text('#include <unistd.h>\nint main(void) { return write(1, "entered main\\n", 13) == 13 ? 0 : 1; }\n')
    results = {}
    for mode in ("plain", "undefined", "address", "address,undefined"):
        binary = folder / mode.replace(",", "-")
        flags = [] if mode == "plain" else [f"-fsanitize={mode}"]
        try:
            subprocess.run(["xcrun", "clang", "-mmacosx-version-min=15.0", *flags, source, "-o", binary],
                           check=True, timeout=60)
            subprocess.run(["xcrun", "vtool", "-show-build", binary], check=True, timeout=20)
            subprocess.run(["otool", "-L", binary], check=True, timeout=20)
            results[mode] = observe(binary, folder)
        except (OSError, subprocess.SubprocessError) as error:
            results[mode] = dict(status="error", diagnostic=str(error))
        print(f"{mode}: {results[mode]}", flush=True)
        (folder / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    return any(result["status"] != "passed" for result in results.values())


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
