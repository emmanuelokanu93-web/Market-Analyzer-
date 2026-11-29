from __future__ import annotations

from market_data.world_bank_metals import fetch_monthly_metals_history
from market_data.world_bank_macro import DEFAULT_INDICATORS, fetch_macro_history


def main() -> int:
    metals = fetch_monthly_metals_history()
    available_metals = set(metals["instrument"].unique())
    required_metals = {"XAU", "XAG"}
    if not required_metals.issubset(available_metals):
        raise RuntimeError(
            "World Bank workbook did not provide both gold and silver: "
            + ", ".join(sorted(available_metals))
        )

    macro = fetch_macro_history()
    available_indicators = set(macro["indicator_code"].unique())
    required_indicators = set(DEFAULT_INDICATORS)
    missing_indicators = required_indicators - available_indicators
    if missing_indicators:
        raise RuntimeError(
            "World Bank API did not provide all requested indicators: "
            + ", ".join(sorted(missing_indicators))
        )

    print(
        "World Bank source integration passed | "
        f"metals rows={len(metals)} | "
        f"metals latest month={metals['date'].max():%Y-%m} | "
        f"macro rows={len(macro)} | "
        f"macro countries={','.join(sorted(macro['country_code'].unique()))} | "
        f"macro indicators={len(available_indicators)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
