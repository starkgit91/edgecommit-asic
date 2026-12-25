/*
 * Copyright (c) 2026 Tiny Tapeout B.V.
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

// Adapted from Tiny Tapeout's SRAM declaration for FPGA synthesis only.
// The ASIC ties A_BM high, A_DLY high and all BIST ports low.
module RM_IHPSG13_1P_256x16_c2_bm_bist (
    input  wire        A_CLK,
    input  wire        A_MEN,
    input  wire        A_WEN,
    input  wire        A_REN,
    input  wire [7:0]  A_ADDR,
    input  wire [15:0] A_DIN,
    input  wire        A_DLY,
    output wire [15:0] A_DOUT,
    input  wire [15:0] A_BM,
    input  wire        A_BIST_CLK,
    input  wire        A_BIST_EN,
    input  wire        A_BIST_MEN,
    input  wire        A_BIST_WEN,
    input  wire        A_BIST_REN,
    input  wire [7:0]  A_BIST_ADDR,
    input  wire [15:0] A_BIST_DIN,
    input  wire [15:0] A_BIST_BM
);

  reg [15:0] ram [0:255];
  reg [15:0] q;
  always @(posedge A_CLK) begin
    if (A_MEN && A_WEN) ram[A_ADDR] <= A_DIN;
    if (A_MEN && A_REN) q <= ram[A_ADDR];
  end
  assign A_DOUT = q;
endmodule
