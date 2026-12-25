# One-byte write to I2C address 0x50 at about 91 kHz from 60 MHz.
# Requires UI2 high, bus idle before launch, pull-ups and no clock stretching.
TX 0xa0
OE 4
DELAY 335
OE 12
byte:
COUNT 8
bit:
DELAY 18
SEND 4 MSB OD
DELAY 303
XOR 8 OE
DELAY 335
XOR 8 OE
LOOP bit
# Ninth bit. Release SDA and sample the target before SCL falls.
DELAY 18
OE 8
DELAY 303
OE 0
DELAY 334
IN UIO2 MSB
OE 8
# Append a one after each ACK bit. Only the first ACK yields RX == 1.
IN UI2 MSB
TX 1
BNE stop
TX 0x96
JMP byte
stop:
DELAY 18
OE 12
DELAY 301
OE 4
DELAY 335
OE 0
PUSH
HALT
