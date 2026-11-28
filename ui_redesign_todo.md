# Glass Observatory Production Redesign

- [x] Audit the existing dashboard structure, styling, and production routes before modifying the interface.
- [x] Build the approved Glass Observatory visual system as a cohesive site-wide dashboard theme.
- [x] Preserve the live `/api/predict` request contract, validation states, and accessible navigation.
- [x] Validate the redesigned dashboard with lint, build, API smoke tests, and responsive visual checks.
- [x] Commit and push the verified frontend redesign to trigger the live Render deployment.

## Corrected Glass Observatory rebuild

- [x] Revert the published reskin so the stable dashboard is restored while the new application is built.
- [x] Recreate the approved Glass Observatory structure with a new navigation model, Observatory command surface, and interactive instrument panels.
- [x] Connect the new estimation workspace to the existing `/api/predict` endpoint and present live evidence instead of preview-only mock data.
- [x] Add practical production features including code persistence, source-file import, results history, and accessible motion controls.
- [x] Verify, publish, and confirm the rebuilt dashboard on the public Render URL.

## Premium Glass Observatory refinement

- [x] Preserve the approved Observatory structure while translating the supplied dark-luxe, glass-surface, typography, and motion requirements.
- [x] Add polished ambient depth, animated navigation indicators, premium card states, and responsive mobile navigation.
- [x] Add live number transitions, refined chart motion, and high-quality loading states to the primary data and inference instruments.
- [x] Revalidate the enhanced workbench with live inference and publish the refinement to Render.

## Watermelon-inspired full dashboard redesign

- [x] Analyze the supplied Watermelon reference and document adaptable visual, motion, navigation, and icon patterns.
- [x] Inventory every original AICHD dashboard route and working capability to prevent feature loss.
- [x] Replace the Observatory shell with a Watermelon-inspired dashboard structure while retaining AICHD data, terminology, and prediction behavior.
- [x] Rebuild every retained route and live inference surface in the new system, including responsive and accessible states.
- [ ] Verify all original features, publish the complete redesign, and confirm the public workflow end to end.

## Corrected Watermelon animation scope

- [x] Revert the uncommitted Watermelon-style shell and pages so the stable AICHD dashboard visual identity is retained.
- [x] Choose only applicable Watermelon-style animation patterns, such as card interaction, progressive disclosure, and result-state motion.
- [x] Integrate the selected motion components into the existing AICHD overview and prediction flow without changing its core information architecture.
- [x] Revalidate the original routes and publish the corrected animation-enhanced dashboard.

## Inference explanation and report restoration

- [x] Identify the explanation and report content that was available before the inference UI changes.
- [x] Restore a detailed real-data explanation view, including feature contribution, extracted structure, and result interpretation.
- [x] Restore a report view with a downloadable/shareable inference summary based on the current live result.
- [x] Verify the restored tabs, report output, and prediction API flow before publishing.

## Conditional RTL optimization and fluid-motion refinement

- [x] Define when a live inference result justifies an optimization suggestion and when it should be reported as already optimized.
- [x] Add a source-grounded corrected RTL panel that is shown only when a safe, meaningful rewrite is available.
- [x] Improve the Observatory entry sequence and in-context interaction motion while retaining accessibility and reduced-motion support.
- [x] Test successful, already-optimized, error, report-download, and responsive animation states before publishing.
- [x] Publish and verify the enhanced inference experience on the public Render deployment.

## Prediction robustness: BOM and synthesis fallback

- [x] Reproduce UTF-8 BOM handling and synthesis-error behavior through the local prediction endpoint.
- [x] Normalize BOM-prefixed Verilog before structural extraction and Yosys invocation.
- [x] Preserve the ML gate estimate and return synthesis diagnostics when optional synthesis fails.
- [x] Add regression coverage for BOM-prefixed, synthesis-invalid, and normal RTL sources.
- [x] Validate the local dashboard flow and publish the isolated robustness fix.

## Hosted Yosys synthesis evidence

- [x] Confirm the Render Docker base image supports package-managed Yosys installation.
- [x] Add Yosys to the production container without changing the ML prediction workflow.
- [x] Validate the built container detects Yosys and produces cell-count and logic-depth evidence.
- [x] Deploy the Yosys-enabled image and verify real public synthesis evidence from `/api/predict`.

## Synthesis metric parsing correction

- [x] Parse Yosys `Number of cells:` statistics so a successful synthesis cannot be reported as zero cells.
- [x] Add regression coverage for Yosys standard statistics output and validate a nonzero public combinational cell count.

## Full-adder inference check

- [x] Submit the provided canonical-SOP full-adder RTL to the hosted prediction endpoint.
- [x] Compare its model estimate, real Yosys evidence, and optimization assessment with the expected factored full-adder structure.
- [x] Report the exact dashboard result and any limitation of the current safe-rewrite detector.

## Generic supported-RTL optimization

- [ ] Inspect the existing rules, Yosys synthesis, and equivalence pathways for reusable generic optimization capabilities.
- [ ] Generate optimized structural Verilog from Yosys for arbitrary supported RTL and measure baseline versus candidate PPA.
- [ ] Offer corrected code only when formal equivalence passes and synthesis shows a measurable benefit.
- [ ] Show transparent fallback guidance for unsupported or non-improving designs without claiming they are optimized.
- [ ] Test combinational, sequential, parameterized, and unsupported RTL safety cases before publishing.
