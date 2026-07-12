"""Command-line entry point for the sample project."""

from calculator import add, divide
from text_utils import title_case_words


def build_report(title: str, numbers: list[float]) -> str:
    """Build a short calculation report."""

    total = 0.0
    for number in numbers:
        total = add(total, number)

    average = divide(total, len(numbers)) if numbers else 0.0
    return f"{title_case_words(title)}: total={total}, average={average}"


def main() -> None:
    """Print a sample report."""

    print(build_report("quarterly revenue", [10.0, 20.0, 30.0]))


if __name__ == "__main__":
    main()
