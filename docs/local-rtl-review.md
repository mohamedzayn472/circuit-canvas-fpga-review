# FPGA Build Review on a local workstation

Double-click `Open_Dashboard.bat` in the Windows project directory. The launcher opens the local **Compare** page and selects **Build from RTL**. If another app uses port 3000, follow the address printed by the launcher.

## Analyze a single design

1. Choose **Analyze one design**. Paste Verilog or SystemVerilog, select related files together or load a source folder. Removing a selected file only excludes it from the editor. Original files stay unchanged.
2. Leave **Top module** empty for automatic hierarchy resolution. For a library of independent designs, enter the intended top explicitly. Exclude testbenches, simulation models and generated outputs. Review the selected file list before running.
3. Set the default frequency in MHz. Leave the clock field empty to target all observed clocks at that frequency. To require specific domains, enter e.g. `clk=100, bus_clk=50`. A lone port such as `clk` uses the default. A mismatch between requested and observed clocks produces incomplete evidence.
4. Choose the ECP5 size. All three targets use the CABGA381 package and speed grade 6. The default mode auto-places top-level I/O. For an internal bus or module with more ports than the package supports, choose **Elaboration and routing → Internal block**. This skips physical I/O. The result cannot establish that the whole design fits the board.
5. Optional settings include integer defines (e.g. `FAST=1`), integer top parameters (e.g. `WIDTH=16, DEPTH=512`) and resource limits. A zero cap forbids use of that resource. A blank cap leaves the device capacity as the only limit.
6. Select **Analyze design**. Check the detected top, frontend, placement status, utilization, timing and critical paths. Download the analysis JSON and evidence ZIP before editing. Single-design results have no baseline and are not saved as comparison reports.

## Compare two revisions

Choose **Compare revisions**. Load both snapshots or copy the baseline to the candidate and edit the candidate. Integer parameters may differ between the two sides. Use the same device, frontend and clock policy. Different top names or different frontend choices are flagged as incomparable.

For a quick controlled example, select **Load 8 → 16-bit counter**, then **Build and compare**. Expect 8 versus 16 flip-flops. Set the flip-flop cap to 12 to trigger a budget failure. A cap of 16 permits the candidate. Changing inputs clears the previous verdict.

Download the evidence ZIP to retain policy, generated timing constraints, build metadata, Yosys statistics, nextpnr reports and review output. Comparisons include JSON, Markdown and offline HTML. The ZIP excludes source files, netlists and logs. Reports can contain internal signal and file names, so treat them as project data. Archives above 8 MiB compressed are omitted. The local server removes normal request scratch files after the run. Reloading loses unsaved editor contents.

**Existing reports** accepts comparison JSON and local directories. The browser keeps up to 20 comparison reports subject to storage capacity. For physical pin constraints or specialized clock policies, use the existing CLI with the board LPF and compare the resulting build directories.

## What the results establish

- **PASS** covers the measured requirements only. A purely combinational resource check does not evaluate delay. The timing target is applied to detected routed clock domains. Logic without measurable register-to-register paths may return INCOMPLETE.
- **FAIL** means at least one requirement failed. Check for additional missing evidence.
- **INCOMPLETE** means the tools could not establish a complete review. Failed routing can still yield a useful Yosys primitive breakdown. Synthesis counts do not substitute for routed utilization.
- The flow uses a single placement seed. It does not verify behavior, equivalence, clock-domain crossings, hold closure or the physical board. No bitstream is programmed. Source snapshots have no authenticated Git commit.

## Supported inputs and limits

Use trusted RTL only. Yosys, its Slang plugin and nextpnr run as local processes, without a security sandbox. Each side accepts up to 256 files and 8 MiB of UTF-8 text. The combined JSON request limit is 24 MiB. Inputs can include `.v`, `.sv`, `.vh`, `.svh`, `.inc` and text images for literal $readmemh or $readmemb calls. Folder loading accepts .mem, .hex, .mif and .dat images. Select .txt or .bin text images manually along with your other files. Binary and proprietary memory formats are unsupported. Use project-relative references. No external filesystem search is performed by the dependency resolver.

The automatic frontend tries Slang first for SystemVerilog and native Yosys first for Verilog. Select a frontend explicitly to reproduce a particular flow. Packages are compiled before other units. Prefer simple identifiers, literal includes and unique paths. Escape-heavy identifiers, macro-computed file paths, arbitrary file lists, vendor IP, encrypted cores, VHDL, simulation-only constructs and unsupported SystemVerilog features may need manual conversion or additional tools.

## Local prerequisites

Use installed Node dependencies, Python with PyYAML and OSS CAD Suite providing Yosys, the optional Slang plugin and nextpnr-ecp5. Overrides include `AICHD_PYTHON_BIN`, `AICHD_YOSYS_BIN` and `AICHD_NEXTPNR_ECP5_BIN`. Source builds are disabled in public mode. No prediction model is involved in the FPGA verdict.

To run synthetic acceptance checks from the repository root with the dashboard running, substitute the launcher port if needed.

```powershell
node dashboard/e2e/local-review.mjs 3000
.\.venv\portable\python.exe -m pytest -q rtl_gate_estimator/tests/test_project_sources.py rtl_gate_estimator/tests/test_local_review.py
```
