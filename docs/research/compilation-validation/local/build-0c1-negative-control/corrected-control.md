## Corrected implementation counterpart

The registered nested-timeout regression is captured by
`capture_corrected_control.py`. Its fixture adapter observes the new lifecycle
pipe rather than patching the old `Popen.wait()`, while checking the same failure
condition: an active nested worker must not survive its outer attempt's timeout.

```sh
python3 -B docs/research/compilation-validation/local/build-0c1-negative-control/capture_corrected_control.py \
  --repository . --output /absolute/new/path/corrected-control.json
```

Use a new output path. The driver runs the original test and cleanups, retains
the full outer attempt, readiness and retirement observations, and binds source
endpoints. [The final corrected result](corrected-control-final.json) passes at
`49a46b2a25497f4a40cf44a4d8ae370282726186`: the worker shares its root group,
the expected timeout is retained, and root and fixture cleanup are confirmed.
[The earlier corrected result](corrected-control-source-501d5a2.json) remains
separately bound to `501d5a2c2afadaebdf7d07462b89d8aa1bf36b30`.
These are correctness controls, not performance measurements or native
qualification. The old failing result remains unchanged.

The [main-merge observation](corrected-control-main-merge.json) remains separately bound to `cbfaa72cd428bd5645e0c64881d89667f1241a38`, before the shutdown guard follow-up.
