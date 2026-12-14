import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "check_comment_length", os.path.join(HERE, "..", "check-comment-length.py")
)
ccl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ccl)


def added(*lines):
    return f"@@ -0,0 +1,{len(lines)} @@\n" + "".join(f"+{l}\n" for l in lines)


class PortugueseCommentTest(unittest.TestCase):
    def pt_lines(self, ext, *lines):
        found = []
        ccl.scan(ext, added(*lines), found)
        return found

    def test_flags_accented_and_stopword_comments(self):
        self.assertEqual(
            self.pt_lines(".ts", "// the API caps this at 5 min", "/** Grava o corpo e solta um processo que faz o POST */", "// Volta normal: só a status line"),
            [2, 3],
        )

    def test_keeps_english_comments_and_code(self):
        self.assertEqual(
            self.pt_lines(".ts", "// the API caps this at 5 min", "const msg = 'não falha'", "// see example.com.br"),
            [],
        )

    def test_hash_comments_in_python(self):
        self.assertEqual(self.pt_lines(".py", "# não falha", "x = 1"), [1])

    def test_without_collector_only_length_is_checked(self):
        self.assertEqual(ccl.scan(".ts", added("// Grava o corpo")), [])


if __name__ == "__main__":
    unittest.main()
