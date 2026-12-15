"""Extract image files from multiple ZIP archives into a destination folder."""

from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

DEFAULT_SOURCE_DIR = Path(r"Z:\gbsta")
DEFAULT_DEST_DIR = Path(r"D:\GBSTAImgs")

IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".bmp",
    ".webp",
    ".tiff",
    ".tif",
    ".svg",
    ".heic",
    ".heif",
    ".avif",
    ".ico",
}


def is_image_entry(entry_name: str) -> bool:
    """Return True if a ZIP entry path points to a valid image file."""
    path = Path(entry_name)
    if any(part == "__MACOSX" for part in path.parts):
        return False
    if path.name.startswith("._"):
        return False
    return path.suffix.lower() in IMAGE_EXTENSIONS


def resolve_destination_path(
    dest_dir: Path,
    filename: str,
    on_conflict: str,
) -> Path | None:
    """Resolve the output file path according to the conflict strategy."""
    target = dest_dir / filename
    if not target.exists():
        return target

    if on_conflict == "overwrite":
        return target
    if on_conflict == "skip":
        return None

    stem = target.stem
    suffix = target.suffix
    counter = 1
    while True:
        candidate = dest_dir / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def extract_images_from_zips(
    source_dir: Path,
    dest_dir: Path,
    *,
    recursive: bool = False,
    by_zip: bool = False,
    on_conflict: str = "rename",
    dry_run: bool = False,
) -> dict[str, int]:
    """Scan source_dir for ZIP files and copy all image files to dest_dir."""
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Source folder does not exist: {source_dir}")

    pattern = "**/*.zip" if recursive else "*.zip"
    zip_files = sorted(
        p for p in source_dir.glob(pattern) if p.is_file()
    )

    stats = {
        "zips_found": len(zip_files),
        "zips_failed": 0,
        "images_copied": 0,
        "images_skipped": 0,
    }

    if not zip_files:
        print(f"No .zip files found in: {source_dir}")
        return stats

    if not dry_run:
        dest_dir.mkdir(parents=True, exist_ok=True)

    for zip_path in zip_files:
        target_dir = dest_dir / zip_path.stem if by_zip else dest_dir
        print(f"Processing: {zip_path.name}")

        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                for info in zf.infolist():
                    if info.is_dir() or not is_image_entry(info.filename):
                        continue

                    image_name = Path(info.filename).name
                    if not image_name:
                        continue

                    if not dry_run:
                        target_dir.mkdir(parents=True, exist_ok=True)

                    out_path = resolve_destination_path(target_dir, image_name, on_conflict)
                    if out_path is None:
                        stats["images_skipped"] += 1
                        continue

                    if dry_run:
                        print(f"  [DRY RUN] Would copy {info.filename} -> {out_path}")
                    else:
                        with zf.open(info, "r") as src, out_path.open("wb") as dst:
                            shutil.copyfileobj(src, dst)

                    stats["images_copied"] += 1
        except (zipfile.BadZipFile, OSError) as exc:
            stats["zips_failed"] += 1
            print(f"  [ERROR] Failed to read {zip_path.name}: {exc}")

    return stats


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Copy all images from multiple ZIP files in a folder to a destination folder."
    )
    parser.add_argument(
        "source",
        nargs="?",
        default=str(DEFAULT_SOURCE_DIR),
        help=f"Folder containing the .zip files (default: {DEFAULT_SOURCE_DIR}).",
    )
    parser.add_argument(
        "destination",
        nargs="?",
        default=str(DEFAULT_DEST_DIR),
        help=f"Destination folder where images will be copied (default: {DEFAULT_DEST_DIR}).",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Also search subfolders of the source folder for .zip files.",
    )
    parser.add_argument(
        "--by-zip",
        action="store_true",
        help="Put extracted images into a subfolder named after each .zip file.",
    )
    parser.add_argument(
        "--on-conflict",
        choices=["rename", "skip", "overwrite"],
        default="rename",
        help="What to do if an image with the same filename already exists (default: rename).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be copied without writing any files.",
    )
    return parser.parse_args()


def clean_path_input(raw: str) -> Path:
    return Path(raw.strip().strip('"').strip("'")).expanduser()


def main() -> int:
    args = parse_args()

    source_dir = clean_path_input(args.source)
    dest_dir = clean_path_input(args.destination)

    print(f"Source folder     : {source_dir}")
    print(f"Destination folder: {dest_dir}")

    try:
        stats = extract_images_from_zips(
            source_dir,
            dest_dir,
            recursive=args.recursive,
            by_zip=args.by_zip,
            on_conflict=args.on_conflict,
            dry_run=args.dry_run,
        )
    except FileNotFoundError as exc:
        print(f"Error: {exc}")
        return 1

    print("\n--- Summary ---")
    print(f"ZIP files found : {stats['zips_found']}")
    print(f"ZIP errors      : {stats['zips_failed']}")
    print(f"Images copied   : {stats['images_copied']}")
    print(f"Images skipped  : {stats['images_skipped']}")
    return 0 if stats["zips_failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
