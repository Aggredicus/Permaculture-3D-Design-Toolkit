# Release workflow

Use one item per ID from [features.json](../features.json). Keep [STATUS.md](../STATUS.md) next to the code. A release candidate includes the Git revision, input provenance, test report and reviewer decision.

1. Run `python3 plan.py` for the dependency order. Score eligible items as (1 + number of immediate dependents made ready) divided by context cost. Cost 1 is a function, 2 a module, 3 work across runtimes. These are estimates. Security and data-loss bugs preempt scoring.
2. Keep one item active. Open only its row, test and immediate interfaces. Reuse fixtures. Run the smallest failing check with `python3 -m unittest discover -s tests -p test_cloud.py -k F04 -f`, changing the filename and ID. Keep the relevant assertion and inputs in context.
3. Commit one behavior with its test under the matching ID. Run the full suite before pushing. Update the evidence row with input type, build, result and remaining uncertainty. Preserve individual commits.
4. Promote only after independent comparison on target hardware and security review. Reopen any feature that fails its stated gate. Store sensitive evidence outside the repository.

The first pass grouped point-cloud and terrain routines before media tools to reuse fixtures and minimize switches between geometry, GPU and browser context. Service controls preceded the browser to avoid an unauthenticated workspace. Run all tests locally.

## Next validation batches

| Order | Work and prerequisite | Release evidence |
|---|---|---|
| 1 | F30–32 and hosting, before pilot data | Repeat install, backup and restore. Verify quotas, concurrent isolation, resource limits and desktop and mobile browser behavior. |
| 2 | F04–07, F01–03 and F14–15, after private intake | Collect one consented site with separate fit and check points, camera settings, reference frame, dates and instrument precision. Run a small selection first. |
| 3 | F08–13 and F33–35, after camera and point checks | Independently decode files, compare surface cells and check coordinates. Test GPU memory, interrupted jobs and held-out views. |
| 4 | F16–23, after elevation checks | Compare with an independent GIS, surveyed profiles and observed flow paths. Check volumes at multiple grid sizes and around voids. |
| 5 | F24–29, after measurement and geometry checks | Compare a real planting and pipe list, measure print scale and run the walkthrough on a phone. |
| 6 | Paid pilot, after prior reviews | Close SECURITY.md gates. Reconcile metering against a separate clock. Obtain operator approval for prices, billing rules, retention and refunds. |

Choose tolerances before testing based on intended use and instrument precision. Record horizontal and vertical RMSE, bias, 95th percentile absolute residuals, worst point, rejected controls and spatial coverage. Keep fit points separate from checkpoints. Compare runtime, peak RAM/VRAM and failure cost on the same inputs.
