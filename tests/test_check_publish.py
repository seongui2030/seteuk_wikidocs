"""tools/check_publish.py 의 S6(학생 자료가 git 에 들어감) 테스트.
학생 세특 자료는 저장소 안 _학생자료/ 에 두고 .gitignore 로 뺀다(2026-12-18 결정).
.gitignore 줄이 빠지거나, git add -f 로 강제로 넣으면 push 전에 막아야 한다.
실행: python -m unittest tests.test_check_publish
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
PRIVATE = "_학생자료"


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, capture_output=True, check=True)


def run(gitignore, force_add=False):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "tools").mkdir()
        (root / "pages").mkdir()
        for name in ("check_publish.py", "check_ebook.py"):
            shutil.copy(TOOLS / name, root / "tools" / name)
        (root / "README.md").write_text("# 시험 책\n", encoding="utf-8")
        (root / "TOC.md").write_text("# 목차\n\n- [01. 장](pages/01-a.md)\n", encoding="utf-8")
        (root / "pages" / "01-a.md").write_text("## 절\n\n본문\n", encoding="utf-8")
        (root / ".gitignore").write_text(gitignore, encoding="utf-8")
        (root / PRIVATE).mkdir()
        (root / PRIVATE / "세특_1-0반.md").write_text("1-0-01\t가짜 문장\n", encoding="utf-8")
        git(root, "init", "-q")
        if force_add:
            git(root, "add", "-f", f"{PRIVATE}/세특_1-0반.md")
        p = subprocess.run([sys.executable, str(root / "tools" / "check_publish.py")],
                           cwd=root, capture_output=True, text=True, encoding="utf-8")
        return p.stdout


class PrivateFolderTest(unittest.TestCase):
    def test_ignored_folder_is_fine(self):
        out = run(f"{PRIVATE}/\n")
        self.assertNotIn("S6", out)
        self.assertIn("올려도 됨", out)

    def test_missing_ignore_line(self):
        out = run("*.zip\n")
        self.assertIn("S6 .gitignore", out)
        self.assertIn(f"S6 {PRIVATE}/세특_1-0반.md", out)

    def test_force_added_file(self):
        out = run(f"{PRIVATE}/\n", force_add=True)
        self.assertIn(f"S6 {PRIVATE}/세특_1-0반.md", out)
        self.assertNotIn("올려도 됨", out)


if __name__ == "__main__":
    unittest.main()
