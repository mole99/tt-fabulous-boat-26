# SPDX-FileCopyrightText: © 2025 Leo Moser <leomoser99@gmail.com>
# SPDX-License-Identifier: Apache-2.0

import os
import re
import sys
import math
import random
from pathlib import Path
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, Timer, Edge, RisingEdge, FallingEdge
from cocotb.regression import TestFactory
from cocotb_tools.runner import get_runner
from cocotb.types import LogicArray, Logic

proj_path = Path(__file__).resolve().parent
fabric = os.getenv("FABRIC", "tiny_fabric_boat_26")
tile_library = os.getenv("TILE_LIBRARY", "tiny")
emulation = os.getenv("EMULATION", False)

FRAME_BITS_PER_ROW = 32
MAX_FRAMES_PER_COL = 20
FRAME_SELECT_WIDTH = 5 # hardcoded, should be based on FABRIC_NUM_COLUMNS

BITSTREAM_START = 0xFAB0FAB1
DESYNC_FLAG = 20

NUM_ROWS = 6
NUM_COLUMNS = 6

async def send_word(dut, word):
    for i in range(32):
        bit = word >> (31-i) & 0x1
        
        # Set the bit, sample 0
        dut.ui_in.value = bit << 1 | 0
        
        await RisingEdge(dut.clk)
        
        # Set the bit, sample 1
        dut.ui_in.value = bit << 1 | 1

        await RisingEdge(dut.clk)

async def clear_bitstream(dut):
    if emulation:
        return

    print("Clearing the bitstream...")

    # Header
    await send_word(dut, 0xFAB0FAB1)

    for column in reversed(range(NUM_COLUMNS)):
        for frame in reversed(range(MAX_FRAMES_PER_COL)):
            header = (column & 0x1F) << 27 | (1<<frame) & 0xFFFFF
            await send_word(dut, header)

            for row in reversed(range(NUM_ROWS)):
                await send_word(dut, 0x00000000)
    
    header = 1 << DESYNC_FLAG
    await send_word(dut, header)

async def upload_bitstream(dut, bitstream_path):
    if emulation:
        return
    
    print(f'Uploading bitstream: {bitstream_path}')
    
    with open(bitstream_path, 'br') as f:
        # Wait for start of bitstream
        while data := f.read(4):
            word = int.from_bytes(data, "big")
            print(data)
            await send_word(dut, word)

@cocotb.test()
async def test_top_addition(dut):
    """Load bitstream for top_addition"""

    cocotb.start_soon(Clock(dut.clk, 10, 'ns').start())

    # Reset configuration
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 10)

    # Enable configuration
    dut.rst_n.value = 0

    # Upload the bitstream
    await clear_bitstream(dut)
    await upload_bitstream(dut, proj_path / f'../user_designs/designs/{tile_library}/top_addition/top_addition.bit')
    await ClockCycles(dut.clk, 10)
    
    # Disable configuration
    dut.rst_n.value = 1

    for i in range(32):
        # Get a random value
        value_a = random.randint(0, 2**len(dut.ui_in.value)-1)
        value_b = random.randint(0, 2**len(dut.uio_in.value)-1)
        
        result = (value_a + value_b) & 0xFF

        dut.ui_in.value = value_a
        dut.uio_in.value = value_b

        await RisingEdge(dut.clk)
        assert dut.uo_out.value == result

@cocotb.test()
async def test_top_gf_sram_256x8_1rw(dut):
    """Load bitstream for top_gf_sram_256x8_1rw"""

    cocotb.start_soon(Clock(dut.clk, 10, 'ns').start())

    # defaults
    dut.ui_in.value = 0
    dut.uio_in.value = 0

    # Reset configuration
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)

    # Enable configuration
    dut.rst_n.value = 0

    # Upload the bitstream
    await clear_bitstream(dut)
    await upload_bitstream(dut, proj_path / f'../user_designs/designs/{tile_library}/top_gf_sram_256x8_1rw/top_gf_sram_256x8_1rw.bit')
    await ClockCycles(dut.clk, 10)
    
    # Disable configuration
    dut.rst_n.value = 1 # Well... rst_n is our rw signal, write
    
    await ClockCycles(dut.clk, 10)
    
    # Fill the memory with data
    for i in range(256):
        dut.ui_in.value = i # address
        dut.uio_in.value = i # data
        await ClockCycles(dut.clk, 1)

    dut.rst_n.value = 0 # now, read

    await ClockCycles(dut.clk, 10)
    
    # Read from both read ports
    for i in range(256):
        dut.ui_in.value = i # address
        await ClockCycles(dut.clk, 2)
        
        assert(dut.uo_out.value == i)

@cocotb.test()
async def test_top_counter(dut):
    """Load bitstream for top_counter"""

    cocotb.start_soon(Clock(dut.clk, 10, 'ns').start())

    # Reset configuration
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 10)

    # Enable configuration
    dut.rst_n.value = 0

    # Upload the bitstream
    await clear_bitstream(dut)
    await upload_bitstream(dut, proj_path / f'../user_designs/designs/{tile_library}/top_counter/top_counter.bit')
    await ClockCycles(dut.clk, 10)
    
    # Disable configuration
    dut.rst_n.value = 1

    NUM_CYCLES = 123
    await ClockCycles(dut.clk, NUM_CYCLES)
    
    assert dut.uo_out.value == NUM_CYCLES-1

@cocotb.test()
async def test_memory_init(dut):
    """Load bitstream for memory_init"""

    cocotb.start_soon(Clock(dut.clk, 10, 'ns').start())
    
    # Reset inputs
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    
    # Reset configuration
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 10)

    # Enable configuration
    dut.rst_n.value = 0

    # Upload the bitstream
    await clear_bitstream(dut)
    await upload_bitstream(dut, proj_path / f'../user_designs/designs/{tile_library}/memory_init/memory_init.bit')
    await ClockCycles(dut.clk, 10)
    
    # Disable configuration
    dut.rst_n.value = 1

    await ClockCycles(dut.clk, 10)
    
    golden_text = "Lorem ipsum dolor sit amet, consetetur sadipscing elitr, sed diam nonumy eirmod tempor invidunt ut labore et dolore magna aliquyam erat, sed diam voluptua. At vero eos et accusam et justo duo dolores et ea rebum. Stet clita kasd gubergren, no sea takimata sanctus est Lorem ipsum dolor sit amet. Lorem ipsum dolor sit amet, consetetur sadipscing elitr, sed diam nonumy eirmod tempor invidunt ut labore et dolore magna aliquyam erat, sed diam voluptua. At vero eos et accusam et justo duo dolores et ea rebum. Stet clita kasd gubergren, no sea takimata sanctus est Lorem ipsum dolor sit amet."
    
    text = ""
    for i in range(256):
        dut.ui_in.value = i
        await ClockCycles(dut.clk, 2)
        print(dut.uo_out.value)
        text += chr(int(dut.uo_out.value))

    print(text)
    
    assert text in golden_text

#@cocotb.test()
async def test_load_memory(dut):
    """Load bitstream for load_memory"""

    cocotb.start_soon(Clock(dut.clk, 10, 'ns').start())

    # Reset configuration
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 10)

    # Enable configuration
    dut.rst_n.value = 0

    # Upload the bitstream
    await clear_bitstream(dut)
    await upload_bitstream(dut, proj_path / f'../user_designs/load_memory/load_memory.bit')
    await ClockCycles(dut.clk, 10)
    
    # Disable configuration
    dut.rst_n.value = 1

    NUM_CYCLES = 123
    await ClockCycles(dut.clk, NUM_CYCLES)

if __name__ == "__main__":

    sim = os.getenv("SIM", "icarus")
    pdk_root = os.getenv("PDK_ROOT", Path("~/.ciel").expanduser())
    pdk = os.getenv("PDK", "gf180mcuD")
    scl = os.getenv("SCL", "gf180mcu_fd_sc_mcu7t5v0")
    gl = os.getenv("GL", None)
    emulation = os.getenv("EMULATION", False)
    tile_library = os.getenv("TILE_LIBRARY", "tiny")
    
    if emulation and gl:
        print("Error: EMULATION and GL can't be set at the same time.")
        sys.exit(1)
    
    hdl_toplevel = "tt_um_fabulous_boat_26"
    
    tiles_path = Path(proj_path / "../ip/fabulous-tiles")
    primitives_path = Path(tiles_path) / "primitives"
    tile_library_path = Path(tiles_path) / "tiles" / tile_library
    
    extra_tiles_path = Path(proj_path / "../ip/extra-tiles")
    extra_primitives_path = Path(extra_tiles_path) / "primitives"
    extra_tile_library_path = Path(extra_tiles_path) / "tiles" / tile_library
    
    sources = []
    defines = {}
    test_filter = None
    
    # SRAM
    sources.append(Path(pdk_root) / pdk / "libs.ref/gf180mcu_ocd_ip_sram/verilog/gf180mcu_ocd_ip_sram__sram256x8m8wm1.v")
    
    # Logo
    sources.append(proj_path / "../ip/gf180mcu_leo_ip__boat_credits/vh/gf180mcu_leo_ip__boat_credits.vh")
    
    # RTL
    if not gl:
        if emulation:
            sources.append(proj_path / f'../user_designs/designs/{tile_library}/{emulation}/{emulation}.vh')
            defines["EMULATION"] = True
            test_filter = "test_" + emulation
    
        primitives_files = list(primitives_path.glob('**/fabulous/*.v'))
        tile_files = list(tile_library_path.glob(f'**/macro/{pdk}/fabulous/*.v'))

        #print(f"Primitive sources: {primitives_files}")
        #print(f"Tile sources: {tile_files}")
    
        sources.extend(primitives_files)
        sources.extend(tile_files)

        extra_primitives_files = list(extra_primitives_path.glob('**/fabulous/*.v'))
        extra_tile_files = list(extra_tile_library_path.glob(f'**/macro/{pdk}/fabulous/*.v'))

        #print(f"Extra primitive sources: {extra_primitives_files}")
        #print(f"Extra tile sources: {extra_tile_files}")
    
        sources.extend(extra_primitives_files)
        sources.extend(extra_tile_files)

        # Add models pack
        sources.append(tiles_path / "models_pack.v")

        # Add custom cells
        sources.append(tiles_path / "custom.v")

        # Add fabric netlist
        sources.append(proj_path / f'../fabrics/{fabric}/macro/{pdk}/fabulous/{fabric}.v')
    
        sources.append(proj_path / f"../src/{hdl_toplevel}.sv")
        sources.append(proj_path / f"../src/memory_config.sv")
        sources.append(proj_path / f"../ip/fabric_config/fabric_config.sv")
        sources.append(proj_path / f"../ip/fabric_bitbang/fabric_bitbang.sv")
    
    # Gate-level
    else:
        # SCL models
        sources.append(Path(pdk_root) / pdk / "libs.ref" / scl / f"verilog/{scl}.v")
        if scl != "gf180mcu_as_sc_mcu7t3v3":
            sources.append(Path(pdk_root) / pdk / "libs.ref" / scl / "verilog/primitives.v")

        # We use the unpowered netlist
        sources.append(proj_path / f"../macro/nl/{hdl_toplevel}.nl.v")

        """
        # Tile GL netlists
        tile_files = list(tile_library_path.glob(f'**/macro/{pdk}/nl/*.nl.v'))
        #print(f"Tile sources: {tile_files}")
        sources.extend(tile_files)
        
        # Fabric GL netlist
        sources.append(proj_path / f'../fabrics/{fabric}/macro/{pdk}/nl/{fabric}.nl.v')
        """
        
        # Use RTL/GL mix
        primitives_files = list(primitives_path.glob('**/fabulous/*.v'))
        tile_files = list(tile_library_path.glob(f'**/macro/{pdk}/fabulous/*.v'))

        #print(f"Primitive sources: {primitives_files}")
        #print(f"Tile sources: {tile_files}")
    
        sources.extend(primitives_files)
        sources.extend(tile_files)

        extra_primitives_files = list(extra_primitives_path.glob('**/fabulous/*.v'))
        extra_tile_files = list(extra_tile_library_path.glob(f'**/macro/{pdk}/fabulous/*.v'))

        #print(f"Extra primitive sources: {extra_primitives_files}")
        #print(f"Extra tile sources: {extra_tile_files}")
    
        sources.extend(extra_primitives_files)
        sources.extend(extra_tile_files)
 
        # Add models pack
        sources.append(tiles_path / "models_pack.v")

        # Add custom cells
        sources.append(tiles_path / "custom.v")

        # Add fabric netlist
        sources.append(proj_path / f'../fabrics/{fabric}/macro/{pdk}/fabulous/{fabric}.v')

        #defines["USE_POWER_PINS"] = False

    runner = get_runner(sim)
    runner.build(
        sources=sources,
        hdl_toplevel=hdl_toplevel,
        defines=defines,
        always=True,
        clean=True,
        timescale=("1ns", "1ps"),
        waves=True,
    )

    runner.test(
        hdl_toplevel=hdl_toplevel,
        test_module="top_tb",
        plusargs=['-fst'],
        waves=True,
        test_filter=test_filter,
    )
