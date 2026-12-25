.PHONY: generate check-generated model test synth formal
generate:
	mkdir -p src formal
	dune build rtl/emit.exe
	_build/default/rtl/emit.exe > src/project.v.new
	_build/default/rtl/emit.exe retire > formal/retire.v.new
	python3 scripts/normalize_mux.py src/project.v.new formal/retire.v.new
	mv src/project.v.new src/project.v
	mv formal/retire.v.new formal/retire.v
check-generated: generate
	git diff --exit-code -- src/project.v formal/retire.v
model:
	python3 test/reproduce.py
	python3 sw/edgecommit.py --selftest
	python3 sw/schedule.py | diff - reports/schedule.txt
	python3 test/pio_software.py
	python3 test/write_software.py
test:
	cd test && $(MAKE) && python3 -m cocotb_tools.check_results results.xml
	python3 scripts/validate_edges.py test/output/edges.json
synth:
	yosys -p 'read_verilog src/sram_bb.v src/project.v; synth -top tt_um_edgecommit; check -assert; stat'
formal:
	cd formal && yosys -s prove.ys && yosys -s pads.ys

.PHONY: fpga
fpga:
	mkdir -p build
	yosys -p 'read_verilog src/project.v fpga/ram.v; synth_ice40 -top tt_um_edgecommit -json build/edgecommit.json; stat'
