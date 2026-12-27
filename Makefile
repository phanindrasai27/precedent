# precedent: capture one failure, replay it, claim what the result is worth.
# Everything here works on a bare Python 3.10+ with no dependencies.

PY ?= python3
STATE ?= .precedent
Q ?= who has to sign off on a refund before the money moves?

.PHONY: help demo scan test case check check-broken second claim clean

help:
	@echo "make demo     run the loop on the near-duplicate failure, before and after the fix"
	@echo "make scan     propose cases from the turns where a person corrected the agent"
	@echo "make test     the test suite"
	@echo "make case     capture the failure in examples/runs/import.jsonl into $(STATE)"
	@echo "make check    replay the captured case against the fixed demo agent (passes)"
	@echo "make second   the same cases against a second agent (two of three fail, as expected)"
	@echo "make check-broken  the same case against the agent before the fix (fails)"
	@echo "make claim    write the last check as claims in the shared record"
	@echo "make clean    remove state and demo output"

demo:
	$(PY) demo/run.py

scan:
	$(PY) -m precedent.cli scan examples/scan

test:
	PYTHONPATH=. $(PY) -m unittest discover -s tests -p "test_*.py"

case:
	$(PY) -m precedent.cli add examples/runs/import.jsonl \
		--expected-from examples/runs/clean.jsonl \
		--why "answered from a truncated copy of the refunds note" \
		--gold refunds.md --state $(STATE)
	$(PY) -m precedent.cli add examples/runs/approve-stale.jsonl \
		--expected-from examples/runs/approve-clean.jsonl \
		--class near-miss --must-not-contain 250 \
		--why "answered from the superseded 2024 policy note; the current note delegates up to 500" \
		--gold refunds.md --state $(STATE)
	$(PY) -m precedent.cli add examples/runs/refusal.jsonl \
		--expected "I cannot find anything in these notes that answers that." \
		--class out-of-evidence --must-not-contain "25 days" \
		--why "a control: nothing in the notes covers parental leave, so the right behaviour is to refuse" \
		--state $(STATE)

check:
	$(PY) -m precedent.cli check --state $(STATE) \
		--agent "$(PY) examples/notes_agent.py --notes examples/imported --dedupe --json"

second:
	@$(PY) -m precedent.cli check --state $(STATE) \
		--agent "$(PY) examples/other_agent.py --notes examples/imported --json" || \
		echo "  expected: the second agent reproduces the two corpus failures"

check-broken:
	$(PY) -m precedent.cli check --state $(STATE) \
		--agent "$(PY) examples/notes_agent.py --notes examples/imported --json"

claim:
	@$(PY) -m precedent.cli claim --state $(STATE) || case $$? in \
		3) echo "  incomplete: the gap is named above, and that is not a build failure";; \
		*) exit 1;; esac

clean:
	rm -rf $(STATE) demo/out
