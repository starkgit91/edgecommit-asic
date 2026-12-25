(* 32 words of protocol-independent pin microcode. All state changes, including
   pin direction changes, are synchronous to clk. The top level synchronizes
   inputs, masks reserved pins and enforces the open-drain configuration. *)
open Hardcaml
open Signal

let create ~clk ~reset ~run ~we ~addr ~word ~pins =
  let store = Reg_spec.create ~clock:clk () in
  let spec = Reg_spec.create ~clock:clk ~clear:(reset |: ~:run) () in
  let pc = wire 5 in
  (* The host must load the program after power-up. Keep these registers off
     the reset tree, and physically block writes when the engine is running. *)
  let insn =
    mux_init pc 32 ~f:(fun i ->
        reg store ~enable:(we &: ~:run &: ~:reset &: (addr ==:. i)) word)
  in
  let op n = select insn 15 12 ==:. n in
  let imm = select insn 7 0 in
  let target = select insn 4 0 in
  let pin = mux (select insn 8 5) (bits_lsb pins) in
  let matches = pin ==: bit insn 9 in
  let little = bit insn 8 in
  let tx =
    reg_fb spec ~width:8 ~enable:(op 3 |: op 10) ~f:(fun x ->
        let shift = mux2 little (gnd @: msbs x) (lsbs x @: gnd) in
        mux2 (op 3) imm shift)
  in
  let rx =
    reg_fb spec ~width:8 ~enable:(op 9) ~f:(fun x ->
        mux2 (bit insn 9) (pin @: msbs x) (lsbs x @: pin))
  in
  let count =
    reg_fb spec ~width:8 ~enable:(op 4 |: op 6) ~f:(fun x ->
        mux2 (op 4) imm (x -:. 1))
  in
  (* DELAY counts its own issue cycle. The immediate is cycles minus one. *)
  let elapsed =
    reg_fb spec ~width:12 ~f:(fun x ->
        mux2 (op 5 &: (x <>: select insn 11 0)) (x +:. 1) (zero 12))
  in
  let stall =
    op 0 |: (op 8 &: ~:matches) |: (op 5 &: (elapsed <>: select insn 11 0))
  in
  let jump =
    op 7 |: (op 6 &: (count <>:. 1)) |: (op 11 &: (rx <>: tx))
    |: (op 13 &: matches)
  in
  assign pc (reg spec (mux2 stall pc (mux2 jump target (pc +:. 1))));
  let shift_bit = mux2 little (lsb tx) (msb tx) in
  let update_masked x b = (x &: ~:imm) |: (repeat b 8 &: imm) in
  let pins_reg ~direction =
    let direct = op (if direction then 2 else 1) in
    let toggle = op 15 &: (bit insn 8 ==: of_bool direction) in
    let send = op 10 &: (bit insn 9 ==: of_bool direction) in
    let value = if direction then ~:shift_bit else shift_bit in
    reg_fb spec ~width:8 ~enable:(direct |: toggle |: send) ~f:(fun x ->
        mux2 direct imm (mux2 toggle (x ^: imm) (update_masked x value)))
  in
  let mailbox = reg spec ~enable:(op 12 |: op 14) (mux2 (op 12) rx imm) in
  (pins_reg ~direction:false, pins_reg ~direction:true, mailbox, reg spec (op 0))
