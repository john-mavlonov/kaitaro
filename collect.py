import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent

def collect(paths):
    with tempfile.TemporaryDirectory() as temp:
        report = Path(temp)
        def record(name, arguments, script=None):
            output = subprocess.run(
                ["docker", "compose", *arguments], cwd=ROOT, input=script,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20,
            )
            (report / name).write_bytes(
                f"exit={output.returncode}\n".encode() + output.stdout
            )
        record("containers.txt", ["ps", "-a"])
        record("php.txt", ["exec", "-T", "tracker", "php", "-d", "zend_extension=/loader.so", "-v"])
        probe = (ROOT / "probe.php").read_bytes()
        for idx, path in enumerate(paths):
            for profile, agent in (
                ("desktop", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0"),
                ("mobile", "Mozilla/5.0 (Linux; Android 13) Chrome/120.0 Mobile"),
            ):
                record(f"response-{idx}-{profile}.txt",
                       ["exec", "-T", "tracker", "php", "/dev/stdin", path, agent], probe)
        record("container.log", ["logs", "--no-color", "--tail", "2000", "tracker"])
        log_dir = report / "app-logs"
        subprocess.run(["docker", "compose", "cp", "tracker:/app/var/log", str(log_dir)],
                       cwd=ROOT, check=False, timeout=20)
        manifest = ROOT / ".lab/manifest.json"
        if manifest.is_file():
            shutil.copyfile(manifest, report / "manifest.json")
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        archive = ROOT / f"kaitaro-logs-{timestamp}.zip"
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as output:
            for path in sorted(report.rglob("*")):
                if path.is_file() and not path.is_symlink() and path.stat().st_size <= 16_000_000:
                    output.write(path, path.relative_to(report))
        print(archive)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="*", default=["/", "/admin/", "/gateway.php"])
    args = parser.parse_args()
    if any(not p.startswith("/") or p.startswith("//") or any(ord(c) < 32 for c in p)
           for p in args.paths):
        parser.error("Use local paths starting with one slash.")
    collect(args.paths)
