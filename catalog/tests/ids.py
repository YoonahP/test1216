"""기능 · 테스트 ID 검사의 공통 로직 (CLAUDE.md 「이름 규칙」의 「ID 규칙」).

`catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`가 가져다 쓴다.
읽는 것: `notes/FEATURE_MAP.md`(매핑) · 각 앱 `tests/test_N_features.py` · `test_N_problem.py`의 주석 · `notes/keep-N.md`.
각 검사는 어긋난 곳을 설명하는 문장 목록을 돌려준다. 빈 목록이면 통과다.

- 문제 1(`test_1_*`)은 베이스라인 뒤라 고칠 수 없고 ID 주석이 없다. 그래서 주석 대조는 문제 2 · 3부터 한다
  (형식 · 중복 · 「매핑의 테스트 이름이 실제로 있나」는 문제 1 행도 본다).
- 매핑의 테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = ROOT / "notes" / "FEATURE_MAP.md"
TEST_DIRS = [ROOT / "catalog" / "tests", ROOT / "reservations" / "tests"]

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")
FIRST_PROBLEM_WITH_COMMENT_IDS = 2

FEATURE_ID = re.compile(r"^F-(CATALOG|PRICING|PICKUP|COMMON)-(\d{3})$")
TEST_ID = re.compile(r"^T-(CATALOG|PRICING|PICKUP|COMMON)-(\d{3})-(FUNC|REG|INT|PERF)-(\d{3})$")
FEATURE_ID_IN_TEXT = re.compile(r"(?<![A-Za-z-])F-[A-Z]+-\d{3}")
TEST_ID_IN_TEXT = re.compile(r"T-[A-Z]+-\d{3}-[A-Z]+-\d{3}")
TEST_FILE = re.compile(r"^test_(\d+)_(features|problem)\.py$")
DEF_LINE = re.compile(r"^\s*def (test_\w+)\(")


class MapRow:
    def __init__(self, lineno, cells):
        self.lineno = lineno
        self.cells = cells
        self.feature_id = cells[0] if cells else ""
        self.name = cells[1] if len(cells) > 1 else ""
        self.tests = []  # (테스트 ID, 테스트 이름); 칸이 비면 빈 목록
        self.bad_tests = []  # 「ID → 이름」 꼴이 아닌 조각
        if len(cells) >= 4:
            for part in re.split(r"<br\s*/?>", cells[3]):
                part = part.strip()
                if not part:
                    continue
                if "→" in part:
                    tid, tname = (p.strip() for p in part.split("→", 1))
                    self.tests.append((tid, tname))
                else:
                    self.bad_tests.append(part)


def read_map_rows():
    """매핑에서 기능 행(첫 칸이 `F-`로 시작하는 줄)을 읽는다."""
    rows = []
    for number, line in enumerate(MAP_PATH.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("| F-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        rows.append(MapRow(number, cells))
    return rows


def scan_tests():
    """테스트 파일에서 `def test_…`와 바로 위 주석을 읽는다. {이름: 정보}"""
    found = {}
    for folder in TEST_DIRS:
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("test_*.py")):
            matched = TEST_FILE.match(path.name)
            if not matched:
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
            for index, line in enumerate(lines):
                def_match = DEF_LINE.match(line)
                if not def_match:
                    continue
                comment = ""
                above = index - 1
                while above >= 0 and not lines[above].strip():
                    above -= 1
                if above >= 0 and lines[above].strip().startswith("#"):
                    comment = lines[above].strip()
                found.setdefault(
                    def_match.group(1),
                    {"problem": int(matched.group(1)), "file": path.relative_to(ROOT).as_posix(),
                     "line": index + 1, "comment": comment},
                )
    return found


def check_format(rows):
    errors = []
    for row in rows:
        where = f"FEATURE_MAP.md {row.lineno}줄 {row.feature_id}"
        if len(row.cells) != 5:
            errors.append(f"{where}: 칸이 {len(row.cells)}개다(기능 ID | 기능 | 코드 | 테스트 | 검증 기준 번호 = 5개)")
            continue
        feature = FEATURE_ID.match(row.feature_id)
        if not feature:
            errors.append(f"{where}: 기능 ID 형식이 F-{{DOMAIN}}-{{NNN}}이 아니다(DOMAIN은 {' · '.join(DOMAINS)})")
        for piece in row.bad_tests:
            errors.append(f"{where}: 테스트 칸 「{piece}」가 「테스트 ID → 이름」 꼴이 아니다")
        for tid, tname in row.tests:
            test = TEST_ID.match(tid)
            if not test:
                errors.append(
                    f"{where}: 테스트 ID 「{tid}」 형식이 T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}}이 아니다(TYPE은 {' · '.join(TYPES)})"
                )
            elif feature and (test.group(1), test.group(2)) != (feature.group(1), feature.group(2)):
                errors.append(f"{where}: 테스트 ID 「{tid}」의 DOMAIN · 앞 번호가 기능 ID와 다르다")
            if not tname:
                errors.append(f"{where}: 테스트 ID 「{tid}」에 테스트 이름이 없다")
    return errors


def check_duplicates(rows):
    errors = []
    for label, values in (
        ("기능 ID", [row.feature_id for row in rows]),
        ("테스트 ID", [tid for row in rows for tid, _ in row.tests]),
        ("테스트 이름", [tname for row in rows for _, tname in row.tests]),
    ):
        seen = set()
        for value in values:
            if value in seen:
                errors.append(f"FEATURE_MAP.md: {label} 「{value}」가 두 번 나온다")
            seen.add(value)
    return errors


def check_mapped_tests_exist(rows):
    """매핑 테스트 칸에 적힌 이름이 실제 테스트 파일에 있는지 본다(칸이 빈 행은 건너뛴다)."""
    found = scan_tests()
    return [
        f"FEATURE_MAP.md {row.lineno}줄 {row.feature_id}: 테스트 {tid} → {tname}이(가) 어느 테스트 파일에도 없다"
        for row in rows
        for tid, tname in row.tests
        if tname not in found
    ]


def check_comments(rows, problem):
    """매핑의 테스트와 문제 N 테스트 파일의 주석이 서로 맞는지 본다."""
    errors = []
    found = scan_tests()
    mapped = {tname: (row, tid) for row in rows for tid, tname in row.tests}

    for tname, (row, tid) in mapped.items():
        info = found.get(tname)
        if info is None:
            continue  # 없는 테스트는 check_mapped_tests_exist가 알린다
        if info["problem"] != problem or problem < FIRST_PROBLEM_WITH_COMMENT_IDS:
            continue
        where = f"{info['file']}:{info['line']} {tname}"
        comment = info["comment"]
        if tid not in comment:
            errors.append(f"{where}: 바로 위 주석 끝에 테스트 ID {tid}가 없다")
        if row.feature_id not in comment:
            errors.append(f"{where}: 바로 위 주석에 기능 ID {row.feature_id}가 없다")
        if row.name and row.name not in comment:
            errors.append(f"{where}: 바로 위 주석의 기능 이름이 매핑의 「{row.name}」과 다르다")

    for tname, info in found.items():
        if info["problem"] != problem or problem < FIRST_PROBLEM_WITH_COMMENT_IDS:
            continue
        where = f"{info['file']}:{info['line']} {tname}"
        ids = TEST_ID_IN_TEXT.findall(info["comment"])
        if not ids:
            errors.append(f"{where}: 바로 위 주석에 테스트 ID가 없다")
        for tid in ids:
            if tid not in {t for r in rows for t, _ in r.tests}:
                errors.append(f"{where}: 주석의 {tid}가 매핑에 없다")
            elif mapped.get(tname, (None, None))[1] != tid:
                errors.append(f"{where}: 주석의 {tid}가 매핑의 이 테스트 ID와 다르다")
    return errors


def check_checklist(rows, problem):
    """`notes/keep-N.md`의 줄 앞 기능 ID가 형식 · 중복 · 매핑의 기능 이름과 맞는지 본다.

    ID를 붙인 줄만 본다. 매핑에 아직 행이 없는 ID는 건너뛴다.
    """
    errors = []
    path = ROOT / "notes" / f"keep-{problem}.md"
    if not path.is_file():
        return errors
    names = {row.feature_id: row.name for row in rows}
    seen = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        match = FEATURE_ID_IN_TEXT.search(line)
        if not match or not line.lstrip("- ★").lstrip().startswith("F-"):
            continue
        fid = match.group(0)
        where = f"notes/keep-{problem}.md {number}줄 {fid}"
        if not FEATURE_ID.match(fid):
            errors.append(f"{where}: 기능 ID 형식이 맞지 않는다")
        if fid in seen:
            errors.append(f"{where}: 같은 파일에 기능 ID가 두 번 나온다")
        seen.add(fid)
        if fid not in names:
            continue  # 문제 2 · 3 행은 담당의 보고 뒤에 매핑에 더한다. 행이 생기기 전에는 건너뛴다.
        if names[fid] not in line:
            errors.append(f"{where}: 줄의 기능 이름이 매핑의 「{names[fid]}」과 다르다")
    return errors
