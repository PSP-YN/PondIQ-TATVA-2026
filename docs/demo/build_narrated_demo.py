from __future__ import annotations
import json, math, shutil, subprocess, time, wave, textwrap
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path('/home/psp/projects/PondIQ-TATVA-2026')
OUT = ROOT / 'docs/demo'
WORK = OUT / 'narration_work'
RAW = WORK / 'raw_video'
RAW.mkdir(parents=True, exist_ok=True)
segments = json.loads((WORK / 'segments.json').read_text())
raw_webm = WORK / 'pondproof-raw.webm'
aligned_wav = WORK / 'narration-aligned.wav'
srt_path = OUT / 'pondproof-tatva-narration.srt'
video_path = OUT / 'PondProof_TATVA_Narrated_Demo.mp4'
evidence_path = OUT / 'PondProof_P03_Synthetic_Incident_Evidence.json'
shots = {
    'intro': OUT / 'pondproof-demo-01-intro.png',
    'fleet': OUT / 'pondproof-demo-02-fleet.png',
    'low': OUT / 'pondproof-demo-03-low-oxygen.png',
    'fault': OUT / 'pondproof-demo-04-sensor-fault.png',
    'evidence': OUT / 'pondproof-demo-05-evidence.png',
}

scene_offsets = []
video_started = time.monotonic()
trim_start = 0.0

def scroll(page, y):
    page.evaluate('(y) => window.scrollTo(0, y)', y)
    page.wait_for_timeout(450)

def chapter(page, number, title):
    page.evaluate('''({number,title}) => {
      const c=document.getElementById('video-chapter');
      c.innerHTML='<span class="eyebrow">PONDPROOF · PRODUCT WALKTHROUGH</span><strong>'+number+' / 10 · '+title+'</strong>';
    }''', {'number':number,'title':title})

def point(page, selector):
    page.evaluate('''(selector) => {
      const el=document.querySelector(selector); if(!el) return;
      const r=el.getBoundingClientRect();
      const p=document.getElementById('video-pointer');
      p.style.left=(r.left+r.width/2)+'px'; p.style.top=(r.top+r.height/2)+'px';
      p.style.opacity='1';
    }''', selector)

def hide_pointer(page):
    page.evaluate("document.getElementById('video-pointer').style.opacity='0'")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={'width':1920,'height':1080},
        device_scale_factor=1,
        accept_downloads=True,
        record_video_dir=str(RAW),
        record_video_size={'width':1920,'height':1080},
    )
    page = context.new_page()
    page.set_default_timeout(12000)
    page.goto('http://127.0.0.1:18888/simulator/', wait_until='networkidle')
    page.wait_for_timeout(900)
    trim_start = time.monotonic() - video_started

    page.add_style_tag(content='''
      section[aria-labelledby="sim-auth-title"]{display:none!important}
      body{zoom:.88}
      .container{max-width:1600px!important}
      html{scroll-behavior:auto!important}
      #video-chapter{position:fixed;z-index:99999;right:28px;top:76px;min-width:310px;padding:12px 16px;border:1px solid #3a7e83;border-radius:12px;background:rgba(5,25,33,.94);color:#eefafa;box-shadow:0 12px 34px #00151b66;display:flex;flex-direction:column;gap:4px;font:600 14px Inter,system-ui,sans-serif;pointer-events:none}
      #video-chapter .eyebrow{font-size:9px;letter-spacing:.16em;color:#63d8c6}
      #video-chapter strong{font-size:14px}
      #video-boundary{position:fixed;z-index:99998;left:24px;bottom:22px;padding:8px 12px;border-radius:99px;background:rgba(6,31,38,.94);border:1px solid #c78e45;color:#ffe0aa;font:800 10px Inter,system-ui,sans-serif;letter-spacing:.08em;pointer-events:none}
      #video-pointer{position:fixed;z-index:99997;width:30px;height:30px;border:2px solid #ffe08a;border-radius:50%;transform:translate(-50%,-50%);box-shadow:0 0 0 7px #ffe08a22,0 0 18px #ffe08a88;pointer-events:none;opacity:0;transition:left .2s ease,top .2s ease,opacity .2s ease}
    ''')
    page.evaluate('''() => {
      const c=document.createElement('div'); c.id='video-chapter'; document.body.appendChild(c);
      const b=document.createElement('div'); b.id='video-boundary'; b.textContent='SYNTHETIC DATA  •  NO HARDWARE CONNECTED'; document.body.appendChild(b);
      const p=document.createElement('div'); p.id='video-pointer'; document.body.appendChild(p);
    }''')

    # Freeze the deterministic teaching model before applying repeatable presets.
    if 'Pause' in page.locator('#btn-play').inner_text():
        page.locator('#btn-play').click()
    page.locator('[data-pond="pond-01"]').scroll_into_view_if_needed()
    page.locator('[data-pond="pond-01"]').click()
    page.wait_for_timeout(350)

    def record_segment(index, title, setup, screenshot=None):
        setup()
        page.wait_for_timeout(250)
        start = time.monotonic() - (video_started + trim_start)
        if screenshot:
            page.screenshot(path=str(screenshot), full_page=False)
        duration = float(segments[index-1]['duration'])
        page.wait_for_timeout(round(duration*1000))
        end = time.monotonic() - (video_started + trim_start)
        scene_offsets.append({'index':index,'title':title,'start':start,'end':end,'duration':duration})
        print(f'SCENE {index:02d} {title}: {start:.2f}-{end:.2f}s')

    record_segment(1,'Introduction',lambda:(scroll(page,0),chapter(page,'01','Introduction · Simulation boundary')),shots['intro'])
    record_segment(2,'Fleet overview',lambda:(scroll(page,640),chapter(page,'02','Fleet overview · Five ponds')),shots['fleet'])
    record_segment(3,'Selected pond',lambda:(scroll(page,760),chapter(page,'03','Selected pond · Trend and controller')))
    def low():
        scroll(page,360); chapter(page,'04','Low oxygen · Automatic ON decision')
        point(page,'#scenario-low-do'); page.locator('#scenario-low-do').click(); hide_pointer(page)
    record_segment(4,'Low oxygen',low,shots['low'])
    def boundary():
        scroll(page,360); chapter(page,'05','Hysteresis · Threshold boundary')
        point(page,'#scenario-threshold'); page.locator('#scenario-threshold').click(); hide_pointer(page)
    record_segment(5,'Hysteresis',boundary)
    def fault():
        scroll(page,360); chapter(page,'06','Sensor failure · Fault hold')
        point(page,'#scenario-sensor-fault'); page.locator('#scenario-sensor-fault').click(); hide_pointer(page)
    record_segment(6,'Sensor fault',fault,shots['fault'])
    def stale_and_aerator():
        scroll(page,360); chapter(page,'07','Data integrity · Stale sample and aerator failure')
        point(page,'#scenario-stale'); page.locator('#scenario-stale').click(); hide_pointer(page)
        page.wait_for_timeout(4700)
        point(page,'#scenario-aerator-failure'); page.locator('#scenario-aerator-failure').click(); hide_pointer(page)
    record_segment(7,'Stale telemetry and aerator failure',stale_and_aerator)
    def recovery():
        scroll(page,360); chapter(page,'08','Recovery · Valid sensing and OFF threshold')
        point(page,'#scenario-sensor-recovery'); page.locator('#scenario-sensor-recovery').click(); hide_pointer(page)
        page.wait_for_timeout(3200)
        point(page,'#scenario-high-do'); page.locator('#scenario-high-do').click(); hide_pointer(page)
    record_segment(8,'Recovery',recovery)
    def evidence():
        scroll(page,360); chapter(page,'09','Evidence · Export trace and checksum')
        point(page,'#btn-export-evidence')
        with page.expect_download(timeout=10000) as dl:
            page.locator('#btn-export-evidence').click()
        dl.value.save_as(str(evidence_path))
        hide_pointer(page)
        page.wait_for_timeout(350)
        scroll(page,850)
    record_segment(9,'Evidence export',evidence,shots['evidence'])
    record_segment(10,'Closing',lambda:(scroll(page,640),chapter(page,'10','Closing · Honest validation boundary')))
    page.wait_for_timeout(600)
    video = page.video
    context.close()
    browser.close()
    src = Path(video.path())
    shutil.copy2(src, raw_webm)

# Build narration with exact silent gaps matching the browser interaction timing.
audio_meta = [
    {'start':timing['start'],'end':timing['start']+item['duration'],'text':item['text'],'file':Path(item['file'])}
    for item,timing in zip(segments,scene_offsets)
]
for name,text,after_index,next_index,offset in [
    ('transition_01','Next, we test data freshness and distinguish a controller request from equipment response.',5,6,0.25),
    ('transition_02','Now verify recovery and preserve the incident record.',6,7,0.23),
]:
    audio_file=WORK/f'{name}.wav'
    with wave.open(str(audio_file),'rb') as w:
        duration=w.getnframes()/w.getframerate()
    start=scene_offsets[after_index]['end']+offset
    if start+duration >= scene_offsets[next_index]['start']:
        raise RuntimeError(f'{name} narration does not fit in the recorded transition gap')
    audio_meta.append({'start':start,'end':start+duration,'text':text,'file':audio_file})
audio_meta.sort(key=lambda item:item['start'])
with wave.open(str(audio_meta[0]['file']),'rb') as first:
    params = first.getparams()
    rate = params.framerate
    nch = params.nchannels
    sampwidth = params.sampwidth
frames = []
cursor = 0
for item in audio_meta:
    start_frame = round(item['start'] * rate)
    if start_frame < cursor:
        raise RuntimeError('Narration segments overlap')
    if start_frame > cursor:
        frames.append(b'\x00' * ((start_frame-cursor)*nch*sampwidth))
        cursor = start_frame
    with wave.open(str(item['file']),'rb') as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth()) != (rate,nch,sampwidth):
            raise RuntimeError('Narration segment audio formats differ')
        data = w.readframes(w.getnframes())
    frames.append(data)
    cursor += len(data)//(nch*sampwidth)
total_frames = round((scene_offsets[-1]['end']+0.8)*rate)
if total_frames > cursor:
    frames.append(b'\x00' * ((total_frames-cursor)*nch*sampwidth))
with wave.open(str(aligned_wav),'wb') as w:
    w.setparams(params)
    for frame in frames: w.writeframesraw(frame)

def stamp(sec):
    ms=round(sec*1000)
    h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'
subs=[]
for i,item in enumerate(audio_meta,1):
    lines=textwrap.wrap(item['text'],width=54)
    subs.append(f'{i}\n{stamp(item["start"])} --> {stamp(item["end"])}\n'+'\n'.join(lines))
srt_path.write_text('\n\n'.join(subs)+'\n')

# Shared caption preset for narrated project videos: compact, bottom-aligned, and unobtrusive.
# Captions appear only for spoken segments; silent simulation footage remains unobstructed.
CAPTION_STYLE = 'FontName=Noto Sans,Fontsize=12,PrimaryColour=&H00FFFFFF,BorderStyle=3,BackColour=&H000D1820,Outline=1,OutlineColour=&H000D1820,Shadow=0,MarginL=80,MarginR=80,MarginV=28,Alignment=2'

# Trim the browser's initial navigation frames, then burn in readable captions.
sub_arg=str(srt_path).replace(':','\\:').replace("'","\\'")
cmd=[
 'ffmpeg','-y','-ss',f'{trim_start:.3f}','-i',str(raw_webm),'-i',str(aligned_wav),
 '-map','0:v:0','-map','1:a:0','-vf',
 f"scale=1920:1080:flags=lanczos,subtitles='{sub_arg}':force_style='{CAPTION_STYLE}'",
 '-af','volume=-2dB','-c:v','libx264','-preset','medium','-crf','19','-pix_fmt','yuv420p','-r','30',
 '-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',str(video_path)
]
subprocess.run(cmd,check=True)
(OUT/'pondproof-tatva-video-timings.json').write_text(json.dumps({'video':'PondProof_TATVA_Narrated_Demo.mp4','trim_start_seconds':trim_start,'scenes':scene_offsets,'audio_segments':audio_meta},indent=2,default=str))
print('RAW',raw_webm)
print('VIDEO',video_path,video_path.stat().st_size)
print('AUDIO',aligned_wav,aligned_wav.stat().st_size)
print('EVIDENCE',evidence_path,evidence_path.stat().st_size)
