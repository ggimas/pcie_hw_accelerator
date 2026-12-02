#!/usr/bin/env bash
# run_sim.sh
# ---------------------------------------------------------------------------
# Reproduce the hyperram_ctrl simulation with xsim, in both I/O modes.
#
#   ./hw/vivado/run_sim.sh            # both modes
#   ./hw/vivado/run_sim.sh beh        # behavioural IDDR/ODDR only
#   ./hw/vivado/run_sim.sh ddr        # real IDDR/ODDR primitives only
#
# Output is deterministic and self-checking: each run must print TEST PASSED
# and the script exits non-zero otherwise.  Build artefacts go to a temporary
# directory (not the repo) so `git status` stays clean.
# ---------------------------------------------------------------------------
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$here/../.." && pwd)"

# shellcheck source=/dev/null
source /opt/Xilinx/2026.2/2026.2/Vivado/settings64.sh >/dev/null 2>&1

mode="${1:-both}"
work="${TMPDIR:-/tmp}/opencode/hyperram_sim"
rm -rf "$work"
mkdir -p "$work"

src=(
    "$XILINX_VIVADO/data/verilog/src/glbl.v"
    "$root/hw/vivado/src/hyperram_ctrl.v"
    "$root/hw/vivado/tb/hyperram_model.v"
    "$root/hw/vivado/tb/tb_hyperram_ctrl.v"
)

run_one() {
    local tag="$1" defs="$2" snap="hyperram_$1"

    echo "--- xsim: $tag ---"
    # shellcheck disable=SC2086
    ( cd "$work" \
      && xvlog $defs "${src[@]}" >"$tag.xvlog" 2>&1 \
      && xelab tb_hyperram_ctrl glbl -s "$snap" --relax -L unisims_ver \
             >"$tag.xelab" 2>&1 \
      && timeout 300 xsim "$snap" -R >"$tag.out" 2>&1 )
    cat "$work/$tag.out"

    if ! grep -q 'TEST PASSED' "$work/$tag.out"; then
        echo "SIMULATION FAILED ($tag); logs in $work" >&2
        exit 1
    fi
}

case "$mode" in
    beh)  run_one beh "" ;;
    ddr)  run_one ddr "-d USE_DDR" ;;
    both) run_one beh ""; run_one ddr "-d USE_DDR" ;;
    *)    echo "usage: $0 [both|beh|ddr]" >&2; exit 2 ;;
esac

echo "ALL SIMULATIONS PASSED"
