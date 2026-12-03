from .report import write_reports
from .scanner import collect


def main() -> None:
    items = collect()
    md, js = write_reports(items)
    print(f"Found {len(items)} candidate opportunities.")
    print(f"Markdown report: {md}")
    print(f"JSON report: {js}")


if __name__ == "__main__":
    main()
