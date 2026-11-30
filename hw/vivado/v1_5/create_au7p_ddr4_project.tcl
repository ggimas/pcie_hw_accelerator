# create_au7p_ddr4_project.tcl
# ---------------------------------------------------------------------------
# Reproducible Vivado 2026.2 project for the AU7P v1.5 board (PCIe + x16 DDR4).
# Part: XCAU7P-SBVC484-2-I.  DDR4 MIG configured for ISSI IS43QR16256B-083RBL
# equivalent (Micron MT40A256M16GE-083E, 4 Gb, x16, 2400 MT/s).
#
# Usage:
#   source /opt/Xilinx/2026.2/2026.2/Vivado/settings64.sh
#   export XILINXD_LICENSE_FILE=$HOME/.Xilinx/Xilinx.lic
#   vivado -mode batch -nojournal -nolog -source hw/vivado/v1_5/create_au7p_ddr4_project.tcl
# ---------------------------------------------------------------------------

set proj_name "au7p_ddr4"
set proj_dir  [file normalize "$::env(HOME)/vivado_projects/au7p_ddr4"]
set part      "xcau7p-sbvc484-2-i"
set top       "au7p_ddr4_top"

set script_dir [file normalize [file dirname [info script]]]
set src_dir    [file join $script_dir "au7p_ddr4_top.v"]
set xdc_dir    [file join $script_dir "au7p_ddr4.xdc"]

puts "INFO: project dir = $proj_dir"
puts "INFO: part        = $part"

if {[file exists $proj_dir]} { file delete -force $proj_dir }
file mkdir $proj_dir

create_project $proj_name $proj_dir -part $part -force

# Source files.
add_files -fileset sources_1 $src_dir
set_property top $top [get_filesets sources_1]

# PCIe Gen3 x4 endpoint IP.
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
set_property CONFIG.pf0_msix_enabled {false}                $ip
generate_target all [get_files pcie4c_0.xci]

# DDR4 MIG IP (x16, 2400 MT/s, Micron equivalent for ISSI IS43QR16256B-083RBL).
create_ip -name ddr4 -vendor xilinx.com -library ip -version 2.2 -module_name ddr4_0
set ip [get_ips ddr4_0]
set_property CONFIG.C0.DDR4_MemoryPart {MT40A256M16GE-083E} $ip
set_property CONFIG.C0.DDR4_DataWidth {16} $ip
set_property CONFIG.C0.DDR4_AxiDataWidth {128} $ip
set_property CONFIG.C0.DDR4_AxiIDWidth {4} $ip
set_property CONFIG.C0.DDR4_BurstLength {8} $ip
generate_target all [get_files ddr4_0.xci]

# Constraints.
add_files -fileset constrs_1 $xdc_dir

# Project settings.
set_property target_language Verilog [current_project]
set_property simulator_language Mixed [current_project]
set_property default_lib work [current_project]

set_property strategy "Vivado Synthesis Defaults" [get_runs synth_1]
set_property strategy "Vivado Implementation Defaults" [get_runs impl_1]

puts "INFO: PROJECT_CREATED at $proj_dir"
puts "INFO: open with: vivado $proj_dir/$proj_name.xpr"
close_project
