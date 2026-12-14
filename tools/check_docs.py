# SPDX-License-Identifier: GPL-2.0-only
"""Check repository Markdown links and parse documented shell examples without running them."""
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def main():
    count = blocks = documents = 0
    for doc in sorted(ROOT.rglob("*.md")):
        if doc.relative_to(ROOT).parts[0] in {".git", "dist"}:
            continue
        documents += 1
        body = doc.read_text(encoding="utf-8")
        for raw in re.findall(r"\]\(([^)]+)\)", body):
            link = urlsplit(raw)
            if link.scheme or link.netloc:
                continue
            target = (doc.parent / unquote(link.path)).resolve() if link.path else doc
            target.relative_to(ROOT)
            if not target.exists():
                raise SystemExit(f"{doc.name}: missing {raw}")
            if link.fragment:
                titles = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                anchors = {re.sub(r"[^\w -]", "", t.lower()).replace(" ", "-") for t in titles}
                if unquote(link.fragment) not in anchors:
                    raise SystemExit(f"{doc.name}: missing anchor {raw}")
            count += 1
        for shell in re.findall(r"^```(?:bash|sh)\n(.*?)^```", body, re.M | re.S):
            subprocess.run(["bash", "-n"], input=shell, text=True, check=True)
            blocks += 1
    print(f"{documents} Markdown documents, {count} internal links, {blocks} shell blocks")


if __name__ == "__main__":
    main()
