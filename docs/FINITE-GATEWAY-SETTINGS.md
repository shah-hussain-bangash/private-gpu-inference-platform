# Finite gateway admission settings

Source review of main `a6f175441ddb88dfa6e347464268d6a886499188` and draft PR #19 at `1777c664f6f3a793294f0334b1aef238f66d8d84` found that `create_app` rejected only concurrency below one and timeout at or below zero. Those comparisons accept positive infinity, NaN and fractional concurrency. An infinite timeout removes the intended async deadline; infinite concurrency defeats the active-count admission comparison. A fractional value gives a different capacity from an integer configuration. This is an operator-configuration defect, not a demonstrated unauthenticated request attack.

The gateway factory now requires a positive built-in integer concurrency and a finite positive built-in integer/float timeout. Booleans, strings, missing values, nonfinite numbers and integer timeouts that cannot convert to a finite float fail with ValueError during factory construction. Valid integer timeouts and fractional seconds remain supported. No new numeric ceiling, queue, retry, timeout increase, model setting or release criterion is introduced.

Four regression methods cover invalid settings, accepted integer/fractional settings and actual in-process timeout/source closure/slot reuse. The deadline test uses a cooperative synthetic backend and HTTPX ASGI transport: the first call must return 504, close its source and clear active capacity; a following request must succeed. Its five-second outer guard bounds the test, not a measured production SLO.

Reproduce on an authorized checkout:

```sh
python -m unittest discover -s tests -p test_gateway_settings.py -v
python -m unittest discover -s tests -p test_gateway.py -v
```

The invalid parent settings are established by source inspection; a parent runtime reproduction has not run. Candidate tests, configured lint/type checks and broader software verification require same-revision CI before a passing result can be claimed. Local verification is unavailable. No GPU/model/WSL process, private source, existing service or local setting was accessed or changed.

Finite configuration does not make cancellation-suppressing code, cleanup, native operations or storage preemptible. Existing cooperative-cleanup and shared-lease limitations remain; see [architecture](ARCHITECTURE.md). The [separate PR #19 continuous-traffic failure](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/1777c664f6f3a793294f0334b1aef238f66d8d84/docs/PROMOTION-ROUTE-FAILURE-CAPTURE.md) remains blocked and causally unresolved. This change does not establish NAWA pilot, bilingual quality, GPU or private-staging acceptance. Independent review remains 0/30 and final held-out inference paused.
