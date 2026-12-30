#!/usr/bin/env python3
"""Prints the routes an Axum service registers, for the api-standards route coverage check
(service.routes_command in the api-standards config).

Copy to api-standards/print-routes/print_routes.py and name the source folders that register routes:
    routes_command: python3 api-standards/print-routes/print_routes.py crates/api/src

Axum has no route table to ask at run time, so this reads the source: every `.route(path, method_router)`, where the
path is a string literal, a `const` of the same file (the one Rust would see there) or `format!` of such constants.
`merge` adds nothing to a path, so merged routers need no following. Routes behind an `if` are listed: they are part
of the API. One `.nest(prefix, router)` is read, when every `.route` and `.merge` of the source is inside what it
nests: written in the argument, in a `let` of the same function it names, or in what a function those call returns
(`name()` of the same file, `module::name()`), each used there and nowhere else. The prefix then goes before every
path. Code under `#[cfg(test)]`, a crate's `tests/`, `benches/`, `examples/` and `target/` (the folders next to
its Cargo.toml) and hidden folders is left out.

It never guesses. What it cannot read (any other nest, nest_service, route_service, any, on, routes!, api_route, typed_*, a
path held in a variable or imported, a method router built by a function) is named with its file and line, and the
command fails. Routes added by a macro of another crate that looks like none of these are not seen.
"""
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

METHODS = ("get", "post", "put", "patch", "delete", "head", "options", "trace")
# chained on a method router without adding a method
NEUTRAL = ("layer", "route_layer", "fallback", "fallback_service", "with_state", "handle_error")
NESTING = ("nest", "nest_service", "route_service")
# other ways to register a route: axum-extra, aide, utoipa-axum
UNREADABLE = NESTING + ("route_with_tsr", "api_route", "api_route_with")
CRATE_DIRS = {"tests", "benches", "examples", "target"}
ITEMS = {"fn", "mod", "struct", "enum", "impl", "trait", "union", "use", "const", "static", "type", "extern", "async",
         "unsafe", "macro_rules", "let"}
OPEN, CLOSE = "([{", ")]}"

TOKEN = re.compile(r'''
    (?P<line_comment>//[^\n]*)
  | (?P<block_open>/\*)
  | (?P<raw>b?r(?P<hashes>\#*)".*?"(?P=hashes))
  | (?P<string>b?"(?:\\.|[^"\\])*")
  | (?P<char>b?'(?:\\[^']+|\\'|[^\\'\n])')
  | (?P<ident>[A-Za-z_]\w*)
  | (?P<punct>::|[^\s\w])
  | (?P<other>\w+)
''', re.S | re.X)


class Token(NamedTuple):
    kind: str
    text: str
    line: int


class Unreadable(Exception):
    def __init__(self, line: int, reason: str):
        super().__init__(reason)
        self.line, self.reason = line, reason


def tokens(source: str) -> list[Token]:
    out, pos, line = [], 0, 1
    while pos < len(source):
        if source[pos].isspace():
            line += source[pos] == "\n"
            pos += 1
            continue
        m = TOKEN.match(source, pos)
        if not m:
            pos += 1
            continue
        kind, text = m.lastgroup, m.group()
        if kind == "block_open":   # Rust block comments nest
            depth, end = 1, m.end()
            while depth and end < len(source):
                if source.startswith("/*", end):
                    depth, end = depth + 1, end + 2
                elif source.startswith("*/", end):
                    depth, end = depth - 1, end + 2
                else:
                    end += 1
            text = source[pos:end]
        elif kind in ("raw", "string"):
            out.append(Token("string", text, line))
        elif kind != "line_comment":
            out.append(Token(kind, text, line))
        line += text.count("\n")
        pos += len(text)
    return out


def string_value(text: str) -> str:
    text = text.lstrip("b")
    if text.startswith("r"):
        hashes = len(text) - len(text[1:].lstrip("#")) - 1
        return text[2 + hashes:len(text) - 1 - hashes]
    return re.sub(r"\\(.)", r"\1", text[1:-1])


def close_of(toks: list[Token], i: int) -> int:
    """Index of the bracket that closes the one at i."""
    depth = 0
    for j in range(i, len(toks)):
        if toks[j].text in OPEN and toks[j].kind == "punct":
            depth += 1
        elif toks[j].text in CLOSE and toks[j].kind == "punct":
            depth -= 1
            if not depth:
                return j
    raise Unreadable(toks[i].line, f"'{toks[i].text}' is never closed")


def angle_step(toks: list[Token], i: int) -> int:
    """+1 for `<`, -1 for a `>` that is not the end of `->` or `=>`, else 0."""
    if toks[i].text == "<":
        return 1
    return -1 if toks[i].text == ">" and (not i or toks[i - 1].text not in ("-", "=")) else 0


def after_generics(toks: list[Token], i: int) -> int:
    """Index after the `>` that closes the generic arguments opening at i."""
    angle = 0
    for j in range(i, len(toks)):
        angle += angle_step(toks, j)
        if not angle:
            return j + 1
    raise Unreadable(toks[i].line, "'<' is never closed")


def split_args(toks: list[Token]) -> list[list[Token]]:
    args, depth, angle, cur = [], 0, 0, []
    for i, t in enumerate(toks):
        if t.kind == "punct" and t.text in OPEN:
            depth += 1
        elif t.kind == "punct" and t.text in CLOSE:
            depth -= 1
        elif angle or (t.text == "<" and i and toks[i - 1].text == "::"):
            angle += angle_step(toks, i)
        if t.kind == "punct" and t.text == "," and not depth and not angle:
            args.append(cur)
            cur = []
        else:
            cur.append(t)
    return args + ([cur] if cur else [])


def only_in_tests(predicate: list[Token]) -> bool:
    """Whether a cfg predicate can be true only in a test build."""
    if not predicate:
        return False
    if len(predicate) == 1:
        return predicate[0].text == "test"
    name = predicate[0].text
    if name in ("all", "any") and predicate[1].text == "(":
        parts = [only_in_tests(a) for a in split_args(predicate[2:-1])]
        return any(parts) if name == "all" else bool(parts) and all(parts)
    return False


def is_test_attribute(attr: list[Token]) -> bool:
    if len(attr) > 2 and attr[0].text == "cfg" and attr[1].text == "(":
        return only_in_tests(attr[2:-1])
    path = []
    for t in attr:
        if t.text == "(":
            break
        path.append(t.text)
    return bool(path) and path[-1] == "test"


def end_of_marked(toks: list[Token], i: int) -> tuple[int, str]:
    """Where what an attribute marks ends (the index after it), and the module name when it is `mod name;`. An item
    ends at its `;` or block; a field, variant, arm or expression also at a `,` or at the bracket around it."""
    head = i
    if head < len(toks) and toks[head].text == "pub":
        head += 1
        if head < len(toks) and toks[head].text == "(":
            head = close_of(toks, head) + 1
    item = head < len(toks) and toks[head].text in ITEMS
    words, angle, j = [], 0, i
    while j < len(toks):
        text = toks[j].text if toks[j].kind == "punct" or toks[j].kind == "ident" else ""
        if text == "{":
            return close_of(toks, j) + 1, ""
        if text == ";":
            break
        if not item and ((text == "," and angle <= 0) or (text and text in CLOSE)):
            return (j + 1 if text == "," else j), ""
        if text and text in "([":
            j = close_of(toks, j)
        else:
            angle += angle_step(toks, j)
            words.append(text)
        j += 1
    module = words[words.index("mod") + 1] if item and "mod" in words[:-1] else ""
    return j + 1, module


def strip_tests(toks: list[Token]) -> tuple[list[Token], list[str]]:
    """The tokens without test-only items, and the names of the test-only modules declared as files."""
    out, modules, braces, i = [], [], [], 0
    while i < len(toks):
        inner = i + 2 < len(toks) and toks[i].text == "#" and toks[i + 1].text == "!" and toks[i + 2].text == "["
        outer = i + 1 < len(toks) and toks[i].text == "#" and toks[i + 1].text == "["
        if inner:
            end = close_of(toks, i + 2)
            if is_test_attribute(toks[i + 3:end]):
                if not braces:
                    return [], modules
                i = close_of(toks, braces[-1])   # the rest of the enclosing block
                continue
        if outer:
            end = close_of(toks, i + 1)
            if is_test_attribute(toks[i + 2:end]):
                j = end + 1
                while j + 1 < len(toks) and toks[j].text == "#":   # more attributes of the same item
                    j = close_of(toks, j + 1) + 1
                i, module = end_of_marked(toks, j)
                if module:
                    modules.append(module)
                continue
        if toks[i].kind == "punct" and toks[i].text == "{":
            braces.append(i)
        elif toks[i].kind == "punct" and toks[i].text == "}" and braces:
            braces.pop()
        out.append(toks[i])
        i += 1
    return out, modules


def scopes(toks: list[Token]) -> list[tuple[int, ...]]:
    """For every token, the braces it is inside, outermost first."""
    out, stack = [], []
    for i, t in enumerate(toks):
        if t.kind == "punct" and t.text == "}" and stack:
            stack.pop()
        out.append(tuple(stack))
        if t.kind == "punct" and t.text == "{":
            stack.append(i)
    return out


def constants(toks: list[Token], scope: list) -> dict:
    """(braces, name) -> value for every `const NAME: &str = "...";`."""
    found = {}
    for i, t in enumerate(toks):
        if t.text != "const" or i + 2 >= len(toks) or toks[i + 2].text != ":":
            continue
        j = i + 3
        while j < len(toks) and toks[j].text not in ("=", ";"):
            j += 1
        if j + 2 < len(toks) and toks[j + 1].kind == "string" and toks[j + 2].text == ";":
            found[(scope[i], toks[i + 1].text)] = string_value(toks[j + 1].text)
    return found


def imports(toks: list[Token], scope: list) -> dict:
    """braces -> the names `use` brings in there; "*" for a glob that is not `super::*`."""
    found: dict = {}
    for i, t in enumerate(toks):
        if t.kind != "ident" or t.text != "use":
            continue
        j = i + 1
        while j < len(toks) and toks[j].text != ";":
            after = toks[j + 1].text if j + 1 < len(toks) else ""
            if toks[j].text == "*":
                found.setdefault(scope[i], set()).add("super::*" if toks[j - 2].text == "super" else "*")
            elif toks[j].kind == "ident" and after in (",", ";", "}"):
                found.setdefault(scope[i], set()).add(toks[j].text)
            j += 1
    return found


def lookup(consts: tuple, scope: tuple, name: str):
    """The value of the constant Rust would see here, or None when this file alone does not tell."""
    values, used, modules = consts
    for depth in range(len(scope), -1, -1):
        here = scope[:depth]
        if (here, name) in values:
            return values[(here, name)]
        names = used.get(here, set())
        if name in names or (depth and "*" in names):
            return None
        if depth and here[-1] in modules and "super::*" not in names:
            return None   # an inline module does not see the items around it
    return None


def path_value(arg: list[Token], consts: tuple, scope: tuple, line: int) -> str:
    if arg and arg[0].text == "&":
        arg = arg[1:]
    shown = "".join(t.text for t in arg)
    refused = Unreadable(line, f"the path `{shown}` is not a string, a constant of this file or format! of them")
    if len(arg) == 1 and arg[0].kind == "string":
        return string_value(arg[0].text)
    if len(arg) == 1 and arg[0].kind == "ident":
        value = lookup(consts, scope, arg[0].text)
        if value is None:
            raise refused
        return value
    if [t.text for t in arg[:3]] == ["format", "!", "("] and len(arg) in (5, 6) and arg[3].kind == "string":
        def fill(m):
            if m.group() in ("{{", "}}"):
                return m.group()[0]
            value = lookup(consts, scope, m.group(1))
            if value is None:
                raise refused
            return value
        return re.sub(r"\{\{|\}\}|\{([^{}]*)\}", fill, string_value(arg[3].text))
    raise refused


def methods_of(expr: list[Token], line: int) -> list[str]:
    """['GET', 'PATCH'] for `get(a).patch(b).layer(c)`."""
    found, i, first = [], 0, True
    while i < len(expr):
        if not first:
            if expr[i].text != ".":
                raise Unreadable(expr[i].line, f"cannot read the method router at `{expr[i].text}`")
            i += 1
        names = []
        while i < len(expr) and expr[i].kind == "ident":
            names.append(expr[i].text)
            i += 1
            if i < len(expr) and expr[i].text == "::":
                i += 1
                if i < len(expr) and expr[i].text == "<":   # turbofish
                    i = after_generics(expr, i)
                    if i < len(expr) and expr[i].text == "::":
                        i += 1
                        continue
                    break
            else:
                break
        if not names or i >= len(expr) or expr[i].text != "(":
            raise Unreadable(line, f"cannot read the method router `{''.join(t.text for t in expr[:6])}`")
        name = names[-1]
        method = name.removesuffix("_service")
        if method in METHODS:
            found.append(method.upper())
        elif first or name not in NEUTRAL:
            raise Unreadable(line, f"cannot tell which HTTP methods `{name}` serves")
        i = close_of(expr, i) + 1
        first = False
    return found


class Source(NamedTuple):
    path: Path
    toks: list
    scope: list
    consts: tuple
    bodies: dict          # fn name -> [(index of `{`, index after `}`)]
    test_modules: list


def bodies(toks: list[Token]) -> dict:
    found: dict = {}
    for i, t in enumerate(toks[:-1]):
        if t.text != "fn" or toks[i + 1].kind != "ident":
            continue
        j = i + 2
        while j < len(toks) and toks[j].text not in ("{", ";"):
            j = close_of(toks, j) + 1 if toks[j].text in ("(", "[") else j + 1
        if j < len(toks) and toks[j].text == "{":
            found.setdefault(toks[i + 1].text, []).append((j, close_of(toks, j) + 1))
    return found


def parse(path: Path, source: str) -> Source:
    toks, test_modules = strip_tests(tokens(source))
    scope = scopes(toks)
    modules = {i for i, t in enumerate(toks) if t.text == "{" and i >= 2 and toks[i - 2].text == "mod"}
    consts = constants(toks, scope), imports(toks, scope), modules
    return Source(path, toks, scope, consts, bodies(toks), test_modules)


def let_bindings(src: Source, start: int, end: int) -> dict:
    """name -> the token ranges every `let name = ..;` of a function body gives it."""
    toks, found = src.toks, {}
    for i in range(start, end):
        if toks[i].text != "let":
            continue
        j = i + 2 if toks[i + 1].text == "mut" else i + 1
        name = toks[j].text
        while j < end and toks[j].text not in ("=", ";"):
            j += 1
        k = j
        while k < end and toks[k].text != ";":
            k = close_of(toks, k) + 1 if toks[k].text in ("(", "[", "{") else k + 1
        found.setdefault(name, []).append((j + 1, k))
    return found


def module_name(path: Path) -> str:
    return path.parent.name if path.name == "mod.rs" else path.stem


def returned(toks: list[Token], start: int, end: int) -> tuple[int, int]:
    """The range of what a function body returns: what follows its last statement."""
    i = tail = start + 1
    while i < end - 1:
        if toks[i].text == ";":
            tail = i + 1
        elif toks[i].text in ("(", "[", "{"):
            after = close_of(toks, i) + 1
            if toks[i].text == "{" and after < end - 1 and toks[after].kind == "ident" and toks[after].text != "else":
                tail = after   # a block used as a statement: `if .. { .. }`
            i = after
            continue
        i += 1
    return tail, end - 1


class NotProven(Exception):
    """Something behind the nest may also be served somewhere else, or is not part of what is returned."""


def used_once(src: Source, body: tuple, name: str) -> None:
    toks = src.toks
    uses = sum(1 for i in range(*body) if toks[i].text == name and toks[i - 1].text not in (".", "::", "let")
               and [t.text for t in toks[i - 2:i]] != ["let", "mut"] and toks[i + 1].text != "::")
    if uses != 1:
        raise NotProven


def imported(src: Source, name: str) -> bool:
    """Whether a `use` brings the function itself in, under its own name or another."""
    toks = src.toks
    for i, t in enumerate(toks):
        if t.text != "use" or t.kind != "ident":
            continue
        j = i + 1
        while j + 1 < len(toks) and toks[j].text != ";":
            if toks[j].text == name and toks[j + 1].text != "::":
                return True
            j += 1
    return False


def called_once(sources: list[Source], home: Source, name: str) -> None:
    """One use of the function `name` of `home` in the whole source, called or not; a use that cannot be placed
    refuses."""
    uses = 0
    modules = {module_name(s.path) for s in sources}
    for s in sources:
        if imported(s, name):
            raise NotProven
        for i, t in enumerate(s.toks):
            if t.text != name or t.kind != "ident":
                continue
            before = s.toks[i - 1].text if i else ""
            after = [x.text for x in s.toks[i + 1:i + 3]]
            if before in ("fn", "mod", ".") or (after[:1] == ["::"] and after[1:] != ["<"]):
                continue   # its definition, a field or method, or a module of that name
            if before == "::":
                if s.toks[i - 2].text not in modules:
                    raise NotProven
                uses += s.toks[i - 2].text == module_name(home.path)
            else:
                if name not in s.bodies:
                    raise NotProven
                uses += s is home
    if uses != 1:
        raise NotProven


def held_by(sources: list[Source], src: Source, argument: tuple, body: tuple) -> list:
    """The (file, token range)s whose routes are served under the nest: its argument, the `let`s it names and what
    the functions it calls return, each used there and nowhere else."""
    todo, held = [(src, argument, body)], []
    while todo:
        at, (start, end), around = todo.pop()
        if any(s is at and a == start and b == end for s, a, b in held):
            raise NotProven
        held.append((at, start, end))
        toks, lets = at.toks, let_bindings(at, *around)
        if any(toks[i].text == ";" for i in range(start, end)):
            raise NotProven   # statements inside: a router built there need not be the value
        for i in range(start, end):
            name, before = toks[i].text, toks[i - 1].text
            after = toks[i + 1].text if i + 1 < len(toks) else ""
            if toks[i].kind != "ident" or before == ".":
                continue
            if name in lets and after != "::" and before != "::":
                if len(lets[name]) != 1:
                    raise NotProven
                used_once(at, around, name)
                todo.append((at, lets[name][0], around))
                continue
            if after != "(":
                continue
            where = [at]
            if before == "::":
                outer = toks[i - 4].text if i >= 4 and toks[i - 3].text == "::" else ""
                if outer not in ("", "crate", "self", "super"):
                    continue   # another crate's module
                where = [s for s in sources if module_name(s.path) == toks[i - 2].text]
            if len(where) == 1 and len(where[0].bodies.get(name, [])) == 1:
                found = where[0].bodies[name][0]
                if any(toks_.text in ("route", "merge") for toks_ in where[0].toks[slice(*found)]):
                    called_once(sources, where[0], name)
                    todo.append((where[0], returned(where[0].toks, *found), found))
    return held


def nest_prefix(sources: list[Source]) -> tuple[str, list]:
    """(the prefix of the one nest that holds every route, [(file, index of its `nest`)]), else ("", [])."""
    calls = [(s, i) for s in sources for i, t in enumerate(s.toks[:-1])
             if t.text == "nest" and i and s.toks[i - 1].text == "." and s.toks[i + 1].text == "("]
    if len(calls) != 1:
        return "", []
    src, i = calls[0]
    try:
        close = close_of(src.toks, i + 1)
        args = split_args(src.toks[i + 2:close])
        around = [b for found in src.bodies.values() for b in found if b[0] < i < b[1]]
        if len(args) != 2 or not around:
            return "", []
        prefix = path_value(args[0], src.consts, src.scope[i], src.toks[i].line)
        argument = (i + 2 + len(args[0]) + 1, close)
        held = held_by(sources, src, argument, max(around))
    except (Unreadable, NotProven):
        return "", []
    registers = [(s, j) for s in sources for j, t in enumerate(s.toks[:-1])
                 if t.text in ("route", "merge") and j and s.toks[j - 1].text == "." and s.toks[j + 1].text == "("]
    inside = [any(s is h and a <= j < b for h, a, b in held) for s, j in registers]
    holds_a_route = any(ok and s.toks[j].text == "route" for ok, (s, j) in zip(inside, registers))
    if not prefix.startswith("/") or prefix.endswith("/") or not all(inside) or not holds_a_route:
        return "", []
    return prefix, calls


def read_file(src: Source, prefix: str, nests: list) -> tuple[list[dict], list[tuple[int, str]]]:
    routes, problems = [], []
    path, toks, scope, consts = src.path, src.toks, src.scope, src.consts
    for i, t in enumerate(toks):
        if t.kind != "ident" or i + 1 >= len(toks) or toks[i + 1].text != "(":
            continue
        before = toks[i - 1].text if i else ""
        if before == "::" and i >= 2:
            if t.text in NESTING or (t.text == "route" and toks[i - 2].text in ("Router", ">")):
                problems.append((t.line, f"Router::{t.text}(..) is not read: write it as .route(path, methods)"))
        if before != "." or any(s is src and j == i for s, j in nests):
            continue
        if t.text in UNREADABLE or t.text.startswith("typed_") or (t.text == "routes" and toks[i + 2].text != ")"):
            problems.append((t.line, f".{t.text}(..) is not read: its routes would be missing from the list"))
        elif t.text == "route":
            try:
                args = split_args(toks[i + 2:close_of(toks, i + 1)])
                if len(args) != 2:
                    raise Unreadable(t.line, f".route(..) with {len(args)} argument(s) is not read")
                value = path_value(args[0], consts, scope[i], t.line)
                for method in methods_of(args[1], t.line):
                    full = prefix + (value if value != "/" or not prefix else "")
                    routes.append({"method": method, "path": full, "location": f"{path.as_posix()}:{t.line}"})
            except Unreadable as e:
                problems.append((e.line, e.reason))
    return routes, problems


def left_out(folder: Path, parts: tuple) -> bool:
    """A hidden folder, node_modules, or a crate's test, bench, example or build folder (it sits by Cargo.toml).
    A module folder inside src/ with one of those names is part of the service."""
    at = folder
    for part in parts:
        if part.startswith(".") or part == "node_modules" or (part in CRATE_DIRS and (at / "Cargo.toml").is_file()):
            return True
        at = at / part
    return False


def source_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*.rs") if not left_out(folder, p.relative_to(folder).parts[:-1]))


def children_of(file: Path) -> Path:
    """Where `mod name;` written in a file looks for name."""
    return file.parent if file.name in ("mod.rs", "lib.rs", "main.rs") or file.parent.name == "bin" \
        else file.parent / file.stem


def main(folders: list[str]) -> int:
    if not folders:
        print("usage: axum_routes.py <source folder> [...]", file=sys.stderr)
        return 2
    files = []
    for folder in folders:
        if not Path(folder).is_dir():
            print(f"axum_routes: no folder {folder}", file=sys.stderr)
            return 2
        files += source_files(Path(folder))
    sources, broken = [], []
    for f in files:
        try:
            sources.append(parse(f, f.read_text(encoding="utf-8")))
        except Unreadable as e:
            broken.append((f, e.line, e.reason))
    test_only = [(children_of(s.path), name) for s in sources for name in s.test_modules]

    def in_tests(f: Path) -> bool:
        return any(f == parent / f"{name}.rs" or (parent / name) in f.parents for parent, name in test_only)

    sources = [s for s in sources if not in_tests(s.path)]
    broken = [b for b in broken if not in_tests(b[0])]
    prefix, nests = ("", []) if broken else nest_prefix(sources)
    read = [(s.path, read_file(s, prefix, nests)) for s in sources]
    problems = [f"{f.as_posix()}:{line}: {reason}" for f, line, reason in broken]
    problems += [f"{f.as_posix()}:{line}: {reason}" for f, (_, found) in read for line, reason in found]
    routes = [r for _, (found, _) in read for r in found]
    if problems:
        print("\n".join(problems), file=sys.stderr)
        print(f"axum_routes: {len(problems)} place(s) could not be read, so no list is printed", file=sys.stderr)
        return 1
    if not routes:
        print(f"axum_routes: no route found under {', '.join(folders)}", file=sys.stderr)
        return 1
    json.dump(routes, sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
