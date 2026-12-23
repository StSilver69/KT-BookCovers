"""Единая точка запуска. По умолчанию быстрый офлайн-конвейер."""
import argparse
import importlib
import sys
import time

STAGES = {
    "sources": "src.check_sources",
    "api": "src.collect_api",
    "html": "src.parse_html",
    "media": "src.collect_images",
    "process": "src.process_dataset",
    "verify": "src.verify_dataset",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stages", nargs="+", choices=tuple(STAGES), default=["media", "process", "verify"])
    parser.add_argument("--live", action="store_true", help="Разрешить небольшую сетевую демонстрацию sources/api/html.")
    args = parser.parse_args()
    start = time.perf_counter()
    for stage in args.stages:
        print(f"\n=== {stage.upper()} ===", flush=True)
        try:
            module = importlib.import_module(STAGES[stage])
            if stage in {"sources", "api", "html"}:
                module.main(live=args.live)
            else:
                module.main()
        except (OSError, ValueError, RuntimeError, ImportError) as exc:
            print(f"\nЭтап {stage} остановлен: {exc}", file=sys.stderr)
            return 1
    print(f"\nВыполнено за {time.perf_counter()-start:.2f} с.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
