# Single address-only write probe, start from idle. External pull-ups.
# ACK only address 0x50 with W=0. Mailbox captures the raw address byte.
TX 0xa0
COUNT 8
idle:
WAIT UIO3 1
WAIT UIO2 1
WAIT UIO2 0
BR UIO3 0 idle
WAIT UIO3 0
data:
WAIT UIO3 1
IN UIO2 MSB
WAIT UIO3 0
LOOP data
PUSH
BNE done
OE 4
WAIT UIO3 1
WAIT UIO3 0
OE 0
done:
HALT
