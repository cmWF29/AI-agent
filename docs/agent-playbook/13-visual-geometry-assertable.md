---
version: "1.0.0"
changelog:
  - "2026-12-12 v1.0.0. First release. Made placement, size ranges, appearance, hit areas and overflow testable. Rejected vague answers such as “adaptive” and “follow the mockup.”"
last-verified: "2026-12-12. The first edition covered the rule, rationale, steps and counterexamples. A script checked all three fields and found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 13 Make visual geometry testable

## Rule

Write every visual, layout and hit-area requirement as a **measurable assertion**. Cover placement, size ranges, appearance, hit areas and overflow. Specify enough about viewport, font size and content length to measure the expected result.

## Why

“Adaptive,” “follow the mockup” and “responsive” give no inputs, thresholds or failure conditions. Nearly any implementation can claim success. A user can miss a target, lose content to overflow or find a narrow screen unusable. Expressing those outcomes as geometry lets frontend tests detect regressions without relying on repeated visual comparisons of screenshots.

## How to use it

Include all five parts in each visual requirement. See `Q.ui.geom.*` in the [question bank](../demand-question-bank.yaml).

1. **Placement.** Name the container, grid slot or layer and the positioning reference, such as the top bar, content area, overlay or fixed footer. Describe stacking and occlusion.
2. **Size ranges.** Give the viewport breakpoints and the width, height, spacing and font size for each range. Use exact values or intervals with units such as `px`, `rem`, `%` or `vw`.
3. **Appearance.** Specify alignment, wrapping, clipping, ellipses, scrolling, scaling and visibility. Describe changes in default, hover, disabled, loading and error states.
4. **Hit area.** Give the minimum clickable size, active bounds, gap to adjacent controls, stacking and possible obstruction. Give a separate minimum touch target.
5. **Overflow.** Define the response to long text, wide content, narrow screens and enlarged fonts. Choose truncation with full text on hover, wrapping, internal scrolling or reflow. Prohibit overflow beyond the viewport and obstruction of primary actions. Allow horizontal scrollbars only by explicit agreement.

Use the same assertion form each time. **Given** a viewport width, font size, content length and client type, **when** a state renders, **then** an element's measured geometry must equal a value or fall within a range. Use `getBoundingClientRect`, computed styles or hit-test results. **Otherwise**, fail and report the actual value.

### Prompt

```
Write testable assertions for placement, size ranges with units and breakpoints, appearance, hit areas and overflow.
- Give each dimension a value or range. Reject “adaptive,” “appropriate spacing” and “follow the mockup.”
- For a fixed viewport and content length, specify inputs → expected geometry → failure condition.
- Make every hit area testable. Define overflow behavior for long content, narrow screens and enlarged fonts.
- Replace “same on both clients” with a shared assertion. Record only differences as described in pattern 14.
```

## Counterexamples

- **“The component width adapts.”** Relative to which container? Give minimum and maximum widths. Specify whether long content wraps, clips or breaks the container. Return the requirement for all five parts if thresholds and failure conditions are missing.
- **“Follow the mockup.”** A reviewer needs citable terms without opening an external image. Extract key values and ranges or identify the authoritative, accessible design tokens and give their values.
- **“Make it responsive across clients.”** Supply breakpoints, layout and dimensions per range, then separate the shared baseline from [client differences](14-platform-is-dimension-not-cartesian-product.md).
- **“Make the button easier to tap.”** A test needs active bounds and spacing to catch accidental taps. Write “The primary action has a hit area of at least N×N px and a gap of at least N px to adjacent targets.”
- **“Truncate long text gracefully.”** Write “After N lines, truncate with an ellipsis. Show the full text on hover or tap. Below N px, wrap text without horizontal overflow.”

Could another implementer derive the same automated assertion from this sentence? If the answer is no, rewrite it.
