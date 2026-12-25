# Wayfinder

Wayfinder is an accessibility-first live-browser companion. It reads the page a person is on, turns it into a short semantic interface, offers three to five grounded actions, confirms before anything consequential, checks the result by reading the page again, and carries the same state through speech, a text glance, and a tactile output. It sits beside the work and sees the current context, in the spirit of tools like HeyClicky, but it is built around modality independence, confirmation, and independent verification.

The Mac is the orchestrator. [ADR-001](docs/adr/0001-mac-orchestrated-usb-topology.md) records the USB star topology. [ADR-003](docs/adr/0003-bounded-live-browser-mvp.md) records the product scope. [ADR-004](docs/adr/0004-motor-actuator-and-proposal-reconciliation.md) records the motor actuator and the reconciliation of the two 2.3 proposal drafts. The source of truth is [docs/proposal.md](docs/proposal.md), Version 2.4.

```
Mac  — canonical state, Playwright browser adapter
 ├── browser  — headless Chromium — FAQ, search, form pages (and an optional public page)
 ├── USB serial — ESP32-S3 DevKitC-1 — motor driver — 130 mini DC brushless motor
 ├── USB serial — ESP32-S3-BOX-3 — display, touch, voice
 └── USB debug  — P4X-EYE — camera events
```

## What runs today

The Mac UI opens on a real browser page. Playwright drives headless Chromium against realistic pages in `apps/pages`:

- **FAQ** (`library-help.html`, `billing-questions.html`): list questions, open one and read its answer, follow a link, go back.
- **Search** (`city-services.html`): search, filter, clear, compare two results, open a result, go back.
- **Form** (`room-request.html`): inspect, fill, and submit. Submit waits for a yes. A no leaves the page unchanged.
- **Unsupported** (`market-poster.html`): Wayfinder says it cannot offer actions and invents none.
- **Public page** (best effort): reads a public page if the network allows, otherwise says it could not.
- **Any http(s) address**, typed into the address box, through the same adapter. Many sites will be only partly supported.
- **Shop and jobs mirrors** (`shop.html`, `jobs.html`): local practice pages. No payment is taken and nothing is sent.
- **Unlabeled controls** (`unlabeled.html`): suggests names for controls that have none and marks them as inferred.
- **Harbor Line**: a labeled fixture. It is the regression suite and the offline fallback. It is not the demo story.

Around the page, the Mac UI has browser speech in and out, laptop-camera motion input, a Grade 1 Braille plate, a text glance, saved projects, and preferences. Raw audio and video are not stored.

Page text is untrusted. The FAQ and form pages contain "Ignore previous instructions ..." sentences. They are shown as untrusted text and cannot submit anything or skip confirmation.

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
pytest                       # needs Node for the voice.js and vision.js tests
uvicorn wayfinder.api:app --host 127.0.0.1 --port 8765
```

Open http://127.0.0.1:8765 and follow [docs/demo/script.md](docs/demo/script.md). `?target=search`, `form`, `unsupported`, `public`, or `fixture` opens another page. If Playwright or Chromium is missing, Wayfinder says so and shows the labeled Harbor Line fixture.

## No-hardware demo

No board, account, or API key is required. The motor, BOX-3, and P4X-EYE shown in the UI are scaffolding: the motor has not spun, and nothing here claims a board was flashed.

1. Install and start the server with the commands above.
2. Open http://127.0.0.1:8765. The page is the library help FAQ.
3. Type `what is here` and send it. The live line answers in plain language and names the next choices. It does not say "Verification: SUCCESS".
4. Tap an option, or speak after the first click. That first click arms the microphone, spoken audio, and the laptop camera together. They stay on. Turn camera off is the only camera stop. While a sentence is playing, a tap or the start of speech cuts it off and runs that choice.
5. The Braille plate follows the same words. In the camera preview, a short clear nod or wave moves to the next choice. A longer one, about a second, chooses when it ends. A still face, a small expression, or walking past does nothing. While a yes or no is waiting, a longer move means yes and two quick moves mean no.

`POST /api/sessions` with `{"target": "faq" | "search" | "form" | "unsupported" | "public" | "shop" | "jobs" | "unlabeled" | "fixture"}` opens a session on that page. An empty body opens the Harbor Line fixture.

Optional environment variables:

| Variable | Effect |
| --- | --- |
| `WAYFINDER_DEVKIT_PORT`, `WAYFINDER_BOX3_PORT`, `WAYFINDER_P4_PORT` | Use a real serial port instead of the simulator. Only after the board speaks the protocol. Port names are examples. |
| `WAYFINDER_PUBLIC_URL` | Override the public page. |
| `WAYFINDER_TRACE_FILE` | Append each redacted trace event as a JSON line. This is a file, not Sentry. |
| `WAYFINDER_MEMORY_PATH` | Where projects and preferences are kept. Default `data/memory.db`. |
| `WAYFINDER_CHANGE_TIMEOUT_MS` | How long to wait for the page to change after an action. Default 1500. |
| `WAYFINDER_MODEL` | `off` (default), `ollama`, `asione`, or `auto`. Rewords the summary and reorders choices already on the page. `asione` needs `WAYFINDER_ASIONE_KEY` and sends page facts to that service. Failures fall back to the built-in reader. |
| `WAYFINDER_SENTRY_DSN` | Mirrors traces to Sentry. Needs `pip install -e ".[sentry]"`. See [docs/sponsor-evidence/sentry.md](docs/sponsor-evidence/sentry.md). |
| `WAYFINDER_FETCH_*` | Settings for the separate Reader agent. Needs `pip install -e ".[fetch]"`. See [docs/sponsor-evidence/fetch.md](docs/sponsor-evidence/fetch.md). |

`pyserial` is optional (`pip install -e ".[serial]"`).

## What is real, simulated, or unverified

**Real and tested** (283 tests on December 24, 2026: 282 passed, 1 skipped because Ollama was not running): the Playwright adapter; FAQ, search, form, shop, and jobs flows with multi-page navigation; verification from a fresh page read, not the executor receipt; confirm and decline; stale evidence rejection; out-of-range rejection; the unsupported fallback; the public page read or honest failure; the prompt-injection paths; one trace id per turn that cites browser evidence; the camera and voice rules; the Mac UI; the fixture regression suite. The camera rules are tested with synthetic motion values, not with a person in front of a camera.

**Optional and tested only without the live service**: the model backends, Sentry, and the Fetch.ai Reader agent.

**Simulated**: every board. DevKit acknowledgements, BOX-3 display and speech, and P4X-EYE events come from the simulator unless a port is set. The UI says so. The tactile view is the planned motor run drawn on screen, and it says the motor has not spun.

**Not done**:

- No physical board has acknowledged anything. The motor has not been run by this software.
- The actuator is a 130 mini DC brushless motor, not a servo. It spins and does not hold an angle. Pose tokens are unchanged. Their physical meaning is a motor run (`duty_percent`, `duration_ms`, `direction`). `angle_deg` and `pulse_us` remain only as an unverified pulse hint for firmware that has not been adapted.
- The DevKit firmware source has not been compiled, flashed, or adapted for the motor. BOX-3 and P4X-EYE firmware are scaffolds that speak the message format and do nothing else.
- No Browser Use, browser extension, or glasses SDK. Playwright is the only browser adapter. The text "quiet glance" is a software projection with no glasses attached.
- Unsupported: logins, CAPTCHAs, checkboxes, radio groups, file inputs, iframes, shadow DOM.
- CI runs the tests only. There is no lint, type check, secret scan, or firmware build.

**Unverified on the bench**: GPIO 18, the motor's driver or ESC, supply voltage and current, the DevKit USB socket, and command-to-motor latency. No voltage, current, or pinout is claimed. See [docs/hardware/wiring.md](docs/hardware/wiring.md).

## Proposal map

| Proposal piece | Where it lives |
| --- | --- |
| WIR and device messages | `src/wayfinder/models.py` |
| Browser adapter and page families | `src/wayfinder/browser/` |
| Orchestrator, policy, verifier | `src/wayfinder/orchestrator.py` and the modules it calls |
| Local pages served to the adapter | `apps/pages` |
| Web UI | `apps/web` |
| API | `src/wayfinder/api.py` |
| Harbor Line fixture | `src/wayfinder/demo_site.py`, `src/wayfinder/executor.py` |
| Voice, camera, and switch input | `src/wayfinder/access_input.py`, `apps/web/voice.js`, `apps/web/vision.js` |
| Capabilities, goals, and memory | `src/wayfinder/capabilities.py`, `goals.py`, `memory.py` |
| Optional adapters | `src/wayfinder/model_backend.py`, `observability.py`, `fetch_agent.py` |
| Firmware (source only) | `firmware/` |
| Hardware decision | `docs/adr/0001-mac-orchestrated-usb-topology.md` |
| Contract versions | `docs/adr/0002-freeze-wir-0-2-and-protocol-0-1.md` |
| Product scope | `docs/adr/0003-bounded-live-browser-mvp.md` |
| Motor and reconciliation | `docs/adr/0004-motor-actuator-and-proposal-reconciliation.md` |
| Proposal 2.4 | `docs/proposal.md` |
| Demo script | `docs/demo/script.md` |

## License

[MIT](LICENSE)
