"""Run the submission checks using isolated databases and write their outputs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="a new directory for the verification output")
    parser.add_argument("--browser", action="store_true", help="also run Edge and Chrome browser checks")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)

    cases = [("models", ["manage.py", "makemigrations", "--check", "--dry-run"]),
             ("django-tests", ["manage.py", "test", "blogs", "accounts"])]
    phases = ["backfill", "backfill-retention"]
    if args.browser:
        phases.extend(["backfill-retention-mobile", "submission-mobile"])
    for phase in phases:
        cases.append((phase, ["tools/verify_reading_continuity.py", ".", phase, "--out", str(output / phase)]))

    statuses = {}
    for name, command in cases:
        result = subprocess.run([sys.executable, "-X", "utf8", *command], cwd=root,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                encoding="utf-8", errors="replace")
        (output / f"{name}.txt").write_text(result.stdout, encoding="utf-8")
        statuses[name] = result.returncode
        print(f"{name}: {'OK' if result.returncode == 0 else 'FAILED'}", flush=True)

    (output / "summary.json").write_text(json.dumps(statuses, indent=2) + "\n", encoding="utf-8")
    return int(any(statuses.values()))


if __name__ == "__main__":
    sys.exit(main())
