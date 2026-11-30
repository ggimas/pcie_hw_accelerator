"""Small helpers for emitting KiCad 10 S-expression libraries.

The generators in this directory deliberately avoid third-party Python
packages.  They emit KiCad 10 (file format 20260206 for footprints and
20251024 for symbols) and validate the result with `kicad-cli`.

Nothing here is a substitute for opening the files in KiCad and checking
them against the datasheet/mechanical drawing.
"""

from __future__ import annotations

import itertools
import uuid
from pathlib import Path

# Deterministic UUIDs: every generator run must produce byte-identical files so
# that `git diff` shows real changes only.  Uniqueness is only required within
# a single file.
_UUID_NAMESPACE = uuid.UUID("d3c1a0f2-6b47-4a58-9f0e-8f4c1b6e2a71")
_UUID_COUNTER = itertools.count(1)


def uid() -> str:
    return str(uuid.uuid5(_UUID_NAMESPACE, f"pcie_hw_accelerator/{next(_UUID_COUNTER)}"))


def esc(text: str) -> str:
    """Escape a string for a KiCad quoted string."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


def effects(
    size: float = 1.27,
    thickness: float = 0.15,
    justify: str | None = None,
    hide: bool = False,
) -> str:
    just = f"\n\t\t\t\t(justify {justify})" if justify else ""
    h = "\n\t\t\t\t(hide yes)" if hide else ""
    return (
        "\t\t\t(effects\n"
        f"\t\t\t\t(font\n\t\t\t\t\t(size {size} {size})\n"
        f"\t\t\t\t\t(thickness {thickness})\n\t\t\t\t)"
        f"{just}{h}\n"
        "\t\t\t)"
    )


def property_block(
    name: str,
    value: str,
    x: float,
    y: float,
    layer: str = "F.Fab",
    hide: bool = True,
    size: float = 1.27,
    rotation: float = 0,
) -> str:
    return (
        f'\t(property "{esc(name)}" "{esc(value)}"\n'
        f"\t\t(at {x:g} {y:g} {rotation:g})\n"
        f'\t\t(layer "{layer}")\n'
        + ("\t\t(hide yes)\n" if hide else "")
        + effects(size=size, hide=False)
        + "\n\t)"
    )


def symbol_property_block(
    name: str,
    value: str,
    x: float,
    y: float,
    hide: bool = False,
    justify: str | None = None,
    rotation: float = 0,
) -> str:
    just = f"\n\t\t\t\t(justify {justify})" if justify else ""
    h = "\n\t\t\t(hide yes)" if hide else ""
    return (
        f'\t\t(property "{esc(name)}" "{esc(value)}"\n'
        f"\t\t\t(at {x:g} {y:g} {rotation:g})\n"
        "\t\t\t(show_name no)\n"
        "\t\t\t(do_not_autoplace no)\n"
        f"{h}\n"
        "\t\t\t(effects\n"
        "\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)"
        f"{just}\n"
        "\t\t\t)\n"
        "\t\t)"
    )


# JEDEC BGA row letters skip I, O, Q, S, X and Z.
_SKIP = set("IOQSXZ")
ROW_LETTERS = [chr(c) for c in range(ord("A"), ord("Z") + 1) if chr(c) not in _SKIP]
ROW_LETTERS += [
    f"A{chr(c)}" for c in range(ord("A"), ord("Z") + 1) if chr(c) not in _SKIP
]


def row_index(letter: str) -> int:
    return ROW_LETTERS.index(letter)


def write_if_changed(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    old = path.read_text() if path.exists() else None
    if old != text:
        path.write_text(text)
        print(f"wrote {path}")
    else:
        print(f"unchanged {path}")


# ---------------------------------------------------------------------------
# Minimal S-expression reader/writer.
#
# KiCad files are S-expressions.  These helpers are only used to assemble
# board files from footprint libraries; they preserve every token they are
# given and do not try to model KiCad semantics.
# ---------------------------------------------------------------------------


def _sexpr_tokens(text: str):
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif c == "(":
            yield "("
            i += 1
        elif c == ")":
            yield ")"
            i += 1
        elif c == '"':
            out = ['"']
            i += 1
            while i < n:
                if text[i] == "\\" and i + 1 < n:
                    out.append(text[i : i + 2])
                    i += 2
                elif text[i] == '"':
                    out.append('"')
                    i += 1
                    break
                else:
                    out.append(text[i])
                    i += 1
            yield "".join(out)
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in '()"':
                j += 1
            yield text[i:j]
            i = j


def parse_sexpr(text: str) -> list:
    stack: list[list] = [[]]
    for token in _sexpr_tokens(text):
        if token == "(":
            stack.append([])
        elif token == ")":
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(token)
    if len(stack) != 1:
        raise ValueError("unbalanced parentheses")
    return stack[0]


def sexpr_get(node: list, key: str):
    for child in node:
        if isinstance(child, list) and child and child[0] == key:
            return child
    return None


def sexpr_all(node: list, key: str) -> list[list]:
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def emit_sexpr(node, indent: int = 0) -> str:
    """Render an S-expression in KiCad's own layout style.

    Atoms on the head line, one child list per line, closing paren in its own
    column.  KiCad re-writes files this way, so generated files diff cleanly
    against hand-edited ones.
    """
    if not isinstance(node, list):
        return str(node)
    pad = "\t" * indent
    head: list[str] = []
    i = 0
    while i < len(node) and not isinstance(node[i], list):
        head.append(str(node[i]))
        i += 1
    body = node[i:]
    if not head:
        raise ValueError(f"empty s-expression node: {node!r}")
    if not body:
        return pad + "(" + " ".join(head) + ")"
    parts = [pad + "(" + " ".join(head)]
    parts.extend(emit_sexpr(child, indent + 1) for child in body)
    parts.append(pad + ")")
    return "\n".join(parts)


def sexpr_text(tree: list) -> str:
    return "\n".join(emit_sexpr(n) for n in tree) + "\n"


def ensure_uuid(node: list) -> None:
    if sexpr_get(node, "uuid") is None:
        node.append(["uuid", f'"{uid()}"'])


def board_footprint(
    mod_path: Path,
    *,
    lib_name: str,
    reference: str,
    value: str | None,
    at: tuple[float, float, float],
    dnp: bool = False,
    exclude_from_bom: bool = False,
    reset_attrs: bool = False,
) -> list:
    """Turn a .kicad_mod into a board footprint instance.

    ``reset_attrs`` drops library-level attributes such as
    ``exclude_from_bom`` so the board instance can carry its own.
    """
    root = parse_sexpr(mod_path.read_text())[0]
    if not root or root[0] != "footprint":
        raise ValueError(f"{mod_path} is not a footprint")

    name = root[1].strip('"')
    root[1] = f'"{lib_name}:{name}"'

    layer = sexpr_get(root, "layer")
    insert_at = root.index(layer) + 1
    root.insert(insert_at, ["uuid", f'"{uid()}"'])
    root.insert(insert_at + 1, ["at", f"{at[0]:g}", f"{at[1]:g}", f"{at[2]:g}"])

    for prop in sexpr_all(root, "property"):
        ensure_uuid(prop)
        if len(prop) >= 3 and prop[1] == '"Reference"':
            prop[2] = f'"{reference}"'
        if len(prop) >= 3 and prop[1] == '"Value"' and value is not None:
            prop[2] = f'"{value}"'

    attr = sexpr_get(root, "attr")
    if attr is None:
        attr = ["attr", "smd"]
        root.append(attr)
    if reset_attrs:
        attr[1:] = ["smd"] if "smd" in attr[1:] else [attr[1]]
    if dnp and "dnp" not in attr:
        attr.append("dnp")
    if exclude_from_bom and "exclude_from_bom" not in attr:
        attr.append("exclude_from_bom")

    for key in ("pad", "fp_line", "fp_arc", "fp_rect", "fp_poly", "fp_circle", "fp_text"):
        for item in sexpr_all(root, key):
            ensure_uuid(item)
    if sexpr_get(root, "embedded_fonts") is None:
        root.append(["embedded_fonts", "no"])
    return root
