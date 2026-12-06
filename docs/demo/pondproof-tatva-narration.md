# PondProof narrated demo — voiceover transcript

**Runtime:** 2:12 · **Format:** 1920×1080, 16:9, H.264/AAC · **Narration:** English (Piper en_GB-alba-medium)

All interface values, pond fixtures, sensor conditions, controller outputs and equipment availability shown in this video are simulated. No physical probe, relay, motor or aerator is connected.

## Chapters

### 00:01 — Introduction
PondProof makes aquaculture oxygen-risk events observable, explainable, and reviewable. This is a software simulation. No physical probe or aerator is connected.

### 00:12 — Fleet overview
Five fictional ponds appear in one fleet view. Each card shows dissolved oxygen, risk status, and a simulated command, helping operators prioritize attention.

### 00:23 — Selected pond
Select pond P zero one. The oxygen trend, threshold band, water-quality context, controller trace, and ESP thirty-two digital twin connect input to decision.

### 00:34 — Low oxygen
Trigger low oxygen. The synthetic reading falls to three point two milligrams per litre. Below the illustrative four point zero threshold, the controller requests aeration ON. This is a simulated command, not motor feedback.

### 00:48 — Hysteresis
At the four point zero boundary, hysteresis holds the previous command. The OFF rule applies only after recovery above five point two. This avoids rapid switching around a threshold.

### 01:00 — Sensor fault
Inject a sensor fault. The reading becomes invalid, the fault is visible, and the previous simulated command is held. Invalid data is never treated as a trustworthy measurement.

### 01:17 — Stale telemetry and aerator failure
A plausible reading can still be stale. Samples older than one hundred and eighty seconds fail freshness validation. Aerator failure also separates an ON command from equipment availability and oxygen transfer.

### 01:33 — Recovery
Clear injected faults and restore synthetic sensing. At six point zero milligrams per litre, the high-oxygen recovery preset evaluates the configured OFF command.

### 01:45 — Evidence export
Export the incident evidence. The JSON includes provenance, thresholds, validation flags, decision reasoning, samples, event trace, and an unsigned SHA two hundred and fifty-six checksum. It is not a digital signature.

### 02:00 — Closing
This prototype demonstrates software workflows, not field performance. Sensor calibration, equipment feedback, biological outcomes, and supervised hatchery trials remain to be validated.

## Transition narration

Next, we test data freshness and distinguish a controller request from equipment response.

Now verify recovery and preserve the incident record.
