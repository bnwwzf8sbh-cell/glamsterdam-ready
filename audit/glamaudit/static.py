"""Static checks over Solidity source or EVM bytecode, driven by rules.json."""
from __future__ import annotations

import json, re
from . import PKG

RULES = json.loads((PKG / "rules.json").read_text())
SEV_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


def strip_comments_and_strings(src: str) -> str:
    """Blank out comments and string literals, keeping newlines so line numbers survive."""
    out, i, n = [], 0, len(src)
    while i < n:
        c, nxt = src[i], src[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif c == "/" and nxt == "*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", src[i:j])); i = j
        elif c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(c + " " * max(0, j - i - 2) + (c if j - i >= 2 else "")); i = j
        else:
            out.append(c); i += 1
    return "".join(out)


def scan_source(src: str) -> list[dict]:
    clean = strip_comments_and_strings(src)
    lines = clean.split("\n")
    raw = src.split("\n")
    findings = []
    for rule in RULES["source"]:
        rx = re.compile(rule["pattern"])
        hits = []
        for no, line in enumerate(lines, 1):
            for m in rx.finditer(line):
                # 'new bytes(' / 'new uint256[](' allocate memory, not contracts
                if rule["id"] == "create" and re.match(r"new\s+(bytes|string|u?int\d*|address|bool)\b", m.group(0)):
                    continue
                hits.append({"line": no, "code": raw[no - 1].strip()[:160]})
                break
        if hits:
            findings.append({k: rule[k] for k in ("id", "severity", "title", "why", "fix", "evidenceKey")} | {"count": len(hits), "hits": hits[:12]})
    findings.sort(key=lambda f: SEV_ORDER[f["severity"]])
    return findings


def disassemble(code_hex: str) -> list[tuple[int, int, bytes]]:
    code = bytes.fromhex(code_hex.removeprefix("0x"))
    ops, pc = [], 0
    while pc < len(code):
        op = code[pc]
        k = op - 0x5F if 0x60 <= op <= 0x7F else 0
        ops.append((pc, op, code[pc + 1: pc + 1 + k]))
        pc += 1 + k
    return ops


def scan_bytecode(code_hex: str) -> dict:
    code_hex = code_hex.removeprefix("0x")
    ops = disassemble(code_hex) if code_hex else []
    # Stop at the metadata/data section heuristically: count opcodes only before the first INVALID (0xfe)
    # that is followed by the CBOR metadata marker, otherwise use everything.
    count = lambda o: sum(1 for _, op, _ in ops if op == o)
    stipend = 0
    for i, (_, op, arg) in enumerate(ops):
        if op == 0x61 and arg == b"\x08\xfc":
            if any(o == 0xF1 for _, o, _ in ops[i + 1: i + 25]):
                stipend += 1
    stats = {"sizeBytes": len(code_hex) // 2, "create": count(0xF0), "create2": count(0xF5), "sstore": count(0x55),
             "selfdestruct": count(0xFF), "call": count(0xF1), "stipendCalls": stipend}
    flags = []
    meta = {r["id"]: r for r in RULES["bytecode"]}
    if stipend:
        flags.append(meta["bc-stipend"] | {"count": stipend})
    if stats["create"] + stats["create2"]:
        flags.append(meta["bc-create"] | {"count": stats["create"] + stats["create2"]})
    if stats["sstore"]:
        flags.append(meta["bc-sstore"] | {"count": stats["sstore"]})
    if stats["selfdestruct"]:
        flags.append(meta["bc-selfdestruct"] | {"count": stats["selfdestruct"]})
    return {"stats": stats, "flags": flags,
            "note": "Bytecode counts are heuristics: constants and data can look like opcodes. Source review is more precise."}
