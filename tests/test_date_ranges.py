#!/usr/bin/env python3
"""Date-range recall for both fact checkers.

A date range in English elides the repeated parts - the year, and often the
month, appear only on the LAST endpoint. Both checkers' date regexes required
month+day+year adjacent, so they saw one endpoint or none. This is what made the
FL state site's literal "Early voting period (mandatory period): October 24 - 31,
2026" read as "not stated".

Run:  python comparative/tests/test_date_ranges.py
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPOS = Path(__file__).resolve().parent.parent.parent


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


TX = load("check_facts", REPOS / "tx-county-watch" / "analysis" / "check_facts.py")
FL = load("check_consistency", REPOS / "fl-county-watch" / "scripts" / "check_consistency.py")

OCT19, OCT30 = (2026, 10, 19), (2026, 10, 30)

# (label, text, expected dates present)
RANGE_CASES = [
    ("compact, month once",      "Early voting October 19 - 30, 2026", [OCT19, OCT30]),
    ("compact, en dash",         "Early voting October 19 – 30, 2026", [OCT19, OCT30]),
    ("compact, em dash",         "Early voting October 19 — 30, 2026", [OCT19, OCT30]),
    ("month repeated",           "Early voting October 19 - October 30, 2026", [OCT19, OCT30]),
    ("word 'through'",           "Early voting October 19 through 30, 2026", [OCT19, OCT30]),
    ("word 'to'",                "Early voting October 19 to October 30, 2026", [OCT19, OCT30]),
    ("abbreviated month",        "Early voting Oct. 19 - 30, 2026", [OCT19, OCT30]),
    ("both years (regression)",  "Early voting October 19, 2026 through October 30, 2026",
     [OCT19, OCT30]),
    ("numeric range",            "Early voting 10/19 - 10/30/2026", [OCT19, OCT30]),
    ("cross-month",              "Early voting October 19 - November 1, 2026",
     [OCT19, (2026, 11, 1)]),
]

# Must NOT produce a spurious pair: two unrelated dates in separate sentences.
NEGATIVE_CASES = [
    ("separate sentences",
     "Register by October 5. Early voting ends October 30, 2026.", OCT19),
    ("single date only", "Early voting ends October 30, 2026", OCT19),
]


# --- bare dates: month + day, no year anywhere on the phrase ---------------
# "Register by October 5" is a complete claim to a human because the year is
# established elsewhere on the page. Neither checker saw it at all. The year is
# RESOLVED FROM THE TEXT, never guessed: a bare date is emitted only when the
# surrounding text pins exactly one year (or the caller supplies a hint).
BARE_CASES = [
    ("bare day, year later in text",
     "Election Day is November 3, 2026. Register by October 5.", [(2026, 10, 5)]),
    ("bare day, year earlier in text",
     "The November 3, 2026 General Election. Last day to register: October 5.",
     [(2026, 10, 5)]),
    ("bare range, year elsewhere",
     "Early voting runs October 19-30. Election Day is November 3, 2026.",
     [OCT19, OCT30]),
    ("bare cross-month range",
     "Early voting October 19 - November 1. General Election November 3, 2026.",
     [OCT19, (2026, 11, 1)]),
    ("bare with ordinal suffix",
     "General Election November 3, 2026. Register by October 5th.", [(2026, 10, 5)]),
]

# A year must never be INVENTED. No year in the text -> no date.
BARE_NEGATIVE = [
    ("no year anywhere",        "Register by October 5.", (2026, 10, 5)),
    ("no year, range",          "Early voting October 19-30.", OCT19),
    ("two years = ambiguous",
     "Archive from November 4, 2024. See the 2026 calendar. Register by October 5.",
     (2026, 10, 5)),
]


# FL only: a registration label on an earlier line (table / card layouts).
# (label, text, expected verdict for registration_deadline)
FL_LABEL_CASES = [
    ("card: label above dates",
     "Election Dates\nElection\nBook Closing Date\nElection Date\n"
     "General Election 2026\nOctober 05, 2026\nNovember 03, 2026", "matches"),
    ("table: numeric row",
     "Election\nBookclosing  Date\nElection Date\nGeneral 2026\n10/05/2026\n11/03/2026",
     "matches"),
    ("EV label closer wins",
     "Book Closing Date\nEarly Voting\nOctober 05, 2026", "not stated"),
    ("label too far above",
     "Book Closing Date\n" + "x\n" * 7 + "October 05, 2026", "not stated"),
    ("label below date (card)",
     "Dates to Remember\nSep 24, 2026\nMail Ballot Send Deadline\nOct 5, 2026\n"
     "Book Closing Date for the General Election.", "matches"),
    ("'Registration Books Close' above",
     "2026 General Election\nRegistration Books Close:\nOctober 5, 2026", "matches"),
    ("label below that has its own date",
     "October 5, 2026\nBook closing for the primary was July 20, 2026", "conflicts"),
    ("nearby wrong date is no conflict",
     "Book Closing Date\nElection Date\nGeneral 2026\nNovember 03, 2026", "not stated"),
]


def fl_reg_verdict(text):
    got = FL.extract(text, "elections")
    return FL.judge("registration_deadline", got["registration_deadline"],
                    got[FL.NEARBY_REG])[0]


# FL only: early-voting RANGE under a nearby label or on the early-voting page.
# (label, text, page_type, expected verdict for early_voting)
FL_EV_CASES = [
    ("label above, range below",
     "Early Voting Dates for 2026:\nGeneral Election:\nOctober 19th - November 1st, 2026", "elections", "matches"),
    ("ev page, no label",
     "General Election\nOctober 24-31, 2026\n8:30 AM - 4:30 PM", "early_voting", "matches"),
    ("two full dates joined",
     "Early Voting\nMonday, October 19, 2026, through Saturday, October 31, 2026", "elections", "matches"),
    ("yearless, year 4 lines up",
     "2026 General Election\nx\nEarly voting\n:\nMonday, October 19 - Sunday, November 1", "elections", "matches"),
    ("numeric range",
     "General Election Early Voting\nwhen:    10/19 - 10/31/2026    8:30am - 5:00pm", "elections", "matches"),
    ("single date by label (Leon)",
     "Deadline to Request to be Mailed a Ballot\nOctober 22, 2026\nEarly Voting", "elections", "not stated"),
    ("range outside window",
     "Early Voting\nSeptember 24 - October 1, 2026", "elections", "not stated"),
    ("yearless, two years in reach",
     "2024 results\nEarly voting\nOctober 19 - October 31\n2026 calendar", "elections", "not stated"),
]


def fl_ev_verdict(text, ptype):
    got = FL.extract(text, ptype)
    return FL.judge("early_voting", got["early_voting"], got[FL.NEARBY_EV])[0]


# FL only: polling hours under a nearby Election Day label.
# (label, text, page_type, expected verdict for poll_hours)
FL_POLL_CASES = [
    ("label above (Nassau)",
     "Election Day:\nNovember 3, 2026, 7 am - 7 pm", "elections", "matches"),
    ("label two above (St. Lucie)",
     "Election Day:\nTuesday, November 3, 2026\n7:00 a.m. \u2013 7:00 p.m.", "elections", "matches"),
    ("label after time (Citrus)",
     "POLLS OPEN\n7am - 7pm Election Day", "homepage", "matches"),
    ("'Election Date' on line (Liberty)",
     "Election Date: August 18, 2026 (7 a.m.-7 p.m.)", "elections", "matches"),
    ("EV label nearer (Hillsborough)",
     "Election Day info below\n2026 General Election Early Voting Dates\n"
     "October 19 through November 1, 2026\n7 AM to 7 PM", "elections", "not stated"),
    ("EV page, Election Day block (St. Lucie)",
     "Early Voting:\nOctober 19 - 31, 2026\n10 a.m. - 6 p.m.\nElection Day:\n"
     "Tuesday, November 3, 2026\n7:00 a.m. - 7:00 p.m.", "early_voting", "matches"),
    ("EV page, date header is no label",
     "2026 General Election - Tuesday, November 3, 2026\nDates:\nHours:\n7 am to 7 pm",
     "early_voting", "not stated"),
    ("office hours under label: no conflict",
     "Election Day\nOffice hours 8:30 a.m. - 5 p.m.", "homepage", "not stated"),
    ("label too far above",
     "Election Day:\na\nb\nc\n7 am - 7 pm", "homepage", "not stated"),
]


def fl_poll_verdict(text, ptype):
    got = FL.extract(text, ptype)
    return FL.judge("poll_hours", got["poll_hours"], got[FL.NEARBY_POLL])[0]


# TX: a range inside the legal Oct 19-30 window states the window (same rule as FL).
TX_EV_CASES = [
    ("rows schedule (Jack)",
     "Early Voting\nJack County Courthouse\nOctober 19 - 23, 2026     8 AM - 5 PM\n"
     "Saturday, October 24, 2026     7 AM - 7 PM", "Matches expected"),
    ("exact window still matches",
     "Early voting October 19 - 30, 2026", "Matches expected"),
    ("voter-list days, one per line",
     "EARLY VOTING:\nOctober 19, 2026 - Voter List\nOctober 20, 2026 - Voter List", "Never states it"),
    ("range outside window",
     "Early Voting\nOctober 20, 2025 to October 24, 2025", "Never states it"),
    ("yearless, year in reach",
     "2026 Election\nEarly Voting Hours:\nOctober 19th-23th\n8:00am - 5:00pm", "Matches expected"),
]


def tx_ev_verdict(text):
    return TX.check_early_voting_window([("elections", text.splitlines())])[0]


def tx_dates(text):
    return TX.parse_dates(text)


def fl_dates(text):
    got = FL.extract(text, "elections")
    vals = got["early_voting"] + got["election_date"] + got["registration_deadline"]
    out = []
    for v in vals:
        y, m, d = v.split("-")
        out.append((int(y), int(m), int(d)))
    return out


def main() -> None:
    fails = 0
    print(f"{'case':<28}{'TX':>8}{'FL':>8}")
    for label, text, expected in RANGE_CASES:
        t, f = tx_dates(text), fl_dates(text)
        tok = all(e in t for e in expected)
        fok = all(e in f for e in expected)
        fails += (not tok) + (not fok)
        print(f"{label:<28}{'PASS' if tok else 'FAIL':>8}{'PASS' if fok else 'FAIL':>8}")

    print(f"\n{'negative (must NOT appear)':<28}{'TX':>8}{'FL':>8}")
    for label, text, forbidden in NEGATIVE_CASES:
        t, f = tx_dates(text), fl_dates(text)
        tok, fok = forbidden not in t, forbidden not in f
        fails += (not tok) + (not fok)
        print(f"{label:<28}{'PASS' if tok else 'FAIL':>8}{'PASS' if fok else 'FAIL':>8}")

    print(f"\n{'bare date (year from text)':<28}{'TX':>8}{'FL':>8}")
    for label, text, expected in BARE_CASES:
        t, f = tx_dates(text), fl_dates(text)
        tok = all(e in t for e in expected)
        fok = all(e in f for e in expected)
        fails += (not tok) + (not fok)
        print(f"{label:<28}{'PASS' if tok else 'FAIL':>8}{'PASS' if fok else 'FAIL':>8}")

    print(f"\n{'bare negative (no invented yr)':<28}{'TX':>8}{'FL':>8}")
    for label, text, forbidden in BARE_NEGATIVE:
        t, f = tx_dates(text), fl_dates(text)
        tok, fok = forbidden not in t, forbidden not in f
        fails += (not tok) + (not fok)
        print(f"{label:<28}{'PASS' if tok else 'FAIL':>8}{'PASS' if fok else 'FAIL':>8}")

    print(f"\n{'FL label on earlier line':<36}{'FL':>8}")
    for label, text, want in FL_LABEL_CASES:
        got = fl_reg_verdict(text)
        ok = got == want
        fails += not ok
        print(f"{label:<36}{'PASS' if ok else 'FAIL (' + got + ')':>8}")

    print(f"\n{'FL early-voting range nearby':<36}{'FL':>8}")
    for label, text, ptype, want in FL_EV_CASES:
        got = fl_ev_verdict(text, ptype)
        ok = got == want
        fails += not ok
        print(f"{label:<36}{'PASS' if ok else 'FAIL (' + got + ')':>8}")

    print(f"\n{'FL polling hours nearby':<36}{'FL':>8}")
    for label, text, ptype, want in FL_POLL_CASES:
        got = fl_poll_verdict(text, ptype)
        ok = got == want
        fails += not ok
        print(f"{label:<36}{'PASS' if ok else 'FAIL (' + got + ')':>8}")

    print(f"\n{'TX early voting range in window':<36}{'TX':>8}")
    for label, text, want in TX_EV_CASES:
        got = tx_ev_verdict(text)
        ok = got == want
        fails += not ok
        print(f"{label:<36}{'PASS' if ok else 'FAIL (' + got + ')':>8}")

    print(f"\n{fails} failing assertion(s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
