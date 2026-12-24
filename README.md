# edgecommit-asic : A Jane Street ASIC Protocol Emulator Contest
EdgeCommit — An Ultra-Low-Latency Programmable Protocol Emulator ASIC

EdgeCommit: A Speculative, Transaction-Aware Protocol Emulation Architecture with Deterministic Response Latency

# Competition constraints
Parameter
Specification
Technology node
IHP 130 nm CMOS5L
Maximum area
8 × 4 Tiny Tapeout tiles
Approximate area
1 mm²
Estimated logic budget
32,000 logic cells
Digital inputs
8
Digital outputs
8
Bidirectional pins
8
Recommended starting protocols
UART, SPI, I²C
Stretch goals
Low-speed USB, 10 Mbps Ethernet
Demo-board clock
60 MHz confirmed available
Submission deadline
19 January 2027, 5:29 PM IST


# What Jane Street needs from hardware besides HardCaml:
1. Understanding what Jane Street actually wants
My intuition about accelerating communication between hardware blocks is relevant. However, there is an important distinction in this competition.
Jane Street wants a chip that can be programmed after fabrication to emulate different communication protocols through precisely timed digital signals.
Their primary judging criterion is flexibility, followed by unique functionality, verification methodology and documentation. They explicitly allow architectures other than conventional CPUs.


 # well this is why I designed edgecommit-asic protocol emulator

The research gap I identified
Fast responses with correct state changes during interrupted transactions
Consider an FPGA or microcontroller communicating with an SPI sensor.
The controller sends a command requesting data from a FIFO inside that sensor.
The emulator must perform several operations.
Receive the command.
Decode the address.
Access the FIFO or memory.
Prepare the response.
Transmit data.
Update the internal device state.
The challenging part arises when the controller interrupts the transaction halfway through.
Should the emulator remove the sample from its FIFO? Should it preserve it? Should it restart from the beginning or continue from the interrupted position?
Different commercial devices require different answers.
A real-world example discovered during research
Suppose a sensor FIFO contains two samples, A and B.
The controller reads only part of sample A, terminates the transaction and subsequently retries.
Commercial sensor
Expected behavior
Analog Devices ADXL346
A single-byte read discards the remaining sample bytes. The next read retrieves B.
Bosch BMI160
An incomplete frame is repeated from its beginning, including its header.
Bosch BMP388
An incomplete ordinary frame is repeated unless at least two bits of its final byte have already been read, subject to its other FIFO conditions.
These behaviors are documented in the manufacturers' datasheets. �
analog.com +2
The particularly interesting case
Consider a four-byte BMP388 pressure frame containing 32 bits.
Transaction interrupted after
Expected next frame
8 bits
A
16 bits
A
24 bits
A
25 bits
A
26 bits
B
32 bits
B
Here, the frame count includes its header and excludes the SPI command and dummy byte. Assume ordinary pressure frames without FIFO overwrite.
A difference of one clock pulse changes the required internal hardware state.
This gives you an excellent research problem and a compelling hardware demonstration.
The question is Can you design one programmable ASIC that reproduces all these behaviors while providing extremely low response latency?

# My proposed novel architecture — EdgeCommit
The architecture combines concepts from:
Out-of-order processor execution
Speculative memory access
Transactional FIFOs
Programmable I/O processors
Hardware pattern matching
Deterministic real-time scheduling
Formal verification
The central idea is to separate preparing the response from committing its effects on device state.

# flowchart

 flowchart TD
    A["External GPIO / Protocol Pins"] --> B["Input Synchronizer & Edge Detector"]
    B --> C["Programmable Protocol Sequencer"]
    C --> D["Incremental Command Decoder"]
    D --> E["Candidate Response 0"]
    D --> F["Candidate Response 1"]
    G["Local FIFO and Register Memory"] --> E
    G --> F
    E --> H["Final-Bit Response Selector"]
    F --> H
    H --> I["Output Shift Engine"]
    I --> J["GPIO Output & Enable"]
    C --> K["Programmable Commit Controller"]
    I --> K
    K --> G
    L["Host Configuration Interface"] --> M["Writable Instruction Memory"]
    M --> C
    
# flowchart

    flowchart TD
    A["Receive 1101000"] --> B["Prepare both possible responses"]
    B --> C["Candidate 0x55"]
    B --> D["Candidate 0xAA"]
    E["Receive final command bit"] --> F{"Final bit"}
    C --> F
    D --> F
    F -->|0| G["Select 0x55"]
    F -->|1| H["Select 0xAA"]
    G --> I["Transmit at legal output edge"]
    H --> I

# Innovation 1 — Speculative response preparation
Consider two custom eight-bit commands.
Command
Binary
Required response
0xD0
11010000
0x55
0xD1
11010001
0xAA
Notice that the first seven bits are identical.
A conventional firmware-based architecture might wait for the complete command before accessing memory and executing response instructions.
EdgeCommit prepares both possible responses after receiving the first seven bits.
When the final bit arrives, a multiplexer selects the correct response.

The final decision path can potentially become a simple multiplexer followed by an output register.
Target latency
At a 60 MHz core clock,
Architecture
Illustrative decision cycles
Latency
Sequential firmware
6
100 ns
Optimized firmware
3
50 ns
EdgeCommit target
1
16.67 ns
These are design targets and illustrative baselines, pending RTL simulation and synthesis. Input synchronization, physical propagation delays and legal protocol output edges contribute additional latency.
Early serial-memory fetching is already established in patents and OpenTitan. �
Google Patents +2
The following innovations provide the more interesting research contribution.
# Innovation 2 — Programmable transactional FIFO
This is where your previous asynchronous FIFO experience becomes especially useful.
Maintain separate state for reading data temporarily and permanently consuming it.
Register
Function
committed_ptr
Permanent FIFO read pointer
speculative_ptr
Temporary read position
sample_count
Number of response bits actually sampled
commit_threshold
Programmable consumption threshold
frame_length
Current frame size
transaction_valid
Indicates a recognized transaction
commit_done
Prevents duplicate state updates
The emulator can fetch and transmit data while preserving the original FIFO contents.
When the transaction terminates, the loaded program decides whether to consume the sample.
A simplified decision equation is
For the selected demonstration profiles:
Profile
Frame length
Commit threshold
ADXL346
48 bits
8 bits*
BMI160
56 bits
56 bits
BMP388
32 bits
26 bits
*The ADXL346 threshold is a modeling choice consistent with the documented single-byte and full-sample transactions. Its arbitrary mid-byte interruption behavior is outside this demonstration.
The same hardware can implement all three profiles through configuration changes.
This resembles the distinction between speculative execution and architectural retirement in an out-of-order processor.
# Innovation 3 — Compiler-optimized local response storage
This directly addresses your original idea of reducing memory-access latency.
Suppose storing every possible response in dedicated registers requires excessive silicon area.
Instead, determine how many initial response bits must be locally available while slower memory fetches the remaining data.
Define:
� — Worst-case memory response latency in core cycles.
� — Available cycles before the first response bit is required.
� — Core cycles between successive response bits.
� — Total response length.
The minimum locally stored prefix under a single bounded fetch is
Example
Assume:
Core frequency of 60 MHz
SPI frequency of 5 MHz
Memory latency of 18 cycles
First internal deadline of 4 cycles
Response spacing of 12 cycles
Then,
Only the first two response bits need to be locally prepared under these assumptions.
Response bit
Deadline
Data source
First
Cycle 4
Local register
Second
Cycle 16
Local register
Third
Cycle 28
Memory
Fourth
Cycle 40
Memory
This calculation assumes the local prefix is ready and the remainder becomes available together without additional stalls.
Your compiler could automatically calculate the required local storage for each protocol and reject configurations that cannot meet their deadlines.
This is the part I would develop into a potential research paper, particularly when combined with programmable transaction semantics and formal verification.
5. Proposed instruction set architecture
You don't need a complete RISC-V processor for this competition.
I would start with a custom 16-bit instruction set.
Instruction
Operation
WAIT
Wait for a programmable pin event
SAMPLE
Capture input data
DRIVE
Drive or release an output pin
SHIFT_IN
Receive serial bits
SHIFT_OUT
Transmit serial bits
MATCH
Match an incoming command pattern
PREPARE
Prepare candidate responses
SELECT
Select the resolved response
PEEK
Read data without consuming it
ARM_COMMIT
Configure a state-update condition
COMMIT
Permanently update device state
ROLLBACK
Discard temporary progress
DELAY
Wait for a specified cycle count
LOOP
Repeat operations
JUMP
Conditional or unconditional branch
HALT
Stop execution safely
An example of the proposed assembly syntax could look like this.
WAIT         CS_LOW
SHIFT_IN     CMD, 8
MATCH        CMD, 0x94
PEEK         FIFO0
ARM_COMMIT   26
SHIFT_OUT    DUMMY, 8
SHIFT_OUT    DATA, 32
COMMIT
JUMP         START
The commit controller must independently detect transaction termination, including an interruption during SHIFT_OUT. An ordinary sequential instruction alone would miss that case.
    
