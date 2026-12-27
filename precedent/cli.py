"""The four verbs.

  add     freeze one turn from a transcript as a case
  scan    propose cases from the turns where a person corrected the agent
  propose  propose cases from a run that already graded itself
  check   replay every case against the agent, or re-check the answers already recorded
  recapture  take a new expectation from an answer about the current source
  claim   write the case results as claims in the shared record
  show    one case in full, as a person reads it

Exit codes follow the family: 0 every case passes, 1 a case fails, 2 misuse, 3 nothing
could be checked.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import case as case_mod
from . import checks, claim as claim_mod, propose as propose_mod, replay, scan as scan_mod, transcript

DEFAULT_STATE = ".precedent"


def _state(args) -> Path:
    return Path(getattr(args, "state", DEFAULT_STATE) or DEFAULT_STATE)


def _print_result(result) -> None:
    mark = {"pass": "pass", "fail": "FAIL", "unproven": "UNPROVEN"}[result.verdict]
    print(f"  {mark}  {result.case_id}  ({result.klass})")
    if result.error:
        print(f"        error    {result.error}")
    for c in result.checks:
        # A required check that did not run is the reason the case is unproven, so it is
        # named as that rather than as a neutral skip.
        state = "not checked" if c.verdict == "skip" and c.required else c.verdict
        print(f"        {c.name:<8} {state:<11} {c.detail}")
        if c.sentence:
            print(f"                 > {c.sentence}")


def cmd_add(args) -> int:
    run = transcript.load(args.transcript, turn=args.turn)
    case = case_mod.build(
        run,
        expected_answer=args.expected,
        expected_from=args.expected_from,
        must_contain=args.must_contain,
        must_not_contain=args.must_not_contain,
        klass=args.klass,
        failure=args.failure,
        why=args.why,
        gold=args.gold,
        min_overlap=args.min_overlap,
    )
    if not case.expected["must_contain"] and case.klass != "out-of-evidence" and not args.allow_unchecked:
        # A case with no fact anchor can only be checked by word overlap, which is a
        # similarity check. Saying that at capture time is cheaper than a green claim later.
        print("no fact anchor: this case would be checked by word overlap only, which is a "
              "similarity check, not a fact check.", file=sys.stderr)
        print("add one with --must-contain <the fact that makes the answer right>, or pass "
              "--allow-unchecked to keep it and have the claim say the fact check did not run.",
              file=sys.stderr)
        print(f"nothing written: {case.id} was not saved", file=sys.stderr)
        return 2
    path = case_mod.save(case, _state(args))
    print(f"case {case.id}")
    where = f"turn {run.turn} of {run.turns}" if run.turns > 1 else "the only turn"
    print(f"  from      {run.shape} transcript {run.path} (sha {run.sha256}, {where})")
    print(f"  input     {case.input}")
    print(f"  answered  {case.observed}")
    print(f"  expected  {case.expected['answer']}")
    print(f"  class     {case.klass}, recorded as {case.failure}")
    print(f"  evidence  {len(case.evidence)} passage(s)")
    if case.expected["must_contain"]:
        tag = "derived" if case.expected["derived"] else "given"
        print(f"  checks these facts ({tag}): {', '.join(repr(x) for x in case.expected['must_contain'])}")
        if case.expected["derived"]:
            print("            derived from the right answer; edit the case file if one is only phrasing")
    else:
        print("  no fact anchor: kept with --allow-unchecked, so the fact check will not run")
    print(f"  written   {path}")
    return 0


def _fields(args) -> dict:
    """The columns the person named. An empty flag means 'use the usual names'."""
    return {name: getattr(args, f"{name}_field")
            for name in propose_mod.FIELD_FLAGS
            if getattr(args, f"{name}_field", "")}


def cmd_propose(args) -> int:
    try:
        found = propose_mod.propose(args.run, questions=args.questions, limit=args.limit,
                                   fields=_fields(args))
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except propose_mod.UnknownField as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.json:
        payload = dict(found)
        payload["proposals"] = [p.as_dict() for p in found["proposals"]]
        print(json.dumps(payload, indent=1))
        return 0 if found["graded"] else 3

    graded, ungraded = found["graded"], found["ungraded"]
    print(f"propose  {found['run']}  {found['shape']}  "
          f"{found['rows']} row(s), {graded} graded, {found['not_met']} not met")
    if not graded:
        # Nothing here says which items were met, so nothing says which were not. That is a
        # run propose cannot read, not a run with no failures.
        print("  nothing to propose from: no row carries a verdict. This run does not say which")
        print("  items were met, so it cannot say which were not. Read the harness that wrote")
        print("  it, or use `precedent scan` on a transcript where a person corrected the agent.")
        return 3
    if not found["proposals"]:
        print("  no failures to propose from: every item in this run was graded as met, so there")
        print("  is no turn here to freeze. A case needs a failure. This is not an empty result")
        print("  and not a broken tool: point propose at a run that has one, or use `precedent")
        print("  scan` if a person corrected the agent in a transcript.")
    if ungraded:
        print(f"  {ungraded} row(s) carry no verdict. They are not counted as passes: this run")
        print("  does not say whether they were met, so propose cannot say either.")
    for n, p in enumerate(found["proposals"], 1):
        print()
        print(f"{n}  {p.item.label}")
        if p.item.question:
            print(f"   asked      {p.item.question}")
        print(f"   answered   {p.item.answer}")
        print(f"   graded     not met" + (f": {p.item.reason}" if p.item.reason else ""))
        if p.item.gold:
            print(f"   expected   {p.item.gold}  (from this run)")
            print(f"   facts      {', '.join(p.facts) if p.facts else 'none: the gold adds nothing the wrong answer lacks'}")
        else:
            print("   expected   not in this run")
        print(f"   capture    {p.command()}")
        for note in p.notes:
            print(f"   note       {note}")
    if found["proposals"]:
        print()
        print("  A proposal is not a case. Run the capture command when it names the right trace,")
        print("  edit it when it does not, and ignore it when the failure is not one you care to")
        print("  hold. Nothing was written.")
    return 0


def cmd_check(args) -> int:
    cases = case_mod.load_all(_state(args))
    if args.case:
        cases = [c for c in cases if c.id == args.case]
    if not cases:
        print(f"no cases in {_state(args)}/cases; add one with `precedent add <transcript>`",
              file=sys.stderr)
        return 2

    if args.agent and args.recorded:
        print("pass --agent or --recorded, not both", file=sys.stderr)
        return 2
    results = []
    moved = []
    command = "precedent check --recorded" if not args.agent else f"precedent check --agent {args.agent!r}"
    for case in cases:
        if args.agent:
            answer, used, error, evidence = replay.run(case, args.agent, timeout=args.timeout)
            if error:
                results.append(checks.CaseResult(case.id, case.klass, "unproven", "", [], error))
                continue
            results.append(checks.check(case, answer, used, evidence))
            # a maintenance signal, not a verdict: it never reaches the exit code below
            note = case_mod.moved(case, evidence)
            if note:
                moved.append(note)
        else:
            results.append(checks.check(case, case.observed, [], case.evidence))

    failed = [r for r in results if r.verdict == "fail"]
    passed = [r for r in results if r.verdict == "pass"]
    unproven = [r for r in results if r.verdict == "unproven"]
    exit_code = 1 if failed else (0 if passed and not unproven else (3 if not passed else 0))
    if failed:
        exit_code = 1
    elif unproven and not passed:
        exit_code = 3
    else:
        exit_code = 0

    if args.json:
        print(json.dumps({"command": command, "exit": exit_code,
                          "results": [r.as_dict() for r in results],
                          "moved": moved}, indent=1))
    else:
        print(f"precedent check  {'recorded answers' if not args.agent else args.agent}")
        print(f"  {len(results)} case(s): {len(passed)} pass, {len(failed)} fail, {len(unproven)} unproven")
        for r in results:
            _print_result(r)
        if failed:
            print("  a failing case says which fact is missing and what the right answer is;")
            print("  `precedent show <case>` prints it in full")
        if moved:
            print("")
            print("  built on passages that have changed since capture")
            print("  (a maintenance list, not a check: no verdict, no colour, no exit code)")
            for note in moved:
                print(f"    {note['case']}  {note['source']}  {note['reason']}")
            print("  if the source moved and the answer is now right, re-capture the case:")
            print(f"    precedent recapture --agent {args.agent!r}")

    state = _state(args)
    state.mkdir(parents=True, exist_ok=True)
    (state / "last-check.json").write_text(json.dumps(
        {"command": command, "exit": exit_code, "results": [r.as_dict() for r in results]},
        indent=1) + "\n", encoding="utf-8")
    return exit_code


def cmd_recapture(args) -> int:
    """Take a new expectation from an answer about the current source, and say what changed."""
    cases = case_mod.load_all(_state(args))
    if args.case:
        cases = [c for c in cases if c.id == args.case]
    if not cases:
        print(f"no cases in {_state(args)}/cases", file=sys.stderr)
        return 2
    if not args.agent:
        print("recapture needs --agent: the new expectation comes from an answer, not from this "
              "tool", file=sys.stderr)
        return 2

    written = 0
    refused = 0
    for case in cases:
        answer, used, error, evidence = replay.run(case, args.agent, timeout=args.timeout)
        if error:
            print(f"  {case.id}  skipped: {error}")
            continue
        dropped = [f for f in (case.expected.get("must_contain") or [])
                   if f.lower() not in answer.lower()]
        if dropped and not args.accept_dropped_facts:
            # the anchors are the only record of what this case used to require, so they are the
            # guard: a re-capture cannot quietly lower the bar it was built to hold
            print(f"  {case.id}  refused: the new answer does not carry what this case requires: "
                  f"{', '.join(dropped)}")
            print("           re-capturing would lower the bar this case was built to hold, and the")
            print("           case's own anchors are the only record of it. Read the answer against")
            print("           the source; if the source moved and the answer is right, run it again")
            print("           with --accept-dropped-facts.")
            refused += 1
            continue
        try:
            fresh = case_mod.recapture(case, answer, evidence)
        except ValueError as exc:
            print(f"  {exc}")
            continue
        old_answer = " ".join((case.expected.get("answer") or "").split())
        new_answer = " ".join(fresh.expected["answer"].split())
        if old_answer == new_answer:
            print(f"  {case.id}  unchanged")
            continue
        note = case_mod.moved(case, evidence)
        print(f"  {case.id}")
        print(f"    was  {old_answer[:160]}")
        print(f"    now  {new_answer[:160]}")
        print(f"    facts {', '.join(fresh.expected['must_contain']) or '(none)'}")
        if dropped:
            print(f"    accepted with --accept-dropped-facts: this answer drops "
                  f"{', '.join(dropped)}")
            print("    that is now what the case requires. If it is not right, fix the agent, "
                  "not the case.")
        if note:
            print(f"    source moved: {note['reason']}")
        print("    the failure this case records is unchanged; only the right answer moves")
        if args.apply:
            case_mod.save(fresh, _state(args))
            written += 1
    if args.apply:
        print(f"\n  {written} case(s) re-captured")
    else:
        print("\n  nothing written; run it again with --apply to write these")
    if refused:
        print(f"  {refused} case(s) refused: the answer drops what the case requires")
        return 1
    return 0


def cmd_claim(args) -> int:
    state = _state(args)
    last = state / "last-check.json"
    if not last.is_file():
        print("no check has run yet: `precedent check` first, so the claim describes a run",
              file=sys.stderr)
        return 2
    payload = json.loads(last.read_text(encoding="utf-8"))
    cases = case_mod.load_all(state)
    results = [checks.CaseResult(r["case_id"], r["class"], r["verdict"], r["answer"],
                                 [checks.CheckResult(**c) for c in r["checks"]], r.get("error", ""))
               for r in payload["results"]]
    claims, not_attempted = claim_mod.build(results, cases, payload["command"], payload["exit"])
    out = Path(args.out) if args.out else state / "claim"
    written = claim_mod.write(claims, not_attempted, out)
    reading = written["reading"]
    if args.json:
        print(json.dumps({"claims": [c.to_dict() for c in claims],
                          "not_attempted": not_attempted, "reading": reading,
                          "files": written}, indent=1))
    else:
        print(f"claim  {reading['state']}  (exit {reading['exit']})")
        for c in claims:
            cov = f"{c.coverage['n']}/{c.coverage['of']} {c.coverage['unit']}"
            print(f"  {c.verdict:<9} {c.mode:<6} {c.id:<20} {cov:<22} {c.claim}")
        for item in not_attempted:
            print(f"  {'skipped':<9} {'-':<6} {item['check']:<20} {'-':<22} {item['reason']}")
        if reading["why_incomplete"]:
            print("  not proven: " + "; ".join(reading["why_incomplete"]))
        print(f"  written  {written['json']}")
        print(f"  written  {written['markdown']}")
    return reading["exit"]


def cmd_scan(args) -> int:
    found = scan_mod.scan(args.folder, limit=args.limit)
    if args.json:
        payload = dict(found)
        payload["proposals"] = [p.as_dict() for p in found["proposals"]]
        print(json.dumps(payload, indent=1))
        return 0
    print(f"scan  {found['folder']}  {found['files']} transcript(s), {found['total']} proposal(s)")
    if not found["proposals"]:
        print("  no correction found. That is not the same as no failure: it means nobody")
        print("  wrote 'no' or 'that is wrong' after an answer in these transcripts.")
    for n, p in enumerate(found["proposals"], 1):
        print()
        print(f"{n}  {p.path}  turn {p.turn}  (line {p.correction_line})")
        print(f"   asked      {p.question}")
        print(f"   answered   {p.answer}")
        print(f"   corrected  {p.correction!r}")
        why = p.marker + (f"; the correction adds: {', '.join(p.added)}" if p.added else
                          "; it adds no new words, so read it before capturing")
        print(f"   because    {why}")
        if p.next_answer and p.next_answer != p.answer:
            print(f"   next       {p.next_answer}")
        print(f"   capture    {p.command()}")
        print(f"   expected   {p.expected_source}")
    dropped = found.get("filtered") or {}
    if any(dropped.values()):
        parts = []
        if dropped.get("asked_a_new_question"):
            parts.append(f"{dropped['asked_a_new_question']} asked a new question")
        if dropped.get("declined_an_offer"):
            parts.append(f"{dropped['declined_an_offer']} declined an offer")
        print()
        print(f"  {', '.join(parts)}: looked like corrections, not proposed")
    if found["skipped"]:
        print()
        print(f"  {len(found['skipped'])} file(s) could not be read:")
        for item in found["skipped"][:5]:
            reason = item["reason"]
            if reason.startswith(item["path"]):
                reason = reason[len(item["path"]):].lstrip(": ")
            print(f"    {item['path']}: {reason}")
    print()
    print("nothing was written. A proposal is not a case: read the correction, edit the")
    print("expected answer if it is only a fragment, then run the capture command.")
    return 0


def cmd_list(args) -> int:
    cases = case_mod.load_all(_state(args))
    if not cases:
        print(f"no cases in {_state(args)}/cases")
        return 0
    for c in cases:
        print(f"{c.id:<44} {c.klass:<16} {c.failure:<20} {c.input[:60]}")
    return 0


def cmd_show(args) -> int:
    case = case_mod.load_one(_state(args), args.case)
    print(f"case      {case.id}")
    print(f"created   {case.created}")
    print(f"class     {case.klass}  ({case.failure})")
    if case.why:
        print(f"recorded  {case.why}")
    print(f"source    {case.source['shape']} {case.source['path']} sha {case.source['sha256']}")
    print()
    print(f"input     {case.input}")
    print()
    print("evidence the run had:")
    for e in case.evidence:
        head = e["text"].strip().splitlines()[0][:100] if e["text"].strip() else ""
        print(f"  [{e['id']}] {e['source']}: {head}")
    print()
    print(f"answered  {case.observed}")
    print()
    print(f"expected  {case.expected['answer']}")
    print(f"  facts   {', '.join(repr(x) for x in case.expected['must_contain']) or 'none'}")
    if case.expected.get("must_not_contain"):
        print(f"  not     {', '.join(repr(x) for x in case.expected['must_not_contain'])}")
    if case.expected.get("gold"):
        print(f"  gold    [{case.expected['gold']}]")
    result = checks.check(case, case.observed, [])
    print()
    print(f"the recorded answer against these checks: {result.verdict}")
    for c in result.checks:
        print(f"  {c.name:<8} {c.verdict:<5} {c.detail}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="precedent",
        description="Turn one agent failure into a case that runs on every change.")
    sub = parser.add_subparsers(dest="verb", required=True)

    add = sub.add_parser("add", help="freeze one turn from a transcript as a case")
    add.add_argument("transcript", help="messages JSONL, Claude Code session JSONL, or a question/answer object")
    add.add_argument("--expected-from", default="", help="a clean run of the same question, for the right answer")
    add.add_argument("--expected", default="", help="the right answer, written out")
    add.add_argument("--must-contain", action="append", default=[], help="a fact the right answer has")
    add.add_argument("--must-not-contain", action="append", default=[], help="a wrong fact to watch for")
    add.add_argument("--class", dest="klass", default="in-evidence", choices=case_mod.CLASSES)
    add.add_argument("--failure", default="", choices=("",) + case_mod.FAILURES)
    add.add_argument("--why", default="", help="what went wrong, in the words of whoever saw it")
    add.add_argument("--gold", default="", help="the passage id that answers the question")
    add.add_argument("--min-overlap", type=float, default=0.5)
    add.add_argument("--allow-unchecked", action="store_true",
                     help="keep a case with no fact anchor; the claim will say the fact check did not run")
    add.add_argument("--turn", type=int, default=0,
                     help="which user turn to freeze, 1 for the first; default is the last")
    add.add_argument("--state", default=DEFAULT_STATE)
    add.set_defaults(func=cmd_add)

    pr = sub.add_parser("propose",
                        help="propose cases from a run that already graded itself")
    pr.add_argument("run", help="a graded run: JSONL or JSON, one row per item, with a verdict")
    pr.add_argument("--questions", default="",
                    help="a second file with the question and gold per id, when the run omits them")
    pr.add_argument("--limit", type=int, default=20)
    for name, what in (("verdict", "the column that says whether the item was met"),
                       ("gold", "the column that holds the answer that was right"),
                       ("question", "the column that holds what was asked"),
                       ("answer", "the column that holds what the agent answered"),
                       ("trace", "the column that holds the path to the run's transcript"),
                       ("id", "the column that identifies the item")):
        pr.add_argument(f"--{name}-field", default="", help=f"{what}, when it is not named the usual way")
    pr.add_argument("--json", action="store_true")
    pr.set_defaults(func=cmd_propose)

    chk = sub.add_parser("check", help="replay every case, or re-check the recorded answers")
    chk.add_argument("--agent", default="", help="a command: case input on stdin, JSON or text on stdout")
    chk.add_argument("--recorded", action="store_true",
                     help="check the answers captured in the cases, without running an agent")
    chk.add_argument("--case", default="", help="check one case")
    chk.add_argument("--timeout", type=int, default=120)
    chk.add_argument("--state", default=DEFAULT_STATE)
    chk.add_argument("--json", action="store_true")
    chk.set_defaults(func=cmd_check)

    rc = sub.add_parser("recapture", help="take a new expectation from the current source")
    rc.add_argument("--agent", default="", help="a command: case input on stdin, JSON or text on stdout")
    rc.add_argument("--case", default="", help="re-capture one case")
    rc.add_argument("--apply", action="store_true", help="write the new expectations")
    rc.add_argument("--accept-dropped-facts", action="store_true", dest="accept_dropped_facts",
                    help="accept a new answer that no longer carries the facts the case requires")
    rc.add_argument("--timeout", type=int, default=120)
    rc.add_argument("--state", default=DEFAULT_STATE)
    rc.set_defaults(func=cmd_recapture)

    cl = sub.add_parser("claim", help="write the last check as claims in the shared record")
    cl.add_argument("--state", default=DEFAULT_STATE)
    cl.add_argument("--out", default="", help="directory for claims.json and claim.md")
    cl.add_argument("--json", action="store_true")
    cl.set_defaults(func=cmd_claim)

    sc = sub.add_parser("scan", help="propose cases from the turns where a person corrected the agent")
    sc.add_argument("folder", help="a transcript, or a folder of them")
    sc.add_argument("--limit", type=int, default=20)
    sc.add_argument("--json", action="store_true")
    sc.set_defaults(func=cmd_scan)

    ls = sub.add_parser("list", help="the cases in the state directory")
    ls.add_argument("--state", default=DEFAULT_STATE)
    ls.set_defaults(func=cmd_list)

    sh = sub.add_parser("show", help="one case in full")
    sh.add_argument("case")
    sh.add_argument("--state", default=DEFAULT_STATE)
    sh.set_defaults(func=cmd_show)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (transcript.Unreadable, ValueError) as exc:
        print(f"precedent: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
