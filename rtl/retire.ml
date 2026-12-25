(* One queue decision per CS interval. A launch, memory grant or speculative
   command match can never advance the queue. This block is also emitted as
   a separate top for the formal harness, using exactly the same equations. *)
open Hardcaml
open Signal

let create ~clk ~clear ~selected ~matched ~sample ~limit ~threshold ~depth =
  let spec = Reg_spec.create ~clock:clk ~clear () in
  let txn = Reg_spec.create ~clock:clk ~clear:(clear |: ~:selected) () in
  let take = wire 1 in
  let head = reg_fb spec ~width:2 ~enable:take ~f:(fun h -> h +:. 1) in
  let empty = head >=: depth in
  let count = reg_fb txn ~width:6 ~f:(fun n ->
      mux2 (sample &: matched &: ~:empty &: (n <: limit)) (n +:. 1) n) in
  let ended = reg spec selected &: ~:selected in
  let allowed = (threshold <>:. 0) &: (threshold <=: limit) in
  assign take (ended &: ~:clear &: matched &: ~:empty &: allowed &: (count >=: threshold));
  head, empty, count, reg spec take

let circuit () =
  let head, empty, count, taken = create
      ~clk:(input "clk" 1) ~clear:(input "clear" 1)
      ~selected:(input "selected" 1) ~matched:(input "matched" 1)
      ~sample:(input "sample" 1) ~limit:(input "limit" 6)
      ~threshold:(input "threshold" 6) ~depth:(input "depth" 2) in
  Circuit.create_exn ~name:"retire"
    [output "head" head; output "empty" empty; output "count" count; output "taken" taken]
