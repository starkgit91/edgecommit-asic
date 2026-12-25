"""Replay the MicroPython loader's actual write sequence over the public pins."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from board.load import load
from sw.edgecommit import PROFILES, compile_profile
from bus import cycles


class Pins:
    def __init__(self, name, steps):
        self.name, self.steps = name, steps
        self._value = 0

    @property
    def value(self):
        if self.name == "uo":
            v = self.steps["read"].pop(0)
            self.steps["ops"].append(("check", v))
            return v
        return self._value

    @value.setter
    def value(self, value):
        self._value = value
        self.steps["ops"].append((self.name, value))


async def loader_replay(dut):
    image = compile_profile(PROFILES["table"], layout="split", slots=24)
    steps = {"ops": [], "read": [v for word in image["ram"] for v in (word & 255, word >> 8)]}
    board = SimpleNamespace(ui_in=Pins("ui", steps), uio_in=Pins("data", steps),
                            uio_oe_pico=Pins("oe", steps), uo_out=Pins("uo", steps),
                            reset_project=lambda x: steps["ops"].append(("rst", not x)))
    with TemporaryDirectory() as directory:
        path = Path(directory) / "table.json"
        path.write_text(json.dumps(image))
        with patch("board.load.time") as time:
            time.sleep_us.side_effect = lambda _: steps["ops"].append(("wait", 7))
            load(board, path)
    assert not steps["read"]
    dut.ena.value = 1
    dut.rst_n.value = 0
    dut.uio_in.value = 0
    driving = 0
    for kind, value in steps["ops"]:
        if kind == "ui":
            dut.ui_in.value = value
        if kind == "data":
            dut.uio_in.value = value
        if kind == "rst":
            dut.rst_n.value = int(value)
        if kind == "oe":
            driving = value
        if kind == "wait":
            await cycles(dut, value)
            assert (int(dut.uio_oe.value) & driving) == 0
        if kind == "check":
            assert int(dut.uo_out.value) == value
    assert not driving
