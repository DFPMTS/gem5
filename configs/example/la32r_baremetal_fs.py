#!/usr/bin/env python3

# Copyright (c) 2024 gem5 Contributors
# All rights reserved.
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are
# met: redistributions of source code must retain the above copyright
# notice, this list of conditions and the following disclaimer;
# redistributions in binary form must reproduce the above copyright
# notice, this list of conditions and the following disclaimer in the
# documentation and/or other materials provided with the distribution;
# neither the name of the copyright holders nor the names of its
# contributors may be used to endorse or promote products derived from
# this software without specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
# "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
# LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
# A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
# OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
# SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
# LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
# DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
# THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
# (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

"""
This script creates a simple MIPS system for running bare-metal programs
in full-system (FS) mode. This provides true bare-metal execution with
hardware access, unlike syscall emulation mode.

Usage:
    ./build/MIPS/gem5.opt configs/example/mips_baremetal_fs.py --bootloader <path_to_mips_binary>

Example:
    ./build/MIPS/gem5.opt configs/example/mips_baremetal_fs.py --bootloader /path/to/mips_bootloader.elf
"""

import argparse
import os

import m5
from m5.objects import *

def create_system(args):
    """Create and configure the MIPS bare metal system."""
    
    # Create the system
    system = System()
    
    # Set the clock frequency of the system
    system.clk_domain = SrcClockDomain()
    system.clk_domain.clock = args.cpu_freq
    system.clk_domain.voltage_domain = VoltageDomain()
    
    # Set up the system for timing simulation
    system.mem_mode = "timing"
    system.mem_ranges = [AddrRange(args.mem_size)]
    
    # Create a LA32R CPU
    if args.cpu_type == "atomic":
        system.cpu = La32rAtomicSimpleCPU()
    elif args.cpu_type == "timing":
        system.cpu = La32rTimingSimpleCPU()
    elif args.cpu_type == "minor":
        system.cpu = La32rMinorCPU()
    elif args.cpu_type == "o3":
        system.cpu = La32rO3CPU()
    else:
        raise ValueError(f"Unknown CPU type: {args.cpu_type}")
    
    # Create a memory bus (system crossbar)
    system.membus = SystemXBar()
    
    # Hook the CPU ports up to the membus
    system.cpu.icache_port = system.membus.cpu_side_ports
    system.cpu.dcache_port = system.membus.cpu_side_ports
    
    # Create threads and ISA instances for the CPU
    system.cpu.createThreads()
    
    # Create interrupt controller for the CPU
    system.cpu.createInterruptController()
    
    # Create a DDR3 memory controller and connect it to the membus
    system.mem_ctrl = MemCtrl()
    system.mem_ctrl.dram = DDR3_1600_8x8()
    system.mem_ctrl.dram.range = system.mem_ranges[0]
    system.mem_ctrl.port = system.membus.mem_side_ports
    
    # Connect the system port to the membus
    system.system_port = system.membus.cpu_side_ports
    
    # Set up the bare metal workload
    if not os.path.exists(args.bootloader):
        raise FileNotFoundError(f"Bootloader file not found: {args.bootloader}")
    
    # Initialize the MIPS bare metal workload
    system.workload = La32rBareMetal(
        bootloader=args.bootloader,
        bare_metal=True,
    )
    
    return system

def main():
    parser = argparse.ArgumentParser(
        description="Simple MIPS bare-metal full-system simulation",
        epilog=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--bootloader", 
        type=str, 
        required=True,
        help="Path to the MIPS bootloader/binary to execute"
    )
    
    parser.add_argument(
        "--cpu-type",
        type=str,
        choices=["atomic", "timing", "minor", "o3"],
        default="timing",
        help="CPU model to use (default: timing)"
    )
    
    parser.add_argument(
        "--cpu-freq",
        type=str,
        default="1GHz",
        help="CPU frequency (default: 1GHz)"
    )
    
    parser.add_argument(
        "--mem-size",
        type=str,
        default="512MiB",
        help="Memory size (default: 512MiB)"
    )
    
    parser.add_argument(
        "--max-insts",
        type=int,
        default=None,
        help="Maximum number of instructions to simulate"
    )
    
    parser.add_argument(
        "--auto-reset-vect",
        action="store_true",
        default=True,
        help="Use bootloader entry point as reset vector (default: True)"
    )
    
    parser.add_argument(
        "--reset-vect",
        type=lambda x: int(x, 0),
        default=0x0,
        help="Reset vector address (default: 0x0, ignored if --auto-reset-vect is True)"
    )

    args = parser.parse_args()
    
    # Create the system
    system = create_system(args)
    
    # Set maximum instructions if specified
    if args.max_insts:
        system.cpu.max_insts_any_thread = args.max_insts
    
    # Create the root object and set full_system to True for FS mode
    root = Root(full_system=True, system=system)
    
    # Instantiate the simulation
    m5.instantiate()
    
    print(f"Beginning LA32R bare-metal full-system simulation!")
    print(f"Bootloader: {args.bootloader}")
    print(f"CPU Type: {args.cpu_type}")
    print(f"CPU Frequency: {args.cpu_freq}")
    print(f"Memory Size: {args.mem_size}")
    print(f"Reset Vector: {'Auto' if args.auto_reset_vect else hex(args.reset_vect)}")
    if args.max_insts:
        print(f"Max Instructions: {args.max_insts}")
    print()
    
    # Start the simulation
    exit_event = m5.simulate()
    
    print(f"Simulation completed!")
    print(f"Exiting @ tick {m5.curTick()} because {exit_event.getCause()}")
    print(f"Exit code: {exit_event.getCode()}")

if __name__ == "__m5_main__":
    main()