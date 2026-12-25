# Wait for idle, validate start, sample 8N1 around bit centers.
idle:
WAIT UI3 1
WAIT UI3 0
DELAY 259
BR UI3 1 idle
COUNT 8
DELAY 519
data:
IN UI3 LSB
DELAY 519
LOOP data
BR UI3 0 framing_error
PUSH
HALT
framing_error:
STATUS 0xff
HALT
