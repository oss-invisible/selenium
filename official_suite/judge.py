"""The one verdict of the official suite, and which sides a round has to run.

`plan <base>` prints `sides=[...]`: the stock side runs only when the version of this package, the commit of the suite or one of the lists
differs from <base>. `judge <reports> <out> [--stock] [--base <commit>] [--release]` reads `r-<side>-<os>-<part>/part.json` and is red when:

- a test of stock.tsv did not run on this package, or a test ran that stock.tsv does not hold;
- a test does not end here as it ends on the stock client and differences.tsv does not list it, or it is listed and now does (remove the line);
- a listed test of a refused feature fails with a message that does not name it (groups.tsv);
- a test of hand.py is listed, did not end, or one of its two proofs did not pass on both sides (it is not compared with stock);
- with --stock, the fresh outcomes of stock are not those of stock.tsv (a test of STOCK_RACE in hand.py: its proof has to pass there);
- against <base>, on the same commit of the suite, differences.tsv gained a line or stock.tsv lost a test;
- the version of this package differs from <base> (or --release) and a line of differences.tsv belongs to a group still open;
- a group says in `fixed_by` which newer engine does what only the engine can (`firefox-<n>`): an open group does not stop a release
  then, and on that engine or a newer one its lines are red. `fixed_by` is taken only from a group of class `engine` with a
  message and a source. The engine of a round is the first number of this package.
"""
import csv
import json
import pathlib
import re
import subprocess
import sys

from hand import HAND, STOCK_ERROR_RACE, STOCK_RACE

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SYSTEMS = ("linux", "windows")
LISTS = ("SHA", "differences.tsv", "groups.tsv", "hand.py", "proofs/hand_proof_tests.py", "proofs/lab_tests.py", "proofs/race_proof_tests.py", "rules.py", "stock.tsv")


def table(text: str):
    lines = [line for line in text.splitlines() if line and not line.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE))


def read_stock(text: str) -> dict:
    """{(system, test): outcome}"""
    return {(system, row["test"]): row[system] for row in table(text) for system in SYSTEMS if row[system] != "-"}


def read_differences(text: str) -> dict:
    """{(system, test): group}"""
    rows = table(text)
    out = {(row["system"], row["test"]): row["group"] for row in rows}
    if len(out) != len(rows):
        raise ValueError("differences.tsv lists a test twice for one system")
    return out


FIXED_BY = re.compile(r"firefox-(\d+)")

# Two failure messages with nothing in common: a `message` of groups.tsv that takes both names no failure.
UNRELATED = ("zq 0", "AssertionError: kx")


def engine_in_use() -> int:
    return int(version_of((ROOT / "pyproject.toml").read_text(encoding="utf-8")).split(".")[0])


def fixing_engine(group: dict):
    """The engine that ends the difference of this group; None when the group does not say it, or says it where it cannot."""
    said = FIXED_BY.fullmatch(group.get("fixed_by") or "")
    message = group.get("message") or "-"
    named = message != "-" and not all(re.search(message, sentence) for sentence in UNRELATED)
    return int(said.group(1)) if said and group.get("class") == "engine" and named and group.get("source") else None


def read_reports(root) -> tuple:
    """({(side, system): {test: (outcome, message)}}, the files that are broken)"""
    results, broken = {}, []
    for folder in sorted(pathlib.Path(root).glob("r-*")):
        _, side, system, _part = folder.name.split("-")
        report = folder / "part.json"
        if not report.exists():
            broken.append(f"{folder.name}: no part.json")
            continue
        data = json.loads(report.read_text(encoding="utf-8"))
        results.setdefault((side, system), {}).update({test: tuple(value) for test, value in data["tests"].items()})
        broken += [f"{folder.name}: {name}: {why}" for name, why in sorted(data["broken"].items())]
    return results, broken


def read_outside(root) -> dict:
    """{test: hosts} of the tests that ran on neither side (rules.py, the laboratory)."""
    found = {}
    for report in sorted(pathlib.Path(root).glob("r-*/part.json")):
        found.update(json.loads(report.read_text(encoding="utf-8")).get("outside", {}))
    return found


def judge(stock, differences, groups, results, broken, fresh_stock=False, release=False, hand=HAND, races=STOCK_RACE,
          error_races=STOCK_ERROR_RACE, engine=None) -> list:
    reds = [f"broken: {line}" for line in broken]
    reds += [f"group {name}: fixed_by takes class engine, a message that names the failure, a source and firefox-<n>"
             for name, group in sorted(groups.items()) if group.get("fixed_by") and fixing_engine(group) is None]
    engine = engine_in_use() if engine is None else engine
    for key, group in sorted(differences.items()):
        fixer = fixing_engine(groups[group]) if group in groups else None
        if group not in groups:
            reds.append(f"{key}: group {group} is not in groups.tsv")
        elif fixer is not None and fixer <= engine:
            reds.append(f"{key}: group {group} is fixed by firefox-{fixer} and the engine in use is firefox-{engine}: remove its line")
        elif release and groups[group]["open"] == "yes" and fixer is None:
            reds.append(f"{key}: group {group} is still open, a release cannot carry it")
        if key not in stock:
            reds.append(f"{key}: listed in differences.tsv and not in stock.tsv")
    for system in SYSTEMS:
        ours = results.get(("ours", system), {})
        for (name_system, test), expected in sorted(stock.items()):
            if name_system != system:
                continue
            if test not in ours:
                reds.append(f"{system} {test}: did not run on this package")
                continue
            outcome, message = ours[test]
            if test in races.values():
                continue
            if test in hand:
                if outcome not in ("passed", "failed"):
                    reds.append(f"{system} {test}: {outcome}: a test of hand.py still has to run to its end: {message}")
                if (system, test) in differences:
                    reds.append(f"{system} {test}: in hand.py and in differences.tsv: remove its line from differences.tsv")
                for proof in hand[test]:
                    on_stock, here = stock.get((system, proof), "missing"), ours.get(proof, ("missing",))[0]
                    if (on_stock, here) != ("passed", "passed"):
                        reds.append(f"{system} {test}: its proof {proof} is {here} here and {on_stock} on stock")
                continue
            group = differences.get((system, test))
            if group is None:
                if outcome != expected:
                    reds.append(f"{system} {test}: {outcome}, stock {expected}, not listed: {message}")
            elif outcome == expected:
                reds.append(f"{system} {test}: {outcome} as stock: remove its line from differences.tsv")
            elif group in groups and groups[group]["message"] != "-" and not re.search(groups[group]["message"], message):
                reds.append(f"{system} {test}: listed as {group} and the message does not name the refused feature: {message}")
        reds += [f"{system} {test}: ran and is not in stock.tsv" for test in sorted(ours) if (system, test) not in stock]
        if fresh_stock:
            fresh = results.get(("stock", system), {})
            for test in sorted({t for s, t in stock if s == system} | set(fresh)):
                was, now = stock.get((system, test)), fresh.get(test, ("missing",))[0]
                if test in races:
                    proof = races[test]
                    if (stock.get((system, proof)), fresh.get(proof, ("missing",))[0]) != ("passed", "passed"):
                        reds.append(f"{system} {test}: its proof {proof} has to pass on stock")
                elif was != now and not (
                        now == "failed" and test in error_races and re.fullmatch(error_races[test], fresh[test][1])):
                    reds.append(f"{system} {test}: stock.tsv says {was}, stock gave {now}")
    return reds


def shortened(base_stock, stock, base_differences, differences) -> list:
    reds = [f"{key}: a new line of differences.tsv: the list may only shorten" for key in sorted(set(differences) - set(base_differences))]
    reds += [f"{key}: stock.tsv lost this test" for key in sorted(set(base_stock) - set(stock))]
    return reds


def proposed(out: pathlib.Path, stock, differences, results, fresh_stock) -> None:
    """The two lists as this round would write them: what to copy when a line has to go or stock has to be read again."""
    if fresh_stock:
        stock = {(system, test): value[0] for (side, system), tests in results.items() if side == "stock" for test, value in tests.items()}
    now = {}
    for (system, test), expected in stock.items():
        value = results.get(("ours", system), {}).get(test)
        if value is not None and value[0] != expected and test not in HAND and test not in STOCK_RACE.values():
            now[(system, test)] = differences.get((system, test), "F203z")
    out.mkdir(parents=True, exist_ok=True)
    head = (HERE / "stock.tsv").read_text(encoding="utf-8").splitlines()[0]
    names = sorted({test for _, test in stock})
    rows = [head, "test\tlinux\twindows"] + ["\t".join([t, stock.get(("linux", t), "-"), stock.get(("windows", t), "-")]) for t in names]
    (out / "stock.tsv").write_bytes(("\n".join(rows) + "\n").encode())
    rows = ["test\tsystem\tgroup"] + [f"{test}\t{system}\t{now[(system, test)]}" for system, test in sorted(now, key=lambda k: (k[1], k[0]))]
    (out / "differences.tsv").write_bytes(("\n".join(rows) + "\n").encode())


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def at(base: str, path: str):
    """The file at <base>, None when <base> does not hold it. A <base> that cannot be read is an error, never "no file"."""
    if git("cat-file", "-e", base + "^{commit}").returncode:
        raise SystemExit(f"the base commit {base} is not in this checkout")
    got = git("show", f"{base}:{path}")
    return got.stdout if got.returncode == 0 else None


def version_of(pyproject: str) -> str:
    return re.search(r'(?m)^version = "([^"]+)"', pyproject).group(1)


def stock_needed(base: str) -> bool:
    for name in LISTS:
        if at(base, f"official_suite/{name}") != (HERE / name).read_text(encoding="utf-8"):
            return True
    return raises_the_version(base)


def raises_the_version(base: str) -> bool:
    """A change that raises the number of the package is a release: no open group may stay."""
    return version_of(at(base, "pyproject.toml")) != version_of((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def main(argv) -> int:
    if argv[0] == "plan":
        print("sides=" + json.dumps(["ours", "stock"] if stock_needed(argv[1]) else ["ours"]))
        return 0
    reports, out = argv[1], pathlib.Path(argv[2])
    flags = argv[3:]
    fresh = "--stock" in flags
    release = "--release" in flags or ("--base" in flags and raises_the_version(flags[flags.index("--base") + 1]))
    stock = read_stock((HERE / "stock.tsv").read_text(encoding="utf-8"))
    differences = read_differences((HERE / "differences.tsv").read_text(encoding="utf-8"))
    groups = {row["group"]: row for row in table((HERE / "groups.tsv").read_text(encoding="utf-8"))}
    results, broken = read_reports(reports)
    reds = judge(stock, differences, groups, results, broken, fresh, release)
    outside = read_outside(reports)
    print(f"{len(outside)} tests run on neither side, they name a host outside the laboratory:")
    for test, hosts in sorted(outside.items()):
        print(f"  {test}: {', '.join(hosts)}")
    if "--base" in flags:
        base = flags[flags.index("--base") + 1]
        if at(base, "official_suite/SHA") == (HERE / "SHA").read_text(encoding="utf-8"):
            reds += shortened(read_stock(at(base, "official_suite/stock.tsv")), stock,
                              read_differences(at(base, "official_suite/differences.tsv")), differences)
    proposed(out, stock, differences, results, fresh)
    (out / "red.txt").write_text("".join(line + "\n" for line in reds), encoding="utf-8")
    print(f"{len(stock)} tests expected, {len(differences)} listed differences, {len(reds)} red")
    print("\n".join(reds[:200]))
    return 1 if reds else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
