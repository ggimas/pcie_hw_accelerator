#!/usr/bin/env python3
"""Transfer the schematic netlist onto the v1 PCB (KiCad "Update PCB from
Schematic", but scripted).

KiCad 10 has no `kicad-cli` command for this: `kicad-cli pcb import` only
converts foreign CAD files, and the netlist updater lives in the GUI.  The
`pcbnew` Python module exposes enough of the board model to do it directly:

    netlist  (ref, pin) -> net name
    board    ref -> footprint, pin -> pad

Each pad is assigned the net its pin has in the schematic; pads whose pins
appeared as explicit no-connects keep an empty net.  The result is saved only
if the bytes changed, so re-running is a no-op.

`pcbnew` is only importable from KiCad's own interpreter.  If the system
python cannot import it, this script re-executes itself with the interpreter
found inside an extracted KiCad AppImage (see ``_find_kicad_python``).

Run: python3 hw/scripts/gen_pcb_nets.py
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROJECT = ROOT / "project" / "v1_au7p"
SCH = PROJECT / "pcie_snn_v1.kicad_sch"
PCB = PROJECT / "pcie_snn_v1.kicad_pcb"

sys.path.insert(0, str(HERE))
from kicad_common import parse_sexpr, sexpr_all, sexpr_get  # noqa: E402

# KiCad emits an "unconnected-(REF-PinName-PadNN)" single-pad net for every
# explicitly no-connected pin.  Real "Update PCB from Schematic" keeps them, so
# this script does too: dropping them makes the schematic-parity DRC report a
# net conflict for each one.  They never route anywhere.
UNCONNECTED = "unconnected-("


def is_nc_net(name: str) -> bool:
    return name.startswith(UNCONNECTED)


# --------------------------------------------------------------------------
# Interpreter discovery
# --------------------------------------------------------------------------


def _squashfs_candidates() -> list[Path]:
    out = []
    env = os.environ.get("KICAD_APPIMAGE_ROOT")
    if env:
        out.append(Path(env))
    out += [
        Path("/tmp/opencode/kicad-app/squashfs-root"),
        Path.home() / ".cache" / "kicad-appimage" / "squashfs-root",
    ]
    return out


def _env_for(squash: Path) -> dict[str, str]:
    env = dict(os.environ)
    shared = squash / "shared"
    env["PYTHONHOME"] = str(shared)
    env["PYTHONPATH"] = ":".join(
        [
            str(shared / "lib" / "python3.11"),
            str(shared / "lib" / "python3.11" / "dist-packages"),
            str(shared / "lib" / "python3.11" / "lib-dynload"),
        ]
    )
    env["LD_LIBRARY_PATH"] = ":".join([str(squash / "lib"), str(shared / "lib")])
    return env


def _find_kicad_python() -> tuple[Path, dict[str, str]] | None:
    explicit = os.environ.get("KICAD_PYTHON")
    if explicit:
        return Path(explicit), dict(os.environ)
    for squash in _squashfs_candidates():
        py = squash / "bin" / "python3.11"
        if py.is_file():
            return py, _env_for(squash)
    return None


def _ensure_pcbnew() -> None:
    try:
        import pcbnew  # noqa: F401
        return
    except ImportError:
        pass
    found = _find_kicad_python()
    if found is None:
        raise SystemExit(
            "pcbnew is not importable and no KiCad AppImage was found.\n"
            "Extract one first, e.g.:\n"
            "  mkdir -p /tmp/opencode/kicad-app && cd /tmp/opencode/kicad-app\n"
            "  /opt/kicad-10.0.8/kicad-10.0.8-x86_64.AppImage --appimage-extract\n"
            "or set KICAD_PYTHON to an interpreter that can import pcbnew."
        )
    py, env = found
    print(f"re-executing with {py}", file=sys.stderr)
    os.execve(str(py), [str(py), str(Path(__file__).resolve()), *sys.argv[1:]], env)


# --------------------------------------------------------------------------
# Netlist
# --------------------------------------------------------------------------


def export_netlist(path: Path) -> None:
    cmd = ["kicad-cli", "sch", "export", "netlist", "-o", str(path), str(SCH)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not path.is_file():
        raise SystemExit(f"netlist export failed:\n{res.stdout}\n{res.stderr}")


def _val(node, key: str, default: str = "") -> str:
    item = sexpr_get(node, key)
    if item is None or len(item) < 2:
        return default
    v = item[1].strip('"')
    return "" if v == "~" else v


def read_netlist(path: Path) -> tuple[dict[str, dict[str, str]],
                                      dict[tuple[str, str], str]]:
    root = parse_sexpr(path.read_text())[0]
    comps: dict[str, dict[str, str]] = {}
    for c in sexpr_all(sexpr_get(root, "components"), "comp"):
        ref = _val(c, "ref")
        # `(field (name "X") "value")` -- the value is a bare string child.
        fields: dict[str, str] = {}
        for f in sexpr_all(sexpr_get(c, "fields"), "field"):
            name, text = "", ""
            for child in f[1:]:
                if isinstance(child, list) and child and child[0] == "name":
                    name = child[1].strip('"')
                elif isinstance(child, str):
                    text = child.strip('"')
            if name:
                fields[name] = "" if text == "~" else text
        comps[ref] = {
            "value": _val(c, "value"),
            "footprint": _val(c, "footprint"),
            "datasheet": _val(c, "datasheet"),
            "description": fields.get("Description", ""),
        }
    pins: dict[tuple[str, str], str] = {}
    for net in sexpr_all(sexpr_get(root, "nets"), "net"):
        name = sexpr_get(net, "name")[1].strip('"')
        for node in sexpr_all(net, "node"):
            ref = sexpr_get(node, "ref")[1].strip('"')
            pin = sexpr_get(node, "pin")[1].strip('"')
            key = (ref, pin)
            if key in pins and pins[key] != name:
                raise SystemExit(f"{ref}.{pin} is on two nets: {pins[key]}, {name}")
            pins[key] = name
    return comps, pins


# --------------------------------------------------------------------------
# Board update
# --------------------------------------------------------------------------


def update_board(board_path: Path, netlist_path: Path) -> str:
    import pcbnew

    comps, pins = read_netlist(netlist_path)
    board = pcbnew.LoadBoard(str(board_path))

    by_ref = {str(fp.GetReference()): fp for fp in board.GetFootprints()}
    missing = [c for c in comps if c not in by_ref]
    if missing:
        raise SystemExit(f"footprints not on board: {', '.join(missing)}")
    extra = sorted(set(by_ref) - set(comps))
    if extra:
        raise SystemExit(f"footprints on board but not in netlist: {', '.join(extra)}")

    # Create every net first so pad assignment cannot fail midway.
    nets = {}
    for name in sorted(set(pins.values())):
        item = board.FindNet(name)
        if item is None:
            item = pcbnew.NETINFO_ITEM(board, name)
            board.Add(item)
        nets[name] = item

    assigned = 0
    nc_pads = 0
    orphan = []
    for ref, fp in by_ref.items():
        # Same field sync the GUI updater does (value, datasheet, footprint).
        info = comps[ref]
        if info["value"] and str(fp.GetValue()) != info["value"]:
            fp.SetValue(info["value"])
        for field in ("Datasheet", "Description"):
            f = fp.GetField(field)
            if f is not None and info[field.lower()] != str(f.GetText()):
                f.SetText(info[field.lower()])

        pads = {str(p.GetNumber()): p for p in fp.Pads()}
        unknown = {pin for (r, pin) in pins if r == ref} - set(pads)
        if unknown:
            raise SystemExit(f"{ref}: netlist pins missing on footprint: {sorted(unknown)}")
        for num, pad in pads.items():
            name = pins.get((ref, num))
            if name is None:
                pad.SetNetCode(0)
                orphan.append(f"{ref}.{num}")
            elif is_nc_net(name):
                pad.SetNet(nets[name])
                nc_pads += 1
            else:
                pad.SetNet(nets[name])
                assigned += 1

    board.BuildListOfNets()
    board.SynchronizeNetsAndNetClasses(False)

    tmp = Path(tempfile.mkdtemp(prefix="pcbnets-")) / board_path.name
    pcbnew.SaveBoard(str(tmp), board)
    new_bytes = tmp.read_bytes()
    old_bytes = board_path.read_bytes()

    if new_bytes != old_bytes:
        board_path.write_bytes(new_bytes)

    lines = [
        f"components: {len(comps)}",
        f"nets: {len(nets)}",
        f"pads connected: {assigned}",
        f"pads on unconnected-(...) nets (schematic no-connect): {nc_pads}",
        f"pads left without a net: {len(orphan)}",
        f"board {'updated' if new_bytes != old_bytes else 'unchanged'}: {board_path}",
    ]
    return "\n".join(lines)


def main() -> None:
    _ensure_pcbnew()
    ap = argparse.ArgumentParser()
    ap.add_argument("--netlist", type=Path, help="use an existing netlist file")
    args = ap.parse_args()

    if args.netlist:
        print(update_board(PCB, args.netlist))
        return

    tmp = Path(tempfile.mkdtemp(prefix="pcbnets-"))
    net_file = tmp / "pcie_snn_v1.net"
    export_netlist(net_file)
    print(update_board(PCB, net_file))


if __name__ == "__main__":
    main()
