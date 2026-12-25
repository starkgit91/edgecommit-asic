"""All stimulus and checks use only Tiny Tapeout pins. Change inputs on falling edges."""
from cocotb.triggers import ClockCycles

async def cycles(dut,n):
    if n > 0:
        await ClockCycles(dut.clk,n,rising=False)

async def reset(dut):
    dut.ena.value=1
    dut.rst_n.value=0
    dut.ui_in.value=0x84
    dut.uio_in.value=0
    await cycles(dut,6)
    dut.rst_n.value=1
    await cycles(dut,5)
    assert int(dut.uio_oe.value)==0

async def config_mode(dut):
    dut.ui_in.value=0x84
    await cycles(dut,5)
    assert int(dut.uio_oe.value)==0
    dut.uio_in.value=0

async def strobe(dut,op,value):
    assert 0<=value<=255
    cmd=0x84|(op<<3)
    dut.uio_in.value=value
    dut.ui_in.value=cmd
    await cycles(dut,1)
    dut.ui_in.value=cmd|64
    await cycles(dut,3)
    dut.ui_in.value=cmd
    await cycles(dut,3)

async def cfg(dut,index,value):
    await strobe(dut,0,index)
    await strobe(dut,4,value)

async def load_program(dut,words):
    assert 1<=len(words)<=32
    await strobe(dut,0,0)
    for word in words:
        await strobe(dut,1,word&255)
        await strobe(dut,2,word>>8)

async def write_mem(dut,addr,word):
    await strobe(dut,0,addr)
    await strobe(dut,1,word&255)
    await strobe(dut,3,word>>8)

async def read_mem(dut,addr):
    await strobe(dut,0,addr)
    result=0
    for op in (6,5):
        dut.ui_in.value=0x84|(op<<3)
        await cycles(dut,5)
        result=(result<<8)|int(dut.uo_out.value)
    return result

async def start(dut,ui=4,uio=0):
    dut.ui_in.value=ui
    dut.uio_in.value=uio
    await cycles(dut,3)
