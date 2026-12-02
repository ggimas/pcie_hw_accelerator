# create_au7p_project.tcl
# ---------------------------------------------------------------------------
# Reproducible Vivado 2026.2 project for the AU7P PCIe Gen3 x4 endpoint.
#
# Usage:
#   source /opt/Xilinx/2026.2/2026.2/Vivado/settings64.sh
#   export XILINXD_LICENSE_FILE="$HOME/.Xilinx/Xilinx.lic"
#   vivado -mode batch -nojournal -nolog -source hw/vivado/create_au7p_project.tcl
#
# The project is created at ~/vivado_projects/au7p_pcie.  Re-running this
# script overwrites that directory (-force).
# ---------------------------------------------------------------------------

set proj_name "au7p_pcie"
set proj_dir  [file normalize "$::env(HOME)/vivado_projects/au7p_pcie"]
set part      "xcau7p-sbvc484-2-i"
set top       "au7p_pcie_top"

set script_dir [file normalize [file dirname [info script]]]
set src_dir    [file join $script_dir "src"]
set xdc_dir    [file join $script_dir "constraints"]

puts "INFO: project dir = $proj_dir"
puts "INFO: part        = $part"

# Clean slate.
if {[file exists $proj_dir]} {
    file delete -force $proj_dir
}
file mkdir $proj_dir

create_project $proj_name $proj_dir -part $part -force

# Source files.
add_files -fileset sources_1 [file join $src_dir "au7p_pcie_top.v"]
add_files -fileset sources_1 [file join $src_dir "hyperram_ctrl.v"]
set_property source_mgmt_mode None [current_project]
set_property top $top [get_filesets sources_1]

# Testbenches.
set tb_dir [file join $script_dir "tb"]
add_files -fileset sim_1 [file join $tb_dir "hyperram_model.v"]
add_files -fileset sim_1 [file join $tb_dir "tb_hyperram_ctrl.v"]
add_files -fileset sim_1 [file join $tb_dir "tb_hyperram_ddr.v"]
set_property top tb_hyperram_ctrl [get_filesets sim_1]

# PCIe Gen3 x4 endpoint IP (pcie4c_uscale_plus, the only PCIe IP
# available for AU7P in Vivado 2026.2).
create_ip -name pcie4c_uscale_plus -vendor xilinx.com -library ip -version 1.0 \
    -module_name pcie4c_0
set ip [get_ips pcie4c_0]
set_property CONFIG.PL_LINK_CAP_MAX_LINK_SPEED {8.0_GT/s}  $ip
set_property CONFIG.PL_LINK_CAP_MAX_LINK_WIDTH {X4}         $ip
set_property CONFIG.mode_selection {Advanced}                $ip
set_property CONFIG.pf0_bar0_enabled {true}                 $ip
set_property CONFIG.pf0_bar0_64bit {true}                   $ip
set_property CONFIG.pf0_bar0_prefetchable {true}            $ip
set_property CONFIG.pf0_bar0_type {Memory}                  $ip
set_property CONFIG.pf0_bar0_scale {Kilobytes}             $ip
set_property CONFIG.pf0_bar0_size {256}                     $ip
set_property CONFIG.pf0_msi_enabled {true}                  $ip
set_property CONFIG.PF0_MSI_CAP_MULTIMSGCAP {4_vectors}     $ip
set_property CONFIG.ext_sys_clk_bufg {true} $ip
generate_target all [get_files pcie4c_0.xci]

# Constraints (placeholders; filled in during I/O planning).
add_files -fileset constrs_1 [file join $xdc_dir "au7p_pcie.xdc"]

# Project-wide settings.
set_property target_language Verilog [current_project]
set_property simulator_language Mixed [current_project]
set_property default_lib work [current_project]
set_property board_part "" [current_project]

# A small set of useful run strategies (defaults are fine; keep explicit).
set_property strategy "Vivado Synthesis Defaults" [get_runs synth_1]
set_property strategy "Vivado Implementation Defaults" [get_runs impl_1]

puts "INFO: PROJECT_CREATED at $proj_dir"
puts "INFO: open with: vivado $proj_dir/$proj_name.xpr"
close_project
