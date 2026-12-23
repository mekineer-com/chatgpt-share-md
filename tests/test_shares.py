import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs

from chatgpt_share_md import main
from chatgpt_share_md.converter import extract_messages, sanitize_text


class ShareTests(unittest.TestCase):
    def test_default_outputs_do_not_overwrite_existing_files(self):
        conversation = {"title": "Example", "linear_conversation": [
            {"message": {"author": {"role": "user"}, "content": {"parts": ["hello"]}}}
        ]}
        with tempfile.TemporaryDirectory() as folder, patch.object(Path, "cwd", return_value=Path(folder)), \
                patch("chatgpt_share_md.converter.fetch_share_json", return_value=conversation), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            saved = Path(folder) / "example.json"
            saved.write_text("original")
            args = ["https://chatgpt.com/share/abc", "--json"]
            self.assertEqual(main(args), 0)
            self.assertEqual(main(args), 0)
            self.assertEqual(main([*args, "-o", str(saved)]), 1)
            self.assertEqual(saved.read_text(), "original")
            for suffix in ("2", "3"):
                for ext in ("md", "json"):
                    self.assertIn("hello", Path(folder, f"example-{suffix}.{ext}").read_text())

    def test_cited_pages_from_share_annotations(self):
        marker = '\ue200genui\ue202{"citation":{"ref":"a"}}\ue201'
        ref = {"start_idx":0, "end_idx":len(marker), "matched_text":marker, "type":"grouped_webpages",
               "items":[{"url":"https://example.org", "supporting_websites":[{"url":"https://example.net"}]}]}
        msg = {"author":{"role":"assistant"}, "content":{"parts":[marker]}, "metadata":{"content_references":[ref]}}
        messages = extract_messages({"linear_conversation":[{"message":msg}]}, include_tools=False, include_system=False)
        self.assertEqual(messages[0]["content"], "[1][2]\n\n**Sources**\n\n1. <https://example.org>\n2. <https://example.net>")

    def test_payloadless_marker_cannot_swallow_the_next_paragraph(self):
        text = "Before.\ue200memcite\ue201\n\nKeep this.\ue200cite\ue202turn1view0\ue201 After."
        self.assertEqual(sanitize_text(text), "Before.\n\nKeep this. After.")

    def test_url_widget_preserves_label_and_destination(self):
        text = "See \ue200url\ue202Acme Tools\ue202https://example.org/tools\ue201 today."
        self.assertEqual(sanitize_text(text), "See [Acme Tools](<https://example.org/tools>) today.")

    def test_deactivated_text_and_indented_code(self):
        def entry(weight, data, role="assistant"):
            return {"message": {"author": {"role": role}, "weight": weight, "content": data}}
        answer = "    keep\n\n\n    spacing"
        code = "# add\nprint(2+2)\n# ```"
        chat = {"linear_conversation": [
            entry(0, {"parts": ["discarded"]}),
            entry(1, {"content_type": "code", "text": code}),
            entry(1, {"content_type": "execution_output", "text": "4"}, "tool"),
            entry(1, {"parts": [answer]}),
        ]}
        messages = extract_messages(chat, include_tools=False, include_system=False)
        self.assertEqual([m["content"] for m in messages], [answer])
        messages = extract_messages(chat, include_tools=True, include_system=False)
        self.assertEqual([m["content"] for m in messages], [f"````\n{code}\n````", "```\n4\n```", answer])


class GeminiTests(unittest.TestCase):
    url = "https://gemini.google.com/share/demo"

    @staticmethod
    def turn(time, prompt, answer):
        choices = [["old", ["discarded draft"]], ["chosen", answer]]
        query = [prompt, None, None, None, [[]]]
        return [None, None, [query], [choices, None, None, "chosen"], [time, 0]]

    @staticmethod
    def response(turns, sid="demo"):
        payload = [[None, turns, [True, "Example"], sid]]
        frame = json.dumps([["wrb.fr", "ujx1Bf", json.dumps(payload)]])
        return io.BytesIO(f")]}}'\n\n{len(frame)}\n{frame}\n".encode())

    def test_short_link_with_sources_and_multiple_turns(self):
        first = self.turn(1, "first", ["**one**", "two"])
        source = ["https://example.org/page", "Example", "https://example.org/favicon"]
        first[3][0][1].append([None, [[None, None, [source, source], "cited"],
                                        [None, None, [["https://unused.example"]], "unused"]]])
        first[3].extend([None]*8 + [[[0, 1, [None, None, None, [None, ["cited"]]]]]])
        reply = self.response([self.turn(2, "second", ["three"]), first])
        short = io.BytesIO()
        short.geturl = lambda: "https://gemini.google.com/social_preview/share/demo?skid=x"
        out = io.StringIO()
        with patch("urllib.request.urlopen", side_effect=[short, reply]) as get, redirect_stdout(out):
            self.assertEqual(main(["https://share.gemini.google/xyz", "--stdout"]), 0)
        data = parse_qs(get.call_args.args[0].data.decode())
        self.assertEqual(json.loads(json.loads(data["f.req"][0])[0][0][1]), [None, "demo", [4]])
        text = out.getvalue()
        self.assertIn(f"# Example\n\n- Source: {self.url}", text)
        self.assertIn("## 1. User\n\nfirst\n\n## 2. Assistant\n\n**one**\ntwo", text)
        self.assertIn("## 3. User\n\nsecond\n\n## 4. Assistant\n\nthree", text)
        self.assertEqual(text.count("https://example.org/"), 1)
        self.assertNotIn("unused.example", text)
        self.assertNotIn("discarded draft", text)

    def test_direct_link_omitted_answer(self):
        out = io.StringIO()
        reply = self.response([self.turn(1, "question", None)])
        with patch("urllib.request.urlopen", return_value=reply) as get, redirect_stdout(out):
            self.assertEqual(main([self.url + "?tracking=x", "--stdout"]), 0)
        self.assertEqual(get.call_count, 1)
        self.assertIn("[Answer omitted", out.getvalue())

    def test_reject_wrong_or_incomplete_conversation(self):
        good = self.turn(1, "first", ["one"])
        for reply in (self.response([good], "other"), self.response([good, []]),
                      self.response([]), io.BytesIO(b'[["wrb.fr","ujx1Bf",null]]')):
            out = io.StringIO()
            with patch("urllib.request.urlopen", return_value=reply), redirect_stdout(out), \
                    redirect_stderr(io.StringIO()):
                self.assertEqual(main([self.url, "--stdout"]), 1)
                self.assertEqual(out.getvalue(), "")

    def test_non_share_paths_stay_offline(self):
        with patch("urllib.request.urlopen") as get, redirect_stderr(io.StringIO()):
            for url in ("https://gemini.google.com/app/private", "https://g.co/anything",
                        "https://share.gemini.google/first/second"):
                self.assertEqual(main([url, "--stdout"]), 1)
            get.assert_not_called()
