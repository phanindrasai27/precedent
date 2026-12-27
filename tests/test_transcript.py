import json
import tempfile
import unittest
from pathlib import Path

from precedent import transcript


def write(folder: Path, name: str, rows) -> str:
    path = folder / name
    if isinstance(rows, str):
        path.write_text(rows, encoding="utf-8")
    elif isinstance(rows, dict):
        path.write_text(json.dumps(rows), encoding="utf-8")
    else:
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return str(path)


PASSAGES = json.dumps([{"id": "1", "source": "refunds.md", "text": "Refunds over 500 need finance sign-off."},
                       {"id": "2", "source": "rota.md", "text": "The support lead covers weekdays."}])


class ShapeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_messages_jsonl(self):
        path = write(self.dir, "run.jsonl", [
            {"role": "system", "content": "answer from the notes"},
            {"role": "user", "content": "who signs off?"},
            {"role": "tool", "name": "search", "content": PASSAGES},
            {"role": "assistant", "content": "Finance. [1]"},
        ])
        run = transcript.load(path)
        self.assertEqual(run.shape, "messages")
        self.assertEqual(run.input, "who signs off?")
        self.assertEqual(run.answer, "Finance. [1]")
        self.assertEqual([e.id for e in run.evidence], ["1", "2"])
        self.assertEqual(run.evidence[0].source, "refunds.md")

    def test_one_object_with_a_messages_list(self):
        path = write(self.dir, "run.json", {"messages": [
            {"role": "user", "content": "who signs off?"},
            {"role": "tool", "content": PASSAGES},
            {"role": "assistant", "content": "Finance. [1]"},
        ]})
        run = transcript.load(path)
        self.assertEqual(run.shape, "messages")
        self.assertEqual(run.answer, "Finance. [1]")

    def test_claude_code_session(self):
        path = write(self.dir, "session.jsonl", [
            {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "who signs off?"}]}},
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "name": "search", "input": {"q": "sign off"}}]}},
            {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "content": "Refunds over 500 need finance sign-off."}]}},
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "text", "text": "Finance signs off. [1]"}]}},
        ])
        run = transcript.load(path)
        self.assertEqual(run.shape, "claude-code")
        self.assertEqual(run.input, "who signs off?")
        self.assertEqual(run.answer, "Finance signs off. [1]")
        self.assertEqual(len(run.evidence), 1)
        self.assertIn("finance", run.evidence[0].text)

    def test_question_answer_object(self):
        path = write(self.dir, "qa.json", {"question": "who signs off?", "answer": "Finance.",
                                           "passages": [{"id": "1", "text": "Refunds need finance sign-off."}]})
        run = transcript.load(path)
        self.assertEqual(run.shape, "qa")
        self.assertEqual(run.evidence[0].id, "1")

    def test_a_plain_text_tool_message_is_one_passage(self):
        path = write(self.dir, "run.jsonl", [
            {"role": "user", "content": "who signs off?"},
            {"role": "tool", "name": "grep", "content": "Refunds over 500 need finance sign-off."},
            {"role": "assistant", "content": "Finance. [1]"},
        ])
        run = transcript.load(path)
        self.assertEqual(len(run.evidence), 1)
        self.assertEqual(run.evidence[0].id, "e1")

    def test_turn_picks_which_exchange_is_frozen(self):
        path = write(self.dir, "run.jsonl", [
            {"role": "user", "content": "first question"},
            {"role": "tool", "content": PASSAGES},
            {"role": "assistant", "content": "first answer [1]"},
            {"role": "user", "content": "no, the other one"},
            {"role": "assistant", "content": "second answer [1]"},
        ])
        last = transcript.load(path)
        self.assertEqual(last.answer, "second answer [1]")
        self.assertEqual((last.turn, last.turns), (2, 2))
        first = transcript.load(path, turn=1)
        self.assertEqual(first.input, "first question")
        self.assertEqual(first.answer, "first answer [1]")
        self.assertEqual(len(first.evidence), 2)

    def test_a_turn_that_does_not_exist_is_refused(self):
        path = write(self.dir, "run.jsonl", [
            {"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}])
        with self.assertRaises(transcript.Unreadable):
            transcript.load(path, turn=2)

    def test_a_file_it_cannot_read_is_refused_with_the_shapes_named(self):
        path = write(self.dir, "notes.txt", "just some text\n")
        with self.assertRaises(transcript.Unreadable) as caught:
            transcript.load(path)
        self.assertIn("messages JSONL", str(caught.exception))

    def test_a_transcript_with_no_answer_is_refused(self):
        path = write(self.dir, "run.jsonl", [{"role": "user", "content": "who signs off?"}])
        with self.assertRaises(transcript.Unreadable):
            transcript.load(path)


if __name__ == "__main__":
    unittest.main()
