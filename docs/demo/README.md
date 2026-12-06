# PondProof narrated product demo

## Deliverables

- `PondProof_TATVA_Narrated_Demo.mp4` — 2:12, 1920×1080, 16:9, H.264/AAC, English narration and burned-in captions.
- `pondproof-tatva-voiceover.wav` — standalone narration.
- `pondproof-tatva-narration.srt` and `pondproof-tatva-narration.md` — captions and transcript.
- `PondProof_P03_Synthetic_Incident_Evidence.json` — exported simulator incident evidence.
- `pondproof-demo-validation.json` — browser-driven acceptance checks.
- `pondproof-demo-*.png` — actual simulator screenshots.

## Demonstrated scenarios

Five-pond fleet; P-01 detail and oxygen trend; low DO at 3.20 mg/L; hysteresis hold at 4.00 mg/L; sensor fault; stale telemetry; aerator unavailable; recovery and OFF request at 6.00 mg/L; incident JSON export and SHA-256 checksum.

## Evidence boundary

All pond fixtures, readings and equipment states are synthetic. Commands are not physical equipment feedback. The checksum is unsigned and is not a digital signature or proof of origin. No physical probe, relay, motor or aerator is connected. This demo does not establish calibration, field efficacy, energy savings or production readiness.

## Caption styling

Narrated videos use a compact 16-point caption preset, centered at the bottom with a subtle translucent dark backing. Captions are timed to spoken segments only; silent simulator footage is left unobstructed. This preset is the default for future narrated renders built with `build_narrated_demo.py`.
