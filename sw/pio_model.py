"""Clock-by-clock ISA model with an ideal, two-stage input synchronizer."""


class Engine:
    def __init__(self, words):
        self.words = words
        self.pc = self.tx = self.rx = self.count = self.delay = 0
        self.drive = self.oe = self.mailbox = self.sync1 = self.sync2 = 0

    def step(self, ui=0, uio=0):
        """Apply pin inputs for one clock, return OUT, OE and the mailbox."""
        w = self.words[self.pc]
        op, data = w >> 12, w & 255
        sampled = (self.sync2 >> ((w >> 5) & 15)) & 1
        flag = (w >> 9) & 1
        self.sync2, self.sync1 = self.sync1, ui | uio << 8
        nxt = (self.pc + 1) % 32
        if op == 0:
            nxt = self.pc
        elif op == 1:
            self.drive = data
        elif op == 2:
            self.oe = data
        elif op == 3:
            self.tx = data
        elif op == 4:
            self.count = data
        elif op == 5:
            if self.delay < w & 4095:
                self.delay += 1
                nxt = self.pc
            else:
                self.delay = 0
        elif op == 6:
            self.count = (self.count - 1) % 256
            if self.count:
                nxt = w & 31
        elif op == 7:
            nxt = w & 31
        elif op == 8:
            if sampled != flag:
                nxt = self.pc
        elif op == 9:
            if flag:
                self.rx = (sampled << 7) | (self.rx >> 1)
            else:
                self.rx = ((self.rx << 1) | sampled) & 255
        elif op == 10:
            if w & 256:
                bit = self.tx & 1
                self.tx >>= 1
            else:
                bit = self.tx >> 7
                self.tx = (self.tx << 1) & 255
            if w & 512:
                self.oe = self.oe & ~data if bit else self.oe | data
            else:
                self.drive = self.drive | data if bit else self.drive & ~data
        elif op == 11:
            if self.rx != self.tx:
                nxt = w & 31
        elif op == 12:
            self.mailbox = self.rx
        elif op == 13:
            if sampled == flag:
                nxt = w & 31
        elif op == 14:
            self.mailbox = data
        elif op == 15:
            if w & 256:
                self.oe ^= data
            else:
                self.drive ^= data
        else:
            raise ValueError(f"unimplemented opcode {op}")
        self.pc = nxt
        return self.drive, self.oe, self.mailbox
