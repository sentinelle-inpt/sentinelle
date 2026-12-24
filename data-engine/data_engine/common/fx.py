"""Dated currency conversion. A pure lookup: loading and importing rates is the backend's job.

Every conversion says which rate was used, of which day and from which source. Without a rate that is
recent enough, the answer is None and the values are not compared.
"""
from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from sentinelle_contracts import FxRate


@dataclass(frozen=True)
class Conversion:
    amount: float
    rate: float
    rate_date: date
    source: str


class FxTable:
    def __init__(self, rates: Iterable[FxRate] = (), max_age_days: int = 10) -> None:
        self.max_age = max_age_days
        self._by_pair: dict[tuple[str, str], list[FxRate]] = defaultdict(list)
        for r in sorted(rates, key=lambda r: r.day):
            self._by_pair[r.base, r.quote].append(r)
            self._by_pair[r.quote, r.base].append(FxRate(day=r.day, base=r.quote, quote=r.base, rate=1 / r.rate, source=r.source))
        self._currencies = {c for pair in self._by_pair for c in pair}

    def _find(self, base: str, quote: str, on: date) -> FxRate | None:
        rates = self._by_pair.get((base, quote), [])
        i = bisect_right([r.day for r in rates], on)
        found = rates[i - 1] if i else None
        return found if found and (on - found.day).days <= self.max_age else None

    def convert(self, amount: float, base: str, quote: str, on: date) -> Conversion | None:
        if base == quote:
            return Conversion(amount, 1.0, on, "same currency")
        if direct := self._find(base, quote, on):
            return Conversion(amount * direct.rate, direct.rate, direct.day, direct.source)
        for via in sorted(self._currencies - {base, quote}):          # e.g. USD -> EUR -> MAD
            a, b = self._find(base, via, on), self._find(via, quote, on)
            if a and b:
                rate = a.rate * b.rate
                source = " and ".join(dict.fromkeys([a.source, b.source]))
                return Conversion(amount * rate, rate, min(a.day, b.day), f"{source}, through {via}")
        return None
