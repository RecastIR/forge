"""Check authored Markdown relative files and GitHub-style heading anchors."""
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

root = Path(sys.argv[1]).resolve()
base = "7fbe6166c1f8680f4a3e404ddbaa07da5f6475bf"
paths = subprocess.check_output([
    "git", "-C", str(root), "diff", "--name-only", "--diff-filter=AM",
    base, "--", "*.md",
]).decode().splitlines()
paths += subprocess.check_output([
    "git", "-C", str(root), "ls-files", "--others", "--exclude-standard", "--", "*.md",
]).decode().splitlines()


def anchors(path):
    used, result, fenced = {}, set(), False
    for line in path.read_text().splitlines():
        if line.startswith("```") or line.startswith("~~~"):
            fenced = not fenced
        if fenced:
            continue
        match = re.match(r"^#{1,6}\s+(.+?)(?:\s+#+)?$", line)
        if match:
            heading = re.sub(r"<[^>]*>", "", match[1]).lower()
            slug = re.sub(r"[^\w\-\s]", "", heading).replace(" ", "-")
            ordinal = used.get(slug, 0)
            result.add(slug if ordinal == 0 else f"{slug}-{ordinal}")
            used[slug] = ordinal + 1
        result.update(re.findall(r'<a\s+(?:id|name)=["\']([^"\']+)', line))
    return result


checked, errors = [], []
for name in sorted(set(paths)):
    source = root / name
    if not source.is_file():
        continue
    for match in re.finditer(r"\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)", source.read_text()):
        target = match[1]
        parsed = urlsplit(target)
        if parsed.scheme or parsed.netloc:
            continue
        destination = (source.parent / unquote(parsed.path)).resolve() if parsed.path else source
        if not destination.exists():
            errors.append({"source": name, "target": target, "error": "missing-file"})
            continue
        if parsed.fragment and destination.suffix == ".md" and unquote(parsed.fragment) not in anchors(destination):
            errors.append({"source": name, "target": target, "error": "missing-heading-anchor"})
        checked.append({"source": name, "target": target})
print(json.dumps({"base": base, "markdown_files": len(set(paths)),
                  "relative_links_checked": len(checked), "errors": errors}, indent=2))
sys.exit(bool(errors))
