import argparse
import asyncio
import logging
import os
import shutil
from pathlib import Path
from typing import Optional


def ext_folder(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    if not ext:
        return "_noext"
    return ext


def unique_dest(dest_dir: Path, name: str) -> Path:
    candidate = dest_dir / name
    if not candidate.exists():
        return candidate
    stem, suffix = os.path.splitext(name)
    i = 1
    while True:
        cand = dest_dir / f"{stem} ({i}){suffix}"
        if not cand.exists():
            return cand
        i += 1


async def ensure_dir(path: Path) -> None:
    await asyncio.to_thread(path.mkdir, parents=True, exist_ok=True)


async def copy_one(src: Path, out_root: Path, dry_run: bool = False) -> Optional[Path]:
    try:
        sub = ext_folder(src)
        target_dir = out_root / sub
        if not dry_run:
            await ensure_dir(target_dir)
        dest = unique_dest(target_dir, src.name)

        if dry_run:
            logging.info("[DRY RUN] %s  ->  %s", src, dest)
            return dest

        await asyncio.to_thread(shutil.copy2, src, dest)
        logging.info("Copied: %s  ->  %s", src, dest)
        return dest
    except Exception as e:
        logging.exception("Failed to copy %s: %s", src, e)
        return None


async def read_folder(src_root: Path,
                      out_root: Path,
                      workers: int = 100,
                      dry_run: bool = False) -> None:

    sem = asyncio.Semaphore(max(1, workers))
    tasks = []

    async def _guarded_copy(p: Path):
        async with sem:
            await copy_one(p, out_root, dry_run=dry_run)

    for root, _, files in os.walk(src_root):
        for name in files:
            p = Path(root) / name
            tasks.append(asyncio.create_task(_guarded_copy(p)))

    if not tasks:
        logging.warning("У вихідній папці файлів не знайдено.")
        return

    await asyncio.gather(*tasks)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Асинхронне сортування файлів за розширенням."
    )
    p.add_argument("source", help="Вихідна папка з файлами")
    p.add_argument("output", help="Цільова папка (буде створена за потреби)")
    p.add_argument("--workers", type=int, default=100,
                   help="Кількість одночасних копіювань (default: 100)")
    p.add_argument("--dry-run", action="store_true",
                   help="Лише показати, що буде скопійовано (без фактичного копіювання)")
    p.add_argument("--log-level", default="INFO",
                   choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                   help="Рівень логування (default: INFO)")
    return p.parse_args()


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level),
        format="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%H:%M:%S",
    )


def main() -> None:
    args = parse_args()
    setup_logging(args.log_level)

    src = Path(args.source).resolve()
    dst = Path(args.output).resolve()

    if not src.exists() or not src.is_dir():
        logging.error("Вихідна папка не існує або це не папка: %s", src)
        raise SystemExit(1)

    logging.info("Source: %s", src)
    logging.info("Output: %s", dst)
    logging.info("Workers: %s | Dry-run: %s", args.workers, args.dry_run)

    try:
        asyncio.run(read_folder(src, dst, workers=args.workers, dry_run=args.dry_run))
        logging.info("Готово")
    except KeyboardInterrupt:
        logging.warning("Перервано користувачем.")
    except Exception:
        logging.exception("Непередбачена помилка.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
