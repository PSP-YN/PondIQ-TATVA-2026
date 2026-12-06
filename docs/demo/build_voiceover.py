import json, subprocess, wave
from pathlib import Path
root=Path('/home/psp/projects/PondIQ-TATVA-2026/docs/demo/narration_work')
root.mkdir(parents=True,exist_ok=True)
model='/home/psp/.local/share/jarvis/voices/en_GB-alba-medium.onnx'
segments=[
("01_intro","PondProof makes aquaculture oxygen-risk events observable, explainable, and reviewable. This is a software simulation. No physical probe or aerator is connected."),
("02_fleet","Five fictional ponds appear in one fleet view. Each card shows dissolved oxygen, risk status, and a simulated command, helping operators prioritize attention."),
("03_selected_pond","Select pond P zero one. The oxygen trend, threshold band, water-quality context, controller trace, and ESP thirty-two digital twin connect input to decision."),
("04_low_oxygen","Trigger low oxygen. The synthetic reading falls to three point two milligrams per litre. Below the illustrative four point zero threshold, the controller requests aeration ON. This is a simulated command, not motor feedback."),
("05_hysteresis","At the four point zero boundary, hysteresis holds the previous command. The OFF rule applies only after recovery above five point two. This avoids rapid switching around a threshold."),
("06_sensor_fault","Inject a sensor fault. The reading becomes invalid, the fault is visible, and the previous simulated command is held. Invalid data is never treated as a trustworthy measurement."),
("07_stale_and_aerator","A plausible reading can still be stale. Samples older than one hundred and eighty seconds fail freshness validation. Aerator failure also separates an ON command from equipment availability and oxygen transfer."),
("08_recovery","Clear injected faults and restore synthetic sensing. At six point zero milligrams per litre, the high-oxygen recovery preset evaluates the configured OFF command."),
("09_evidence","Export the incident evidence. The JSON includes provenance, thresholds, validation flags, decision reasoning, samples, event trace, and an unsigned SHA two hundred and fifty-six checksum. It is not a digital signature."),
("10_close","This prototype demonstrates software workflows, not field performance. Sensor calibration, equipment feedback, biological outcomes, and supervised hatchery trials remain to be validated.")
]
transitions=[
 ('transition_01','Next, we test data freshness and distinguish a controller request from equipment response.'),
 ('transition_02','Now verify recovery and preserve the incident record.')
]
for name,text in transitions:
    out=root/f'{name}.wav'
    subprocess.run(['/home/psp/.local/share/jarvis/piper-venv/bin/piper','-m',model,'-f',str(out),'--sentence-silence','0.05','--length-scale','0.80' if name=='transition_02' else '0.90'],input=text,text=True,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

durations=[]
for name,text in segments:
    out=root/f'{name}.wav'
    subprocess.run(['/home/psp/.local/share/jarvis/piper-venv/bin/piper','-m',model,'-f',str(out),'--sentence-silence','0.12','--length-scale','0.90'],input=text,text=True,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    with wave.open(str(out),'rb') as w: dur=w.getnframes()/w.getframerate()
    durations.append({'name':name,'text':text,'file':str(out),'duration':dur})
    print(name,round(dur,2),'s')
(root/'segments.json').write_text(json.dumps(durations,indent=2))
concat=root/'audio_concat.txt'
concat.write_text('\n'.join("file '"+d['file']+"'" for d in durations)+'\n')
subprocess.run(['ffmpeg','-y','-f','concat','-safe','0','-i',str(concat),'-c:a','pcm_s16le',str(root/'narration.wav')],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
print('TOTAL',round(sum(d['duration'] for d in durations),2))
