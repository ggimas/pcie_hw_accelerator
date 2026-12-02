# check_hyperram_ddr_synth.tcl
# ---------------------------------------------------------------------------
# Synthesis check for the IDDR/ODDR HyperRAM datapath on AU7P.
#
# Uses a scratch project so the main au7p_pcie project keeps au7p_pcie_top as
# its top.  Run:
#
#   source /opt/Xilinx/2026.2/2026.2/Vivado/settings64.sh
#   vivado -mode batch -source hw/vivado/check_hyperram_ddr_synth.tcl
#
# Pass criteria (printed at the end):
#   - synth_design Complete!, 100%
#   - "IDDR => IDDRE1" and "ODDR => OSERDESE3" retarget lines present
#   - no "failed to retarget" critical warnings
# ---------------------------------------------------------------------------
set script_dir [file dirname [file normalize [info script]]]
set src_dir    [file join $script_dir "src"]
set tb_dir     [file join $script_dir "tb"]

set part       "xcau7p-sbvc484-2-i"
set proj_dir   [file join [expr {[info exists ::env(TMPDIR)] ? $::env(TMPDIR) : "/tmp"}] \
                           "opencode" "au7p_hyperram_ddr_synth"]

if {[file exists $proj_dir]} { file delete -force $proj_dir }
file mkdir $proj_dir

create_project hyperram_ddr_synth $proj_dir -part $part -force -in_memory
set_property source_mgmt_mode None [current_project]

add_files -fileset sources_1 [file join $src_dir "hyperram_ctrl.v"]
add_files -fileset sources_1 [file join $tb_dir  "tb_hyperram_ddr.v"]
set_property top tb_hyperram_ddr [get_filesets sources_1]

synth_design -top tb_hyperram_ddr -part $part
write_checkpoint -force [file join $proj_dir "hyperram_ddr_synth.dcp"]

set idec  [llength [get_cells -hier -filter {REF_NAME == IDDRE1}]]
set oser  [llength [get_cells -hier -filter {REF_NAME == OSERDESE3}]]

puts "DDR_SYNTH IDDRE1=$idec OSERDESE3=$oser"

if {$idec == 0 || $oser == 0} {
    error "DDR_SYNTH FAILED: expected IDDRE1 and OSERDESE3 cells (got IDDRE1=$idec OSERDESE3=$oser)"
}
puts "DDR_SYNTH PASSED"
close_project
