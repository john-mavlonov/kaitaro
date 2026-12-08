import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import secrets
import shutil
import stat
import tempfile
import zipfile

PACKAGE = "Kaitaro/Keitaro TDS 8/Keitaro_8.3.6_fix.zip"
EXPECTED = "5816ff6f198ea53d49069c023253ab0a56954a60dd36d5143d92d42602c5746d"
EXCLUDED = (
    "lander", "var/cache", "var/log", "var/license", "var/install.lock", "database.sql",
    "application/config/config.ini.php", "run", "install.php", "Инструкция.txt",
)

def prepare(archive):
    work = Path(__file__).resolve().parent / ".lab-v8"
    if work.exists():
        raise SystemExit("Move the existing .lab-v8 directory before preparing a clean copy.")
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != EXPECTED:
        raise SystemExit("The archive does not match the reviewed Kaitaro.zip.")
    removed = []
    seen = set()
    with tempfile.TemporaryDirectory(dir=work.parent) as temp:
        stage = Path(temp) / "stage"
        app = stage / "app"
        app.mkdir(parents=True)
        with zipfile.ZipFile(archive) as outer:
            package = outer.read(PACKAGE)
        with zipfile.ZipFile(io.BytesIO(package)) as source:
            for entry in source.infolist():
                if entry.is_dir():
                    continue
                relative = entry.filename
                path = PurePosixPath(relative)
                if (path.is_absolute() or ".." in path.parts or "\\" in relative
                        or path in seen or stat.S_ISLNK(entry.external_attr >> 16)):
                    raise SystemExit(f"Unsafe archive entry: {relative}")
                seen.add(path)
                if any(relative == item or relative.startswith(item + "/") for item in EXCLUDED):
                    removed.append(relative)
                    continue
                dest = app.joinpath(*path.parts)
                dest.parent.mkdir(parents=True, exist_ok=True)
                with source.open(entry) as reader, dest.open("xb") as writer:
                    shutil.copyfileobj(reader, writer)
        if "'8.3.6'" not in (app / "version.php").read_text():
            raise SystemExit("Unexpected tracker version.")
        config = app / "application/config/config.ini.php"
        template = config.with_name("config.ini.sample").read_text()
        replacements = {
            "host": "127.0.0.1", "login": "lab", "password": secrets.token_hex(16),
            "dbname": "lab", "prefix": "keitaro_", "salt": secrets.token_hex(24),
            "resolve_method": "server",
        }
        for key, value in replacements.items():
            template = template.replace(f"#{key}#", value)
        config.write_text(template)
        for directory in ("cache", "log"):
            (app / "var" / directory).mkdir(parents=True, exist_ok=True)
        manifest = {
            "version": "8.3.6",
            "archive_sha256": digest,
            "package_sha256": hashlib.sha256(package).hexdigest(),
            "excluded": sorted(removed),
        }
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        stage.rename(work)
    print(f"Prepared {len(seen) - len(removed)} files. Excluded {len(removed)}.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    prepare(parser.parse_args().archive)
