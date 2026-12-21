"""Run the documented cases and turn JUnit results into a traceable protocol."""
import html
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/lab3-evidence"


def main():
    lines = (ROOT / "docs/lab3.md").read_text().splitlines()
    cases = [line.strip("|").split("|") for line in lines if line.startswith("| TC-")]
    OUT.mkdir(exist_ok=True)
    selectors = {name.strip() for case in cases for name in case[-1].split(",")}
    junit = OUT / "junit.xml"
    execution = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--runxfail", "--tb=short", "--junitxml", str(junit),
         "-k", " or ".join(sorted(selectors))],
        cwd=ROOT, capture_output=True, text=True,
    )
    (OUT / "pytest.txt").write_text(execution.stdout + execution.stderr)
    if execution.returncode not in (0, 1):
        raise SystemExit(execution.returncode)
    tests = list(ET.parse(junit).iter("testcase"))
    counts = dict.fromkeys(("Passed", "Failed", "Blocked"), 0)
    rows = []
    for case in cases:
        case_id, _, _, _, title, _, _, _, names = map(str.strip, case)
        patterns = [name.strip() for name in names.split(",")]
        results = []
        matched = set()
        for test in tests:
            name = test.attrib["name"]
            base = name.split("[")[0]
            if base not in patterns:
                continue
            matched.add(base)
            issue = next(iter(test), None)
            status = "Passed"
            detail = "Ожидаемый результат подтверждён проверками."
            if issue is not None:
                status = ("Failed" if issue.tag == "failure" or issue.get("type") == "pytest.xfail"
                          else "Blocked")
                detail = issue.get("message", "")
                defect = re.search(r"bug(\d\d)", name)
                if status == "Failed" and defect:
                    detail = f"Требование нарушено. BUG-{defect[1]}. {detail}"
            results.append((name, status, detail))
        status = ("Blocked" if set(patterns) != matched or any(r[1] == "Blocked" for r in results)
                  else "Failed" if any(r[1] == "Failed" for r in results) else "Passed")
        counts[status] += 1
        content = "".join(f"<li><code>{html.escape(n)}</code> — {s}. {html.escape(d)}</li>"
                          for n, s, d in results)
        rows.append(f'<tr class="{status}"><th>{case_id}</th><td>{html.escape(title)}</td>'
                    f'<td>{status}</td><td><ul>{content}</ul></td></tr>')
    planned = len(cases)
    executed = counts["Passed"] + counts["Failed"]
    requirements = set(re.findall(r"FR-\d+", " ".join(case[2] for case in cases)))
    summary = (f"{planned} кейсов: {counts['Passed']} Passed, {counts['Failed']} Failed, "
               f"{counts['Blocked']} Blocked. Выполнение {executed / planned:.1%}, "
               f"успех {counts['Passed'] / executed:.1%}, покрытие FR {len(requirements)}/23."
               if executed else "Выполненных кейсов нет.")
    (OUT / "report.html").write_text(
        '<!doctype html><html lang="ru"><meta charset="utf-8"><title>ЛР3 — протокол</title>'
        '<style>body{font:16px system-ui;margin:28px;color:#182334}table{border-collapse:collapse;'
        'width:100%}td,th{border:1px solid #d8e0ed;text-align:left;padding:8px}code{overflow-wrap:anywhere}'
        'ul{padding-left:18px;margin:0}.Failed{background:#fff0ef}.Passed{background:#edf9ed}</style>'
        f'<h1>ЛР3 · Протокол тестирования</h1><p>{summary}</p>'
        '<table><thead><tr><th>ID</th><th>Кейс</th><th>Статус</th><th>Фактический результат</th>'
        '</tr></thead><tbody>' + "".join(rows) + '</tbody></table></html>'
    )
    print(summary)
    return int(bool(counts["Blocked"]))


if __name__ == "__main__":
    raise SystemExit(main())
