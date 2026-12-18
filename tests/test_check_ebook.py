"""tools/check_ebook.py 의 W4(코드 글꼴에 없는 글자) 테스트.
위키독스 PDF 의 코드 글꼴(SourceCodePro)에는 원문자(①~⑩)·℃·∛·∠·★·☆·⏭ 가 없어 빈 네모로 나온다(2026-12-16 v2 PDF).
본문 글꼴(DejaVuSans)에는 있으므로 본문의 원문자는 문제가 아니다.
실행: python -m unittest tests.test_check_ebook
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "check_ebook.py"


def run(page_text):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "tools").mkdir()
        (root / "pages").mkdir()
        shutil.copy(TOOL, root / "tools" / "check_ebook.py")
        (root / "pages" / "01-a.md").write_text(page_text, encoding="utf-8")
        p = subprocess.run([sys.executable, str(root / "tools" / "check_ebook.py")],
                           capture_output=True, text=True, encoding="utf-8")
        return p.stdout


class CodeGlyphTest(unittest.TestCase):
    def test_circled_digit_in_code_block(self):
        out = run("## 절\n\n```python\nC = \"①②③\"\n```\n")
        self.assertIn("W4 01-a.md:4", out)

    def test_symbol_in_inline_code(self):
        out = run("## 절\n\n단위 `7℃` 는 뺍니다.\n")
        self.assertIn("W4 01-a.md:3", out)

    def test_prose_circled_digit_is_fine(self):
        out = run("## 절\n\n정답은 ③ 입니다. 이스케이프 `\"\\u2462\"` 는 괜찮습니다.\n")
        self.assertNotIn("W4", out)
        self.assertIn("문제 없음", out)


if __name__ == "__main__":
    unittest.main()
