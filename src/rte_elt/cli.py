import argparse
import logging
from datetime import date

from rte_elt.ingest import backfill, ingest_incremental
from rte_elt.source import DATASETS


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(prog="rte_elt")
    sub = parser.add_subparsers(dest="command", required=True)
    inc = sub.add_parser("incremental", help="load what is new or corrected since the last run")
    inc.add_argument("--dataset", choices=[*DATASETS, "all"], default="all")
    back = sub.add_parser("backfill", help="load the consolidated history, one year at a time")
    back.add_argument("--from-year", type=int, required=True)
    back.add_argument("--to-year", type=int, default=date.today().year)
    args = parser.parse_args()

    if args.command == "incremental":
        for dataset in DATASETS if args.dataset == "all" else [args.dataset]:
            ingest_incremental(dataset)
    else:
        backfill(args.from_year, args.to_year)


if __name__ == "__main__":
    main()
