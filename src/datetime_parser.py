from datetime import datetime


def parse_datetime(date_input: str) -> datetime:
    """
    Parse flexible date input formats.

    Supports:
    - Single number: day (uses current year/month)
    - Two numbers: month and day (uses current year)
    - Three numbers: four-digit year, month, day
    - Delimiters: -, /, .

    Args:
        date_input (str): Date string to parse

    Returns:
        datetime: Parsed datetime object

    Raises:
        ValueError: If date format is invalid

    Examples:
        parse_date("15")           -> 2025-12-15 (current year/month)
        parse_date("3-15")         -> 2025-03-15 (current year)
        parse_date("2024-12-25")   -> 2024-12-25
        parse_date("2024/6/15")    -> 2024-06-15
    """

    if not date_input or not date_input.strip():
        raise ValueError("Date input empty")

    date_input = date_input.strip()

    for delim in ["/", ".", " "]:
        date_input = date_input.replace(delim, "-")

    parts = date_input.split("-")

    now = datetime.now()
    curr_year = now.year
    curr_month = now.month

    try:
        match len(parts):
            case 1:
                day = int(parts[0])
                return datetime(curr_year, curr_month, day)

            case 2:
                month = int(parts[0])
                day = int(parts[1])
                return datetime(curr_year, month, day)

            case 3:
                year = int(parts[0])
                month = int(parts[1])
                day = int(parts[2])

                # Shorter years are ambiguous: 16/12/26 could be 2016 or 2026
                if not 1000 <= year <= 9999:
                    raise ValueError(f"Invalid year: {year}")

                return datetime(year, month, day)

            case _:
                raise ValueError(f"Invalid date format: {date_input}")

    except (ValueError, TypeError, OverflowError) as e:
        raise ValueError(
            f"Invalid date: {date_input}. Use formats like YYYY-MM-DD, MM-DD, or DD"
        ) from e
