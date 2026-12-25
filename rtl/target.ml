(* SPI adapter and streaming lookup. All logic runs on clk. Both SPI edges
   are detected after the same two input registers as MOSI and CS_n. *)
open Hardcaml
open Signal

let create ~clk ~clear ~ui ~cfg ~sram_data =
  let flag i = bit (cfg 0) i in
  let cpha, cpol, window = flag 1, flag 2, flag 6 in
  let late = flag 7 in
  let split = flag 3 &: ~:late in
  let selected = ~:(bit ui 2) &: ~:clear in
  let spec = Reg_spec.create ~clock:clk ~clear () in
  let txn = Reg_spec.create ~clock:clk ~clear:(~:selected) () in
  let sck = bit ui 1 in
  let transition = selected &: (sck ^: reg spec sck) in
  let sense = sck ^: cpol ^: cpha in
  let sample = transition &: sense and launch = transition &: ~:sense in
  let width = mux2 window (of_int ~width:6 32) (of_int ~width:6 8) in
  let seen = reg_fb txn ~width:6 ~f:(fun n ->
      mux2 (sample &: (n <: width)) (n +:. 1) n) in
  let ready = seen ==: width in
  let input_bit = lsb ui in
  let shift = reg_fb txn ~width:8 ~enable:(sample &: ~:ready)
      ~f:(fun s -> lsbs s @: input_bit) in
  let next_byte = lsbs shift @: input_bit in
  let last = sample &: (seen ==: (width -:. 1)) in
  let last_command = reg spec ~enable:last next_byte in
  let bad_window = reg_fb txn ~width:1 ~f:(fun bad ->
      bad |: (sample &: window &:
        (((seen ==:. 7) &: (next_byte <>:. 3))
         |: ((seen >=:. 8) &: (seen <:. 24) &: input_bit)))) in
  (* Before the final bit, match the seven-bit prefix against both
     possible command suffixes. The winner is selected by MOSI alone. *)
  let match_candidate suffix =
    List.fold_left (fun result (i,a) ->
        result |: (bit (cfg 26) i &: ((select next_byte 6 0 @: suffix) ==: cfg a)))
      gnd [0,2; 1,22; 2,23; 3,24] in
  let prep = sample &: (seen ==:. 6) in
  let candidate b = reg txn ~enable:prep (match_candidate b) in
  let fifo = reg txn ~enable:last
      (~:window &: mux2 input_bit (candidate vdd) (candidate gnd)) in
  let dummy = reg_fb txn ~width:4 ~f:(fun d ->
      mux2 (sample &: ready &: fifo &: (d <: select (cfg 5) 3 0)) (d +:. 1) d) in
  let padding = fifo &: (dummy <: select (cfg 5) 3 0) in
  let limit = select (cfg 3) 5 0 in
  let head, empty, count, committed =
    Retire.create ~clk ~clear ~selected ~matched:fifo
      ~sample:(sample &: ready &: ~:padding) ~limit ~threshold:(select (cfg 4) 5 0)
      ~depth:(select (cfg 6) 1 0) in
  let frame base = concat_msb (List.init 7 (fun i -> cfg (base+i))) in
  let peek = mux2 (lsb head) (frame 15) (frame 8) in
  let payload = reg_fb txn ~width:56 ~f:(fun bits ->
      mux2 last peek (mux2 (sample &: ready &: fifo &: ~:padding)
                           (lsbs bits @: gnd) bits)) in
  let good = ready &: ~:bad_window &: (~:fifo |: (~:empty &: (limit <=:. 56))) in
  (* Request at the first edge where the row address is fully known.
     SRAM returns one cycle after acceptance. The tail can issue on return
     of the head. Pending grants are killed even on a one-tick CS gap. *)
  let prefix_bits = mux2 late (zero 6) (mux2 split (of_int ~width:6 2) (one 6)) in
  let issue = sample &: (seen ==: (width -: prefix_bits -:. 1)) &: ~:bad_window in
  let row = reg txn ~enable:issue
      (mux2 split (gnd @: select next_byte 5 0)
          (mux2 late (select next_byte 7 1) (select next_byte 6 0))) in
  let slot = reg_fb spec ~width:6 ~f:(fun k ->
      mux2 (k ==: select (cfg 1) 5 0) (zero 6) (k +:. 1)) in
  let accept = selected &: ((slot ==:. 0) |: flag 5) in
  let req_a = reg_fb txn ~width:1 ~f:(fun q -> issue |: (q &: ~:accept)) in
  let grant_a = req_a &: accept in
  let req_b = reg_fb txn ~width:1 ~f:(fun q -> (grant_a &: split) |: (q &: ~:accept)) in
  let grant_b = req_b &: accept in
  let grant = grant_a |: grant_b in
  let address = mux2 req_b (vdd @: select row 5 0) row in
  let fetch granted =
    let returning = reg txn granted in
    let valid = reg_fb txn ~width:1 ~f:(fun v -> v |: returning) in
    valid, reg txn ~enable:returning sram_data in
  let valid_a, a = fetch grant_a and valid_b, b = fetch grant_b in
  let lane w = mux_init (select shift 1 0) 4 ~f:(fun i -> select w (4*i+3) (4*i)) in
  let pair = mux2 (lsb shift) (select a 15 8) (select a 7 0) in
  let reply = mux2 split (lane a @: lane b) pair in
  let index = reg_fb txn ~width:4 ~f:(fun n ->
      mux2 (sample &: ready &: (n <:. 8)) (n +:. 1) n) in
  let available = valid_a &: (~:split |: (index <:. 4) |: valid_b) in
  let body = mux (select index 2 0) (bits_msb reply) in
  let in_frame = mux2 fifo (padding |: (count <: limit)) (index <:. 8) in
  let miss = launch &: good &: in_frame &: ~:fifo &: ~:available in
  let underrun = reg_fb spec ~width:1 ~f:(fun old -> old |: miss) in
  let aborted = reg_fb txn ~width:1 ~f:(fun old -> old |: miss) in
  let drive = good &: in_frame &: ~:aborted &: (fifo |: available) in
  let oe = reg txn ~enable:launch drive &: selected in
  let miso = reg txn ~enable:launch
      (drive &: mux2 fifo (~:padding &: msb payload) body) in
  let status = concat_msb [underrun; head; empty; committed; oe; good; selected] in
  grant, address, miso, oe, status, last_command
