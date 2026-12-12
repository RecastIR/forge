"""Keep repeated observations reviewable as one small row per sample."""
import json
from pathlib import Path


def render(value, indent=0):
    short = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    if len(short) < 165 or not isinstance(value, (list, dict)):
        return short
    if isinstance(value, list):
        start, end = "[", "]"
        items = [render(x, indent+1) for x in value]
    else:
        start, end = "{", "}"
        items = [json.dumps(k)+": "+render(v, indent+1) for k, v in value.items()]
    newline = "\n"+" "*indent
    return start+newline+" "+(","+newline+" ").join(items)+newline+end


if __name__ == "__main__":
    for folder in ("results", "xml"):
        for path in Path(__file__).resolve().parent.joinpath(folder).glob("*.json"):
            if path.stat().st_size > 8000:
                original = json.loads(path.read_bytes())
                output = render(original)+"\n"
                if json.loads(output) != original:
                    raise ValueError(path)
                path.write_text(output)
