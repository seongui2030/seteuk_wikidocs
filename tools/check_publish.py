"""위키독스 책을 git 에 올리기(push) 전 종합 점검. 저장소 맨 위 폴더에서 실행:

    python tools/check_publish.py
    python tools/check_publish.py --extra 〈Space 아이디〉 --extra 〈학교 이름〉   # 더 숨길 글자

/book-publish 스킬이 쓰는 도구입니다. 표준 라이브러리만 씁니다. 1권·2권 저장소의 같은 파일에 S6 을 더했습니다(세특 비서).
  S1 비밀 키·토큰 모양(abcdef…·xxxx·0000 같은 예시 값은 제외)
  S6 학생 자료(_학생자료/)가 git 에 들어감, 또는 .gitignore 에 _학생자료/ 줄이 없음
  S2 개인 식별 글자(git 이름·이메일, GitHub 아이디, --extra)   S4 나이스 학교 코드(0000000 같은 예시 제외)       T1 TOC 줄 형식(번호·들여쓰기·파일 이름)   T2 TOC 번호와 파일 이름 앞부분 불일치
  T3 README 첫 줄이 "# 책 제목" 이 아님
  E  tools/check_ebook.py 가 찾은 문제 (EPUB·PDF 오류·경고)
경고(올리는 것은 막지 않음)
  W-메일   책에 나온 이메일 주소 목록(주소마다 한 번). 예시(…example…, .invalid, xxxx, trainee…)는 빼고 보여 줌 → 실제 주소면 가림
  W-그림   이미 올린 그림 파일을 같은 이름으로 고침(위키독스는 경로로 그림을 기억 → 새 이름으로)
  W-압축   downloads/<이름>/ 이 <이름>.zip 보다 새로움(압축을 다시 만들 것)
  W-분량   A4 100쪽 미만(본문 2,750자 = 1쪽으로 어림)
끝 줄이 '올려도 됨' 이면 통과, '고칠 것 N' 이면 위 줄을 보고 고친 뒤 다시 실행합니다.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
CHARS_PER_PAGE = 2750
MIN_PAGES = 100
TEXT_EXT = {".md", ".py", ".txt", ".ps1", ".json", ".jsonl", ".csv", ".yaml", ".yml", ".sql", ".html", ".gs"}
SECRET_PATTERNS = [
    ("Supabase secret 키", re.compile(r"sb_secret_[A-Za-z0-9_-]{10,}")),
    ("Supabase publishable 키", re.compile(r"sb_publishable_[A-Za-z0-9_-]{10,}")),
    ("JWT(옛 Supabase 키 모양)", re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.")),
    ("Hugging Face 토큰", re.compile(r"\bhf_[A-Za-z0-9]{20,}")),
    ("GitHub 토큰", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("Google API 키", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}")),
    ("실제 Supabase 프로젝트 주소", re.compile(r"https://[a-z0-9]{20}\.supabase\.co")),
]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SAFE_EMAIL = re.compile(r"example|noreply|no-reply|xxx|trainee|\.invalid$|\.test$|@anthropic\.com$|"
                        r"@users\.noreply\.github\.com$", re.I)
PLACEHOLDER = re.compile(r"abcdef|xxxx|\.\.\.|(.)\1{5,}|0123456|123456", re.I)   # 설명용 가짜 값
SCHOOL_CODE = re.compile(r"SD_SCHUL_CODE\s*[=:]\s*[\"']?(\d{7})")
PRIVATE_DIR = "_학생자료"   # 학생 세특 자료(이름·학번·제출물). git·GitHub·위키독스에 올리지 않음
TOC_LINE = re.compile(r"^(?P<indent> *)- \[(?P<num>\d{2}(?:-\d+)?)\. [^\]]+\]\(pages/(?P<file>[A-Za-z0-9-]+\.md)\)\s*$")

errors: list[str] = []
warnings: list[str] = []


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip() if r.returncode == 0 else ""


def err(code: str, where: str, text: str) -> None:
    errors.append(code)
    print(f"{code} {where}  {text.strip()[:110]}")


def warn(code: str, where: str, text: str) -> None:
    warnings.append(code)
    print(f"{code} {where}  {text.strip()[:110]}")


def personal_tokens(extra: list[str]) -> list[str]:
    toks = {git("config", "user.name"), git("config", "user.email")}
    m = re.search(r"github\.com[/:]([^/]+)/", git("remote", "get-url", "origin"))
    if m:
        toks.add(m.group(1))
    toks.update(extra)
    return sorted(t for t in toks if t and len(t) >= 3)


def published_files() -> list[Path]:
    """git 에 올라갈 파일(이미 올린 것 + 새 파일, .gitignore 로 빠진 것 제외)."""
    out = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    return [ROOT / f for f in out.split("\0") if f and (ROOT / f).is_file()]


def check_secrets(files: list[Path], tokens: list[str]) -> None:
    seen_mail: set[str] = set()
    for p in files:
        if p.suffix.lower() not in TEXT_EXT:
            continue
        rel = p.relative_to(ROOT).as_posix()
        try:
            lines = p.read_text(encoding="utf-8").split("\n")
        except UnicodeDecodeError:
            continue
        for i, line in enumerate(lines, 1):
            for name, pat in SECRET_PATTERNS:
                for m in pat.finditer(line):
                    if not PLACEHOLDER.search(m.group(0)):
                        err("S1", f"{rel}:{i}", name)
            low = line.lower()
            for t in tokens:
                if t.lower() in low:
                    err("S2", f"{rel}:{i}", "개인 식별 글자 → 〈아이디〉·〈이름〉 처럼 가림")
            for e in EMAIL.findall(line):
                if not SAFE_EMAIL.search(e) and e.lower() not in seen_mail:
                    seen_mail.add(e.lower())
                    warn("W-메일", f"{rel}:{i}", f"{e} ← 예시 주소인지 확인(실제 주소면 admin.example@gmail.com 처럼)")
            for m in SCHOOL_CODE.finditer(line):
                if not PLACEHOLDER.search(m.group(1)) and len(set(m.group(1))) > 1:
                    err("S4", f"{rel}:{i}", "나이스 학교 코드 → 〈학교 코드〉")


def check_private(files: list[Path]) -> None:
    gi = ROOT / ".gitignore"
    lines = gi.read_text(encoding="utf-8").split("\n") if gi.is_file() else []
    if not any(ln.strip().strip("/") == PRIVATE_DIR for ln in lines):
        err("S6", ".gitignore", f"{PRIVATE_DIR}/ 줄이 없음 → 학생 자료가 커밋될 수 있음")
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        if rel.split("/", 1)[0] == PRIVATE_DIR:
            err("S6", rel, "학생 자료가 git 에 들어감 → git rm --cached 로 빼고, 이미 커밋했으면 push 하지 말고 물어볼 것")


def check_toc() -> None:
    readme = ROOT / "README.md"
    first = readme.read_text(encoding="utf-8").split("\n", 1)[0] if readme.is_file() else ""
    if not re.match(r"# \S", first):
        err("T3", "README.md:1", first or "(README.md 없음)")
    toc = ROOT / "TOC.md"
    if not toc.is_file():
        err("T1", "TOC.md", "TOC.md 없음")
        return
    for i, line in enumerate(toc.read_text(encoding="utf-8").split("\n"), 1):
        if not line.strip() or line.startswith("# "):
            continue
        m = TOC_LINE.match(line)
        if not m:
            err("T1", f"TOC.md:{i}", line + "  ← '- [01-1. 제목](pages/01-1-이름.md)', 하위는 2칸 들여쓰기")
            continue
        depth = len(m.group("indent")) // 2
        if len(m.group("indent")) % 2 or ("-" in m.group("num")) != (depth == 1):
            err("T1", f"TOC.md:{i}", line + "  ← 장(01)은 들여쓰기 없이, 쪽(01-1)은 2칸")
        if not m.group("file").startswith(m.group("num") + "-") and m.group("file") != m.group("num") + ".md":
            err("T2", f"TOC.md:{i}", f"번호 {m.group('num')} ↔ 파일 {m.group('file')}")


def check_ebook() -> None:
    tool = ROOT / "tools" / "check_ebook.py"
    if not tool.is_file():
        warn("W-점검", "tools/check_ebook.py", "없음 — 전자책 점검을 건너뜀")
        return
    r = subprocess.run([sys.executable, str(tool)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    lines = [ln for ln in r.stdout.split("\n") if ln.strip()]
    for ln in lines[:-1]:
        (err if ln.startswith("E") else warn)(ln.split(" ", 1)[0], "check_ebook", ln.split(" ", 1)[-1])
    print("check_ebook: " + (lines[-1] if lines else "출력 없음"))


def check_assets() -> None:
    for row in git("diff", "--name-status", "HEAD", "--", "assets").split("\n"):
        parts = row.split("\t")
        if len(parts) == 2 and parts[0] == "M":
            warn("W-그림", parts[1], "이미 올린 그림을 같은 이름으로 고침 → 새 이름(…-v2.png)으로 저장하고 쪽 링크를 바꿀 것")


def check_downloads() -> None:
    dl = ROOT / "downloads"
    if not dl.is_dir():
        return
    skip = ("__pycache__", ".pyc", "preview.html")
    for folder in sorted(d for d in dl.iterdir() if d.is_dir()):
        z = dl / (folder.name + ".zip")
        if not z.is_file():
            continue
        newest = max((f.stat().st_mtime for f in folder.rglob("*")
                      if f.is_file() and not any(s in f.as_posix() for s in skip)
                      and "teacher" not in f.relative_to(folder).parts), default=0)
        if newest > z.stat().st_mtime + 1:
            warn("W-압축", f"downloads/{folder.name}/", f"{z.name} 보다 새 파일 있음 → tools/make_*_zip.py 다시 실행")


def check_size() -> int:
    chars = sum(len(p.read_text(encoding="utf-8")) for p in (ROOT / "pages").glob("*.md"))
    pages = chars // CHARS_PER_PAGE
    if pages < MIN_PAGES:
        warn("W-분량", "pages/", f"약 {pages}쪽 (위키독스 전자책 배포 조건 A4 {MIN_PAGES}쪽 이상)")
    return pages


def main() -> int:
    ap = argparse.ArgumentParser(description="위키독스 책 push 전 종합 점검")
    ap.add_argument("--extra", action="append", default=[], help="더 숨길 글자 (여러 번 줄 수 있음)")
    a = ap.parse_args()
    files = published_files()
    check_private(files)
    check_secrets(files, personal_tokens(a.extra))
    check_toc()
    check_ebook()
    check_assets()
    check_downloads()
    pages = check_size()
    n_pages = len(list((ROOT / "pages").glob("*.md")))
    print(f"\n파일 {len(files)}개 · 쪽 파일 {n_pages}개 · 본문 약 A4 {pages}쪽 · 경고 {len(warnings)}")
    print("올려도 됨" if not errors else f"고칠 것 {len(errors)}: " +
          ", ".join(f"{c} {errors.count(c)}" for c in sorted(set(errors))))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
