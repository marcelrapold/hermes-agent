"""Read-only, offline contract checks and presentation previews. Python 3.11+."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent
FILES = ("SOUL.md", "examples.md", "policy.example.json")
VARIANTS = ("short", "long", "tagged")
SURFACES = ("hermes", "instructions", "system-field", "system-message", "developer-message")
SECTIONS = ("Working style", "Work", "Boundaries", "Evidence", "Response")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    check(len(dict(pairs)) == len(pairs), "duplicate JSON field")
    return dict(pairs)


def invalid_number(_):
    raise ValueError("non-finite JSON number")


def parse(text):
    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid_number)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read(name):
    path = ROOT / name
    check(path.is_file() and not path.is_symlink(), "expected local regular file")
    # Permit only platform newline differences in a checkout.
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    check(text.endswith("\n") and all(ch == "\n" or unicodedata.category(ch)[0] != "C"
                                      for ch in text), "control or format character")
    return text


def sections(source):
    rows = source.strip().split("\n\n")
    check(len(rows) == 2 * len(SECTIONS), "section count")
    for i, name in enumerate(SECTIONS):
        check(rows[2*i] == ("## " if i else "# ") + name, "section order")
        body = rows[2*i + 1]
        check(body.strip() and "\n" not in body, "one paragraph per section")
        yield name, body


def validate(manifest, texts):
    check(type(manifest) is dict and set(manifest) ==
          {"schema", "version", "source", "default_variant", "sha256"}, "manifest fields")
    check(manifest["schema"] == "agent-contract/v1" and manifest["source"] == "SOUL.md"
          and manifest["default_variant"] == "short", "unexpected contract")
    version = manifest["version"]
    check(type(version) is str and re.fullmatch(r"1\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-rc\.[1-9][0-9]*)?", version),
          "unsupported version")
    check(set(texts) == set(FILES) and manifest["sha256"] ==
          {name: digest(texts[name]) for name in FILES}, "artifact drift")
    source = texts["SOUL.md"]
    check(len(source) <= 1200 and source == source.strip() + "\n", "editorial limit or whitespace")
    list(sections(source))
    # Fixed synthetic policy only. This tool cannot provision or confer access.
    policy = parse(texts["policy.example.json"])
    check(policy == {"schema": "policy-example/v1", "mode": "simulation-only",
                     "default": "deny", "on_unknown": "deny",
                     "allowed": [{"effect": "inspect", "target": "fixture:public"}]},
          "unexpected simulation policy")


def load():
    manifest = parse(read("contract.json"))
    texts = {name: read(name) for name in FILES}
    validate(manifest, texts)
    return manifest, texts


def render(texts, variant, limit):
    check(variant in VARIANTS and type(limit) is int and limit > 0, "invalid variant or cap")
    text = texts["SOUL.md"]
    if variant == "long":
        text += "\n" + texts["examples.md"]
    elif variant == "tagged":
        rows = [f'  <section name="{name}">{escape(body)}</section>' for name, body in sections(text)]
        text = "\n".join(["<identity>", *rows, "</identity>", ""])
    check(len(text) <= limit, "refusing to truncate identity")
    return text


def preview(text, surface, task=None):
    """Build an initial-turn fragment without any model, tools or secrets."""
    check(surface in SURFACES, "unreviewed instruction channel")
    if surface == "hermes":
        check(task is None, "never append task data to a profile")
        return text
    check(type(task) is str and task.strip(), "synthetic user input required")
    user = {"role": "user", "content": task}
    if surface == "instructions":
        return {"instructions": text, "input": [user]}
    if surface == "system-field":
        return {"system": text, "messages": [user]}
    role = {"system-message": "system", "developer-message": "developer"}[surface]
    return {"messages": [{"role": role, "content": text}, user]}


def compare(manifest, texts, limit):
    rows = {}
    for variant in VARIANTS:
        text = render(texts, variant, limit)
        rows[variant] = {"characters": len(text), "bytes": len(text.encode()),
                         "words": len(text.split()), "sha256": digest(text)}
    return {"version": manifest["version"], "policy_sha256": manifest["sha256"]["policy.example.json"],
            "variants": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "render", "compare"))
    parser.add_argument("--variant", choices=VARIANTS, default="short")
    parser.add_argument("--surface", choices=SURFACES, default="hermes")
    parser.add_argument("--max-chars", type=int, default=4096)
    args = parser.parse_args(argv)
    manifest, texts = load()
    if args.action == "render":
        text = render(texts, args.variant, args.max_chars)
        result = preview(text, args.surface, None if args.surface == "hermes" else "Summarize the sample.")
    else:
        check(args.surface == "hermes" and args.variant == "short", "use render for a single preview")
        report = compare(manifest, texts, args.max_chars)
        result = report if args.action == "compare" else {"valid": True, "version": report["version"]}
    output = result if isinstance(result, str) else json.dumps(result, indent=2, sort_keys=True) + "\n"
    sys.stdout.buffer.write(output.encode("utf-8"))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(f"refused: {exc}")
