// One arbitrary clock edge per Yosys SAT step. Depth, limit and threshold are
// configuration constants. All command and sample events are unconstrained.
module policy(input clk, clear, selected, matched, sample);
  (* anyconst *) reg [5:0] limit, threshold;
  (* anyconst *) reg [1:0] depth;
  wire [1:0] head;
  wire [5:0] count;
  wire empty, taken;
  retire dut(.*);
  reg started = 0;
  reg previous_selection = 0;
  reg [1:0] last_head = 0;
  reg [5:0] last_count = 0;
  reg consumed = 0;
  reg cleared = 0;
  reg last_sample = 0;
  reg active = 0;
  reg last_take = 0;
  always @(posedge clk) begin
    started <= 1;
    previous_selection <= selected && !clear;
    last_head <= head;
    last_count <= count;
    cleared <= clear;
    active <= selected;
    last_sample <= selected && sample && matched && head < depth;
    last_take <= taken;
    consumed <= previous_selection && !selected && matched && head < depth &&
                threshold > 0 && threshold <= limit && count >= threshold;
  end
  always @* begin
    if (!started) assume(clear);
    assume(depth <= 2);
    assume(limit <= 56);
    if (started) begin
      assert(head <= depth);
      assert(count <= limit);
      assert(empty == (head == depth));
      if (cleared) begin
        assert(!taken && head == 0 && count == 0);
      end else begin
        assert(taken == consumed);
        assert(head == last_head + {1'b0, consumed});
        assert(!(taken && last_take));
        if (!active) assert(count == 0);
        else if (last_sample && last_count < limit) assert(count == last_count + 1);
        else assert(count == last_count);
      end
    end
  end
endmodule
