#!/usr/bin/env python3
"""Patch helpers for the 4P -> 6P war3map.j conversion (strict, count-checked)."""

import re


class PatchError(RuntimeError):
    pass


class Script:
    def __init__(self, text):
        self.text = text.replace("\r\n", "\n")
        self.log = []

    # ---------------------------------------------------------------- spans
    def fn_span(self, name):
        m = re.search(r"(?m)^function " + re.escape(name) + r" takes[^\n]*\n", self.text)
        if not m:
            raise PatchError(f"function {name} not found")
        e = self.text.find("\nendfunction", m.end() - 1)
        if e < 0:
            raise PatchError(f"endfunction of {name} not found")
        return m.start(), e + len("\nendfunction")

    def fn_text(self, name):
        s, e = self.fn_span(name)
        return self.text[s:e]

    def has_fn(self, name):
        return re.search(r"(?m)^function " + re.escape(name) + r" takes", self.text) is not None

    # ---------------------------------------------------------------- edits
    def sub(self, label, old, new, count=1, fn=None):
        """Exact replace. count=None replaces all (must be >=1)."""
        if fn:
            s, e = self.fn_span(fn)
            body = self.text[s:e]
        else:
            s, e, body = 0, len(self.text), self.text
        n = body.count(old)
        if count is None:
            if n < 1:
                raise PatchError(f"[{label}] pattern not found (fn={fn})")
            body = body.replace(old, new)
        else:
            if n != count:
                raise PatchError(f"[{label}] expected {count} match(es), found {n} (fn={fn})")
            body = body.replace(old, new)
        self.text = self.text[:s] + body + self.text[e:]
        self.log.append({"patch": label, "fn": fn, "count": n})
        return n

    def resub(self, label, pattern, repl, count=None, fn=None, flags=re.M):
        if fn:
            s, e = self.fn_span(fn)
            body = self.text[s:e]
        else:
            s, e, body = 0, len(self.text), self.text
        new, n = re.subn(pattern, repl, body, flags=flags)
        if count is None:
            if n < 1:
                raise PatchError(f"[{label}] regex not found (fn={fn})")
        elif n != count:
            raise PatchError(f"[{label}] expected {count} regex match(es), found {n} (fn={fn})")
        self.text = self.text[:s] + new + self.text[e:]
        self.log.append({"patch": label, "fn": fn, "count": n})
        return n

    def replace_fn(self, name, new_text):
        s, e = self.fn_span(name)
        if not new_text.startswith("function " + name + " takes"):
            raise PatchError(f"replacement for {name} has wrong header")
        self.text = self.text[:s] + new_text.rstrip("\n") + self.text[e:]
        self.log.append({"patch": f"replace_fn:{name}", "fn": name, "count": 1})

    def insert_before_fn(self, name, code, label):
        s, _ = self.fn_span(name)
        self.text = self.text[:s] + code.rstrip("\n") + "\n" + self.text[s:]
        self.log.append({"patch": label, "fn": name, "count": 1})

    def between(self, label, start_marker, end_marker, new, fn=None, include_end=True):
        """Replaces text from start_marker up to (and incl.) end_marker; both must be unique."""
        if fn:
            s, e = self.fn_span(fn)
            body = self.text[s:e]
        else:
            s, e, body = 0, len(self.text), self.text
        if body.count(start_marker) != 1:
            raise PatchError(f"[{label}] start marker count {body.count(start_marker)} (fn={fn})")
        a = body.index(start_marker)
        b = body.find(end_marker, a + len(start_marker))
        if b < 0:
            raise PatchError(f"[{label}] end marker not found (fn={fn})")
        b = b + len(end_marker) if include_end else b
        body = body[:a] + new + body[b:]
        self.text = self.text[:s] + body + self.text[e:]
        self.log.append({"patch": label, "fn": fn, "count": 1})


def fn_names(text):
    return re.findall(r"(?m)^(?:constant\s+)?function\s+(\w+)\s+takes\b", text)


def structural_check(text):
    errors = []
    if len(re.findall(r"(?m)^globals$", text)) != 1 or len(re.findall(r"(?m)^endglobals$", text)) != 1:
        errors.append("globals/endglobals not balanced")
    names = fn_names(text)
    ends = len(re.findall(r"(?m)^endfunction$", text))
    if len(names) != ends:
        errors.append(f"function/endfunction {len(names)}/{ends}")
    seen, dups = set(), set()
    for n in names:
        if n in seen:
            dups.add(n)
        seen.add(n)
    if dups:
        errors.append(f"duplicate functions: {sorted(dups)[:10]}")
    for kw_open, kw_close in (("loop", "endloop"),):
        o = len(re.findall(r"(?m)^" + kw_open + r"$", text))
        c = len(re.findall(r"(?m)^" + kw_close + r"$", text))
        if o != c:
            errors.append(f"{kw_open}/{kw_close} {o}/{c}")
    ifs = len(re.findall(r"(?m)^if .* then$|^if .*then$", text))
    endifs = len(re.findall(r"(?m)^endif$", text))
    if ifs != endifs:
        errors.append(f"if/endif {ifs}/{endifs}")
    return errors


# ------------------------------------------------------------------ 4-position chains
POS4 = ("mU", "IRT", "N1T", "c8T")
POS_TOKENS = {
    "@B": {"IRT": "meT", "mU": "eiT", "N1T": "xaT", "c8T": "D2"},      # bonus bag list
    "@P": {"IRT": "qU", "mU": "MTR", "N1T": "pMT", "c8T": "P3T"},      # bonus pool list
    "@R": {"mU": "d0T", "IRT": "kaT", "N1T": "Gj", "c8T": "gM"},       # big base rect
}
GENERIC = {"@B": "sc6_bag[{i}]", "@P": "sc6_pool[{i}]", "@R": "sc6_bigRect[{i}]"}
_IF = re.compile(r"^if (.+?)(?: )?then$")
_ELSEIF = re.compile(r"^elseif (.+?)(?: )?then$")
_HEAD = re.compile(r"^(?:if|elseif) (.+?)==(mU|IRT|N1T|c8T)(?: )?then$")


def _if_end(lines, i):
    """lines[i] is an 'if' line; returns (branches, end_index_of_endif). branches=[(head_idx, start, end)]."""
    depth = 0
    branches = []
    cur = i
    j = i + 1
    while j < len(lines):
        l = lines[j]
        if _IF.match(l):
            depth += 1
        elif l == "endif":
            if depth == 0:
                branches.append((cur, cur + 1, j))
                return branches, j
            depth -= 1
        elif depth == 0 and (l == "else" or _ELSEIF.match(l)):
            branches.append((cur, cur + 1, j))
            cur = j
        j += 1
    raise PatchError("unterminated if")


def _norm(body_lines, pos, var):
    out = []
    for l in body_lines:
        for tok, mp in POS_TOKENS.items():
            if pos in mp:
                l = re.sub(r"(?<![A-Za-z0-9_$])" + re.escape(mp[pos]) + r"(?![A-Za-z0-9_])", tok, l)
        l = re.sub(r"(?<![A-Za-z0-9_$])" + re.escape(pos) + r"(?![A-Za-z0-9_])", "@X", l)
        out.append(l)
    return out


def collapse_chains(S, fn, label, expect=None):
    """Collapses every 4-position chain in fn whose branches are identical modulo position tokens.

    Handles both forms:  if X==mU ... elseif X==IRT ... endif   and  four consecutive  if X==P ... endif.
    """
    s, e = S.fn_span(fn)
    lines = S.text[s:e].split("\n")
    i = 0
    done = 0
    while i < len(lines):
        m = _HEAD.match(lines[i]) if lines[i].startswith("if ") else None
        if not m:
            i += 1
            continue
        expr = m.group(1)
        branches, end = _if_end(lines, i)
        heads = []
        for (h, a, b) in branches:
            mm = _HEAD.match(lines[h])
            heads.append((mm.group(1), mm.group(2), a, b) if mm and mm.group(1) == expr else (None, lines[h], a, b))
        pos_br = [x for x in heads if x[0] is not None]
        else_br = [x for x in heads if x[0] is None]
        seq_end = end
        if len(pos_br) == 1:
            # consecutive separate ifs form
            pos_br = [(expr, m.group(2), branches[0][1], branches[0][2])]
            j = end + 1
            while len(pos_br) < 4 and j < len(lines):
                mm = _HEAD.match(lines[j]) if lines[j].startswith("if ") else None
                if not mm or mm.group(1) != expr:
                    break
                br2, end2 = _if_end(lines, j)
                if len(br2) != 1:
                    break
                pos_br.append((expr, mm.group(2), br2[0][1], br2[0][2]))
                seq_end = end2
                j = end2 + 1
            else_br = []
        if sorted(p for _, p, _, _ in pos_br) != sorted(POS4) or (else_br and else_br[0][1] != "else"):
            i += 1
            continue
        norms = [_norm(lines[a:b], p, expr) for _, p, a, b in pos_br]
        if any(n != norms[0] for n in norms[1:]):
            i += 1
            continue
        idx = f"GetPlayerId({expr})"
        body = []
        for l in norms[0]:
            for tok, tpl in GENERIC.items():
                l = l.replace(tok, tpl.format(i=idx))
            body.append(l.replace("@X", expr))
        new = [f"if {idx}>=0 and {idx}<=5 then"] + body
        if else_br:
            _, _, a, b = else_br[0]
            new += ["else"] + lines[a:b]
        new.append("endif")
        lines[i:seq_end + 1] = new
        done += 1
        i += len(new)
    if expect is not None and done != expect:
        raise PatchError(f"[{label}] collapsed {done} chains, expected {expect} (fn={fn})")
    S.text = S.text[:s] + "\n".join(lines) + S.text[e:]
    S.log.append({"patch": label, "fn": fn, "count": done})
    return done


def expand_blocks(S, fn, label, template, order=("mU", "IRT", "N1T", "c8T"), cur=(0, 1, 2, 3), n=6):
    """template = exact text of the block for order[0]; the 4 consecutive blocks (generated by
    substituting the position global and CuR index) must appear verbatim; they are replaced by
    n copies for Player(0..n-1) / CuR[0..n-1]."""
    def inst(pos_expr, k):
        t = re.sub(r"(?<![A-Za-z0-9_$])" + re.escape(order[0]) + r"(?![A-Za-z0-9_])", pos_expr, template)
        return t.replace(f"CuR[{cur[0]}]", f"CuR[{k}]")
    old = "".join(inst(order[j], cur[j]) for j in range(4))
    new = "".join(inst(f"Player({k})", k) for k in range(n))
    return S.sub(label, old, new, count=None, fn=fn)
