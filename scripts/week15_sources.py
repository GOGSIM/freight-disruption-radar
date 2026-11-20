"""Package and retrieve the pinned W15 EU demonstration inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from etl.manifest import DataPackManifest, load_manifest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data/packs/eu-nl-de-be-2024"
SPEC_PATH = ROOT / "contracts/data-packs/eu-nl-de-be-2024/demo-archive.json"
RAW_DIR = ROOT / "data/raw/week-10-eu"
ARCHIVE_PATH = ROOT / "data/processed/w15-eu-sources.zip"
FILES = {
    "countries-2024.geojson": ROOT / "contracts/data-packs/eu-nl-de-be-2024/boundaries.json",
    "eurostat-road-go-cta-gtt-2024-gt01-gt04.json": PACK / "manifest.yaml",
    "gdacs-floods-2024-jul09-jul24.json": PACK / "gdacs-manifest.yaml",
}


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def source_identity(manifest_path: Path) -> tuple[int, str]:
    if manifest_path.suffix == ".json":
        manifest = DataPackManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    else:
        manifest = load_manifest(manifest_path)
    source = manifest.sources[0]
    return source.file_size, source.sha256


def checked_bytes(name: str, content: bytes) -> bytes:
    size, digest = source_identity(FILES[name])
    if len(content) != size or sha256(content) != digest:
        raise ValueError(f"{name}: bytes differ from the pinned source manifest")
    return content


def package(destination: Path = ARCHIVE_PATH) -> tuple[str, int]:
    """Build a deterministic ZIP for a versioned GitHub release asset."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(FILES):
            content = checked_bytes(name, (RAW_DIR / name).read_bytes())
            info = zipfile.ZipInfo(name, date_time=(2024, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            archive.writestr(info, content)
    content = destination.read_bytes()
    return sha256(content), len(content)


def verified_archive(path: Path, digest: str) -> dict[str, bytes]:
    content = path.read_bytes()
    if sha256(content) != digest:
        raise ValueError("W15 archive SHA-256 differs from the published digest")
    with zipfile.ZipFile(path) as archive:
        if sorted(archive.namelist()) != sorted(FILES):
            raise ValueError("W15 archive has unexpected or missing members")
        return {name: checked_bytes(name, archive.read(name)) for name in FILES}


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected and urlsplit(newurl).netloc != urlsplit(req.full_url).netloc:
            redirected.remove_header("Authorization")
        return redirected


def download(spec: dict[str, object]) -> bytes:
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
        opener = urllib.request.build_opener(_SafeRedirect())
        release_request = urllib.request.Request(str(spec["release_api_url"]), headers=headers)
        with opener.open(release_request, timeout=30) as response:
            release = json.load(response)
        asset = next(
            (item for item in release["assets"] if item["name"] == spec["asset_name"]), None
        )
        if asset is None:
            raise ValueError("W15 release exists but the named source asset is missing")
        if asset["size"] != spec["file_size"]:
            raise ValueError("W15 release asset size differs from the manifest")
        if asset.get("digest") and asset["digest"] != "sha256:" + str(spec["sha256"]):
            raise ValueError("W15 release asset digest differs from the manifest")
        request = urllib.request.Request(
            asset["url"], headers={**headers, "Accept": "application/octet-stream"}
        )
        with opener.open(request, timeout=120) as response:
            return response.read()
    try:
        with urllib.request.urlopen(str(spec["url"]), timeout=120) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 404):
            raise RuntimeError(
                "W15 release asset is unavailable; for a private repository set GITHUB_TOKEN "
                "with Contents read access"
            ) from exc
        raise


def acquire(*, archive_path: Path | None = None) -> dict[str, str]:
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    digest = spec["sha256"]
    if archive_path is None and all((RAW_DIR / name).exists() for name in FILES):
        try:
            for name in FILES:
                checked_bytes(name, (RAW_DIR / name).read_bytes())
        except ValueError:
            pass
        else:
            return {"archive_sha256": digest, "source": "verified local inputs"}
    path = archive_path or ARCHIVE_PATH
    if not path.exists():
        if archive_path is not None:
            raise FileNotFoundError(path)
        content = download(spec)
        if len(content) != spec["file_size"] or sha256(content) != digest:
            raise ValueError("Downloaded W15 archive differs from the published size/SHA-256")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    members = verified_archive(path, digest)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name, content in members.items():
        target = RAW_DIR / name
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(target)
    return {"archive_sha256": digest, "source": str(path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("package", "acquire"))
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if args.action == "package":
        digest, size = package(args.archive or ARCHIVE_PATH)
        print(json.dumps({"sha256": digest, "file_size": size}, sort_keys=True))
    else:
        print(json.dumps(acquire(archive_path=args.archive), sort_keys=True))


if __name__ == "__main__":
    main()
