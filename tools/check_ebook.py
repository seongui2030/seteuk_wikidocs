"""위키독스 전자책(EPUB·PDF) 만들기 전 점검. 저장소 맨 위 폴더에서 실행: python tools/check_ebook.py
ebook-maker 에서 실제로 나온 오류·경고를 미리 찾는다. 모두 0 이면 끝에 '문제 없음' 을 출력한다.
  E1 1단계 제목(#)            E2 첫 줄이 쪽 제목(## …)      E3 코드 밖 역슬래시+영문·숫자
  E4 없는 그림 파일            E5 TOC 링크와 쪽 파일 불일치
  W1 코드 영역의 이모지(코드 상자, 인라인 코드, 한 줄의 첫~마지막 백틱 사이)
  W2 가로 구분선(---, ***, ___)  W3 그림 파일 이름에 영문·숫자·하이픈·밑줄·점 밖의 글자
  W4 코드 글꼴에 없는 글자(원문자 ①~⑩, ℃, ∛, ∠, ★, ☆, ⏭): 코드 상자·인라인 코드에서 빈 네모로 나옴
     -> 따옴표 안은 이스케이프(\u2460), 주석·출력은 (1) 로. 본문 글꼴에는 있으므로 본문은 괜찮음
"""
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
BMP_EMOJI = "⌚⌛⏩-⏬⏰⏳◽◾☔☕♈-♓♿⚓⚡⚪⚫" \
            "⚽⚾⛄⛅⛎⛔⛪⛲⛳⛵⛺⛽✅✊✋✨❌" \
            "❎❓-❕❗➕-➗➰➿⬛⬜⭐⭕"
EMOJI = re.compile("[\U0001F000-\U0001FAFF" + BMP_EMOJI + "]|[^\\s\\w]️")
INLINE = re.compile(r"(`+)(.+?)\1")                       # `코드`, `` 코드 ` 안 백틱 ``
MATH = re.compile(r"\$\$.+?\$\$|\$[^$\n]+\$")
IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")
NO_CODE_GLYPH = re.compile("[\u2460-\u2469\u2103\u221b\u2220\u2605\u2606\u23ed]")   # 위키독스 PDF 코드 글꼴에 없음(12-16 v2)
problems = []


def report(code, page, line, text):
    problems.append(code)
    print(f"{code} {page}:{line}  {text.strip()[:100]}")


pages = sorted((ROOT / "pages").glob("*.md"))
toc_text = (ROOT / "TOC.md").read_text(encoding="utf-8") if (ROOT / "TOC.md").is_file() else ""
titles = {n: t.strip() for t, n in re.findall(r"\[([^\]]+)\]\(pages/([^)]+\.md)\)", toc_text)}
for p in pages:
    lines = p.read_text(encoding="utf-8").split("\n")
    first = re.match(r"#{1,2}\s+(.*)", lines[0])
    if first and (first.group(1).strip() == titles.get(p.name) or re.match(r"\d+(-\d+)?\.\s", first.group(1))):
        report("E2", p.name, 1, lines[0])      # 첫 줄이 쪽 제목과 같음(제목은 TOC 에서 자동 표시)
    in_code = False
    for i, line in enumerate(lines, 1):
        if line.lstrip().startswith(("```", "~~~")):
            in_code = not in_code
            continue
        if in_code:
            if EMOJI.search(line):
                report("W1", p.name, i, line)
            if NO_CODE_GLYPH.search(line):
                report("W4", p.name, i, line)
            continue
        if re.match(r"#\s", line):
            report("E1", p.name, i, line)
        if re.fullmatch(r"\s*(-{3,}|\*{3,}|_{3,})\s*", line):
            report("W2", p.name, i, line)
        ticks = [m.start() for m in re.finditer("`", line)]
        if len(ticks) >= 2 and EMOJI.search(line[ticks[0]:ticks[-1]]):
            report("W1", p.name, i, line)
        if any(NO_CODE_GLYPH.search(m.group(2)) for m in INLINE.finditer(line)):
            report("W4", p.name, i, line)
        plain = MATH.sub("", INLINE.sub("", line))
        if re.search(r"\\[A-Za-z0-9]", plain):
            report("E3", p.name, i, line)
        for src in IMAGE.findall(INLINE.sub("", line)):
            if src.startswith(("http://", "https://")):
                continue
            target = (p.parent / src).resolve()
            if not target.is_file():
                report("E4", p.name, i, src)
            elif not re.fullmatch(r"[A-Za-z0-9._-]+", target.name):
                report("W3", p.name, i, src)

if toc_text:
    linked = set(titles)
    names = {p.name for p in pages}
    for n in sorted(linked - names):
        report("E5", "TOC.md", 0, f"쪽 파일 없음: pages/{n}")
    for n in sorted(names - linked):
        report("E5", "TOC.md", 0, f"TOC 에 없는 쪽: pages/{n}")

print(f"\n쪽 {len(pages)}개 점검: " + (", ".join(f"{c} {problems.count(c)}" for c in sorted(set(problems))) or "문제 없음"))
sys.exit(1 if problems else 0)
