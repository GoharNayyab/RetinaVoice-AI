import os
import sys
import time
import uuid
import re
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from retinavoice_db import Store, StorageError, QuotaReached, DEMO_SECONDS
from dotenv import load_dotenv
load_dotenv(ROOT / '.env.local')
PATIENTS = {'RV1001': ('Ayesha Khan','Mild diabetic retinopathy','Routine ophthalmologist follow-up'), 'RV1002': ('Ahmed Ali','Moderate diabetic retinopathy','Prompt ophthalmologist review'), 'RV1003': ('Sara Malik','No apparent diabetic retinopathy','Routine screening as advised')}
DEPLOYMENT = os.getenv('RETINAVOICE_DEPLOYMENT', 'production')
AGENT_NAME = 'RetinaVoice-AI'


def voice_panel():
    import json
    import os
    import uuid
    from datetime import timedelta
    from dotenv import load_dotenv
    from livekit import api
    from streamlit.components.v1 import html

    load_dotenv(ROOT / '.env.local')
    url, key, secret = (os.getenv(k) for k in ('LIVEKIT_URL', 'LIVEKIT_API_KEY', 'LIVEKIT_API_SECRET'))
    if not all((url, key, secret)):
        st.error('LiveKit configuration is missing. Set the three LiveKit credentials in the hosting secrets.')
        return

    st.caption("Three-minute demo calls. Use only the fictional patient names and IDs below. Do not share real health or personal information. Conversation text is logged for this demo session.")
    consent = st.checkbox("I understand this is a simulated, recorded research demo.", key="rv_demo_consent")
    if st.button("Prepare a new call", disabled=not consent, help="End the current call first. Each prepared call counts against the free demo allowance."):
        room_name = f"retinavoice-{st.session_state.rv_scope}-{uuid.uuid4().hex}"
        identity = f"demo-{uuid.uuid4().hex}"
        try:
            token = (
                api.AccessToken(key, secret)
                .with_identity(identity)
                .with_name('Demo caller')
                .with_ttl(timedelta(minutes=3))
                .with_grants(api.VideoGrants(room_join=True, room=room_name, can_publish=True,
                   can_publish_sources=["microphone"], can_publish_data=False, can_subscribe=True))
                .with_room_config(api.RoomConfiguration(
                    agents=[api.RoomAgentDispatch(agent_name=AGENT_NAME)]
                ))
                .to_jwt()
            )
            store.reserve_public_call(st.session_state.rv_scope, room_name)
        except QuotaReached:
            st.warning("The free demo call allowance has been reached. Please try again later.")
            return
        except Exception:
            st.error("Unable to prepare a call. Check the LiveKit and database configuration.")
            return
        st.session_state.rv_call = {"url": url, "token": token, "identity": identity,
                                    "room": room_name, "prepared_at": time.time()}

    call = st.session_state.get("rv_call")
    if not consent or not call:
        st.info("Accept the demo notice and prepare a call to begin.")
        return
    if time.time() - call["prepared_at"] > 420:
        st.info("This call has expired. Prepare a new call to continue.")
        return
    room_name = call["room"]
    config = json.dumps({k: call[k] for k in ("url", "token", "identity")}).replace("<", chr(92) + "u003c")
    panel = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}
:root{color-scheme:light}
body{margin:0;font-family:Inter,Segoe UI,Arial,sans-serif;color:#222338;background:transparent}
.panel{border:1px solid #dcdbea;border-radius:22px;overflow:hidden;background:#fff;box-shadow:0 10px 28px rgba(28,25,62,.07)}
.top{position:relative;overflow:hidden;background:radial-gradient(ellipse at 72% 9%,#49418b 0%,transparent 57%),linear-gradient(148deg,#29264b 0%,#24203d 60%,#173c40 100%);padding:24px 14px 22px;color:#fff;text-align:center}
.top h2{font-size:19px;letter-spacing:-.035em;margin:0 0 10px;font-weight:680}
.pill{display:inline-flex;align-items:center;gap:7px;background:#ffffff12;border:1px solid #ffffff2b;border-radius:30px;padding:6px 11px;font-size:12px;color:#e5e6f7}
.dot{width:8px;height:8px;border-radius:50%;background:#b2accd}
.dot.active{background:#8ce8ca;box-shadow:0 0 10px #8ce8caaa}
.orb{position:relative;margin:23px auto 19px;width:102px;height:102px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle at 33% 30%,#c3afff,#8575dc 39%,#5a48a9 67%,#397a79 100%);box-shadow:0 0 0 8px #a6a0ff19,0 0 0 16px #ab9dff0b,0 10px 40px #0004}
.orb.live{animation:breathe 2s ease-in-out infinite}
.orb.speaking{animation:breathe .8s ease-in-out infinite}
@keyframes breathe{50%{box-shadow:0 0 0 14px #acbaff30,0 0 0 24px #a3f7e41a}}
@media(prefers-reduced-motion:reduce){.orb.live,.orb.speaking{animation:none}}
.bars{display:flex;align-items:center;gap:5px}
.bars i{width:5px;background:#f8fff9;border-radius:8px;display:block;height:19px}
.bars i:nth-child(2),.bars i:nth-child(4){height:30px}
.bars i:nth-child(3){height:43px}
#status{font-weight:650;font-size:17px;letter-spacing:-.02em;margin:8px 0 4px}
#timer{font-size:13px;color:#c6c3e2;font-variant-numeric:tabular-nums;letter-spacing:.08em}
.controls{display:flex;gap:7px;flex-wrap:wrap;justify-content:center;margin:18px 0 0}
button{border:1px solid #ffffff1b;border-radius:10px;padding:10px 12px;font-size:12px;font-weight:650;cursor:pointer;background:#ffffff14;color:#f4f1ff;white-space:nowrap;min-height:41px}
button:focus-visible{outline:3px solid #c1b3ff;outline-offset:3px}
button:disabled{opacity:.35;cursor:not-allowed}
#start{background:#bbf1da;color:#153f36;border-color:#bbf1da}
#hang{background:#a83c59;border-color:#a83c59;color:#fff}
#audio{background:#ffdaa9;color:#422e11}
.content{padding:12px 16px 15px;min-height:52px}
#notice{margin:0;color:#66677d;min-height:18px;font-size:12px;line-height:1.5}
#notice.error{color:#a22238;font-weight:600}
@media(max-width:375px){.top{padding:20px 11px 19px}.orb{height:88px;width:88px}.controls{gap:6px}button{padding:9px 10px}}
</style></head><body>
<div class="panel"><div class="top">
<h2>RetinaVoice AI</h2><div class="pill"><span id="dot" class="dot"></span><span id="connection">Not connected</span></div>
<div class="orb" id="orb" aria-hidden="true"><div class="bars"><i></i><i></i><i></i><i></i><i></i></div></div>
<div id="status" role="status" aria-live="polite">Ready for a call</div><div id="timer">00:00</div>
<div class="controls"><button id="start">Start call</button><button id="mute" disabled>Mute mic</button><button id="hang" disabled>End call</button><button id="audio" hidden>Enable audio</button></div>
</div><div class="content">
<div id="notice" role="status">Allow microphone access when prompted. End the call before changing dashboard pages.</div>
</div></div><div id="remoteAudio" hidden></div>
<script src="https://cdn.jsdelivr.net/npm/livekit-client@2.26.2/dist/livekit-client.umd.min.js"></script>
<script>
const cfg = __RETINAVOICE_CONFIG__;
const $ = id => document.getElementById(id);
let room = null, starting = false, muted = false, ended = false, startedAt = 0, timer = null, waitTimer = null;
let closing = false, remoteAgent = null;
function note(text, error=false){ $('notice').textContent=text; $('notice').classList.toggle('error',error); }
function status(text, active=false, speaking=false){ $('status').textContent=text; $('orb').classList.toggle('live',active); $('orb').classList.toggle('speaking',speaking); }
function connection(text, active=false){$('connection').textContent=text;$('dot').classList.toggle('active',active);}
function clock(){if(!startedAt)return;const s=Math.floor((Date.now()-startedAt)/1000);if(s>=180){closeCall('Three-minute demo limit reached.');return;}$('timer').textContent=String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0');}
function showState(){
  if(!room || closing || room.state !== 'connected')return;
  const r=Array.from(room.remoteParticipants.values());
  remoteAgent=r.find(p=>p.attributes?.['lk.agent.state'] || p.isAgent) || r[0] || null;
  if(!remoteAgent){status('Waiting for RetinaVoice…');return;}
  clearTimeout(waitTimer);
  const s=remoteAgent.attributes?.['lk.agent.state'];
  const talking=s==='speaking'||remoteAgent.isSpeaking;
  const labels={initializing:'Getting ready…',listening:'Listening',thinking:'Thinking…',speaking:'Speaking',idle:'Ready'};
  status(talking?'Speaking':(labels[s]||'Agent connected'),true,talking);
}
function finish(text, error=false){
  ended=true; starting=false; clearInterval(timer);clearTimeout(waitTimer);
  $('start').disabled=true;$('mute').disabled=true;$('hang').disabled=true;$('audio').hidden=true;
  $('remoteAudio').replaceChildren();
  connection('Disconnected');status('Call ended');note(text,error);
}
async function closeCall(text='Call ended. Prepare a new call above to call again.', error=false){
  if(closing || ended)return;
  closing=true;const r=room;
  if(r){try{await r.disconnect();}catch(e){}}
  finish(text,error);
}
if(!window.LivekitClient){
  $('start').disabled=true;note('LiveKit browser SDK could not load. Check your internet connection and refresh the dashboard.',true);
}
$('start').onclick=async()=>{
  if(starting||ended||room)return;
  if(!window.isSecureContext || !navigator.mediaDevices?.getUserMedia){note('Microphone access is unavailable. Open the dashboard over HTTPS or localhost in a supported browser.',true);return;}
  starting=true;$('start').disabled=true;
  status('Connecting…');connection('Connecting');note('Connecting securely to LiveKit.');
  try{
    const {Room,RoomEvent,Track}=LivekitClient;
    room=new Room({adaptiveStream:true,dynacast:true});
    const current=room;
    current.on(RoomEvent.TrackSubscribed,(track)=>{
      if(track.kind===Track.Kind.Audio){
        const el=track.attach();el.autoplay=true;$('remoteAudio').append(el);
        el.play().catch(()=>{$('audio').hidden=false;});
      }
      showState();
    });
    current.on(RoomEvent.TrackUnsubscribed,track=>{track.detach().forEach(el=>el.remove());});
    current.on(RoomEvent.AudioPlaybackStatusChanged,()=>{$('audio').hidden=current.canPlaybackAudio;});
    current.on(RoomEvent.ParticipantAttributesChanged,showState);
    current.on(RoomEvent.ActiveSpeakersChanged,showState);
    current.on(RoomEvent.ParticipantConnected,showState);
    current.on(RoomEvent.ParticipantDisconnected,p=>{
      if(p===remoteAgent && !closing)closeCall('The voice agent disconnected. Prepare a new call to try again.',true);
    });
    current.on(RoomEvent.Reconnecting,()=>{connection('Reconnecting');status('Reconnecting…');});
    current.on(RoomEvent.Reconnected,()=>{connection('Connected',true);showState();});
    current.on(RoomEvent.Disconnected,()=>{if(!closing)finish('Connection closed. Prepare a new call to reconnect.',true);});
    current.startAudio().catch(()=>{$('audio').hidden=false;});
    await current.connect(cfg.url,cfg.token);
    if(ended||closing)return;
    $('hang').disabled=false;
    await current.localParticipant.setMicrophoneEnabled(true);
    if(ended||closing){await current.disconnect();return;}
    starting=false;startedAt=Date.now();timer=setInterval(clock,1000);
    connection('Connected',true);$('mute').disabled=false;
    note('Microphone is on. Use the mute button any time.');showState();
    if(!remoteAgent)waitTimer=setTimeout(()=>{
      if(!remoteAgent&&!ended)note('No agent has joined yet. Check the cloud agent status, then end and prepare a new call.',true);
    },35000);
  }catch(e){
    const name=e?.name||'Error';
    const msg=(name==='NotAllowedError'||name==='PermissionDeniedError')?'Microphone permission was denied. Allow microphone access and prepare a new call.':'Unable to start the call ('+name+'). Check your worker, network, and token; then prepare a new call.';
    await closeCall(msg,true);
  }
};
$('mute').onclick=async()=>{
  if(!room||ended||closing)return;
  $('mute').disabled=true;
  try{
    await room.localParticipant.setMicrophoneEnabled(muted);
    muted=!muted;$('mute').textContent=muted?'Unmute mic':'Mute mic';
    note(muted?'Microphone muted.':'Microphone is on.');
  }catch(e){note('Could not change the microphone setting.',true);}
  finally{if(!ended&&!closing)$('mute').disabled=false;}
};
$('hang').onclick=()=>closeCall();
$('audio').onclick=async()=>{try{await room?.startAudio();$('audio').hidden=true;}catch(e){note('Audio playback is blocked. Check browser sound permissions.',true);}};
window.addEventListener('pagehide',()=>{if(room&&!ended){closing=true;room.disconnect().catch(()=>{});}});
</script></body></html>"""
    call_col, transcript_col = st.columns([1, 1.15], gap='medium')
    with call_col:
        html(panel.replace('__RETINAVOICE_CONFIG__', config), height=425, scrolling=True)
        st.caption('Use headphones for clearer audio. End your call before leaving this page.')
    with transcript_col:
        live_call_transcript(room_name, call['prepared_at'])


@st.fragment(run_every=3)
def live_call_transcript(room_name, prepared_at):
    st.subheader('Conversation')
    if time.time() - prepared_at > 420:
        st.caption("Call ended. View this session's saved events under Call analytics.")
        return
    try:
        rows = store.call_events(st.session_state.rv_scope, room_name)
    except StorageError:
        st.warning('Waiting for the call event log.')
        return
    messages = [r for r in rows if r[1] in ('user_transcript','assistant_transcript')]
    st.caption('Updates every three seconds · Completed conversation turns')
    with st.container(height=335, border=True):
        if not messages:
            st.caption('Start a call and speak to RetinaVoice. Both sides will appear here after their turns.')
        for _, event, details, _, _ in messages:
            role = 'user' if event == 'user_transcript' else 'assistant'
            label = 'You' if role == 'user' else 'RetinaVoice'
            with st.chat_message(role):
                st.caption(label)
                st.text(re.sub(r'<[^>]+>', '', details))
    tool_names = {
        'verification_success': 'Patient verified',
        'report_retrieved': 'Report retrieved',
        'availability_checked': 'Availability checked',
        'appointment_booked': 'Appointment booked',
        'appointments_listed': 'Appointments retrieved',
        'appointment_cancelled': 'Appointment cancelled',
        'appointment_rescheduled': 'Appointment rescheduled',
        'human_review_requested': 'Human review requested (simulated)',
    }
    st.subheader('Call activity')
    actions = [tool_names[r[1]] for r in rows if r[1] in tool_names]
    if actions:
        for action in actions[-5:]:
            st.write('✓ ' + action)
    else:
        st.caption('Verified tool actions will appear here.')
    if any(r[1] == 'call_closed' for r in rows):
        st.success('Call recorded. Open Call analytics to see the full event history.')



APP_CSS = """
<style>
:root{
  color-scheme: light;
  --rv-ink:#232239;--rv-muted:#696a81;--rv-indigo:#6754c7;
  --rv-paper:#f6f6fb;--rv-border:#e3e2ed;--rv-mint:#b9eed8;
}
.stApp,[data-testid="stAppViewContainer"]{background:var(--rv-paper);color:var(--rv-ink)}
html,body,[class*="st-"]{font-family:Inter,"Segoe UI",Arial,sans-serif}
[data-testid="stMainBlockContainer"]{max-width:1440px;padding-top:2.9rem;padding-bottom:2.3rem}
[data-testid="stHeader"]{background:#f6f6fbee}
h1,h2,h3,h4{color:var(--rv-ink)!important;letter-spacing:-.037em;font-weight:680}
[data-testid="stCaptionContainer"]{color:var(--rv-muted)!important}
[data-testid="stSidebar"]{background:#222039;border-right:1px solid #322e4a}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding-top:.7rem}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] [data-testid="stText"]{color:#c3c0d6!important}
.rv-brand{display:flex;gap:12px;align-items:center;padding:11px 0 18px;color:white}
.rv-logo{width:43px;height:43px;display:flex;align-items:center;justify-content:center;border:1px solid #c4b7ff66;
  background:linear-gradient(145deg,#a99afa,#6753c6);border-radius:15px;box-shadow:0 5px 18px #18122566;flex-shrink:0}
.rv-logobars{height:23px;display:flex;gap:3px;align-items:center}
.rv-logobars i{width:3px;height:10px;background:white;border-radius:5px}
.rv-logobars i:nth-child(2),.rv-logobars i:nth-child(4){height:17px}
.rv-logobars i:nth-child(3){height:23px}
.rv-brand strong{font-size:20px;letter-spacing:-.05em;line-height:1.15;color:#fff}
.rv-brand small{display:block;margin-top:4px;color:#b9b3d3;font-size:11px}
[data-testid="stSidebar"] [data-testid="stRadio"] label{
  border-radius:10px;padding:8px 10px;margin-bottom:2px;gap:8px;width:100%;min-height:43px;color:#e9e5fa!important
}
[data-testid="stSidebar"] [data-testid="stRadio"] label p{color:#e3dff6!important;font-size:14px;font-weight:510}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){background:#433c66;border:1px solid #655a8f}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p{color:#fff!important;font-weight:650}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#332e50}
[data-testid="stSidebar"] [data-testid="stRadio"] label>div:first-child{opacity:.85}
[data-testid="stSidebar"] [data-testid="stButton"] button{background:#302b4b;color:#f4f1ff!important;border:1px solid #50486b;border-radius:10px}
[data-testid="stSidebar"] [data-testid="stButton"] button p{color:#f4f1ff!important}
[data-testid="stSidebarCollapseButton"] button,[data-testid="stSidebarCollapsedControl"] button{color:#afa8c9!important}
.rv-side-note{border-top:1px solid #433c5b;margin:15px 0 0;padding-top:16px;font-size:12px;line-height:1.55;color:#bcb7d0}
.rv-side-note strong{color:#b7efd6;font-weight:600}
[data-testid="stMetric"]{background:#fff;border:1px solid var(--rv-border);border-radius:16px;padding:15px 17px;box-shadow:0 4px 10px #46447c05}
[data-testid="stMetricLabel"] p{color:#696a81!important;font-size:13px}
[data-testid="stMetricValue"]{color:#272343!important;font-weight:690;letter-spacing:-.04em}
[data-testid="stChatMessage"]{background:#fff;border:1px solid #e4e3ee;border-radius:13px;padding:9px 12px}
[data-testid="stButton"] button{border-radius:11px;min-height:42px;font-weight:620;transition:background .16s ease,border-color .16s ease}
[data-testid="stButton"] button[kind="primary"]{background:#6754c7;border-color:#6754c7;color:white}
[data-testid="stButton"] button[kind="primary"]:hover{background:#5240af;border-color:#5240af}
[data-testid="stButton"] button[kind="secondary"]{border:1px solid #d7d5e6;color:#3f3866}
[data-testid="stButton"] button[kind="secondary"]:hover{border-color:#8d80cb;color:#5240af}
[data-testid="stDataFrame"]{border-radius:13px;overflow:hidden}
.rv-hero{position:relative;overflow:hidden;display:grid;grid-template-columns:1.31fr 1fr;align-items:center;gap:30px;border-radius:23px;
  padding:clamp(28px,4vw,52px);min-height:300px;background:radial-gradient(ellipse at 91% 18%,#5f5188 0%,transparent 48%),linear-gradient(128deg,#292540,#28223e 70%,#265c59);color:#f8f7ff;box-shadow:0 15px 40px rgba(45,39,78,.12)}
.rv-hero-copy{position:relative;z-index:1;max-width:615px}
.rv-hero-kicker{display:flex;align-items:center;gap:8px;font-size:13px;color:#d5ccf5;font-weight:550;letter-spacing:.025em;margin-bottom:16px}
.rv-hero-kicker::before{content:"";width:8px;height:8px;border-radius:8px;background:#aef3d4;box-shadow:0 0 11px #aef3d47d}
.rv-hero h1{font-family:inherit!important;font-size:clamp(35px,4.25vw,65px)!important;line-height:1.03!important;letter-spacing:-.058em!important;
  margin:0 0 18px!important;padding:0!important;color:white!important;font-weight:710!important}
.rv-hero h1 em{font-style:normal;color:#b6efda}
.rv-hero p{color:#d6d2e7!important;font-size:clamp(14px,1.4vw,17px);line-height:1.6;margin:0;max-width:510px}
.rv-visual{height:242px;position:relative;display:flex;align-items:center;justify-content:center;isolation:isolate}
.rv-ring{position:absolute;width:224px;height:224px;border:1px solid #c3b6ff32;border-radius:50%;background:radial-gradient(circle,#aca3ec18 0%,transparent 75%)}
.rv-ring.r2{width:194px;height:194px;border:1px solid #c3b6ff42}
.rv-ring.r3{width:164px;height:164px;border:1px solid #b4ebd54b}
.rv-iris{width:131px;height:131px;border-radius:50%;background:radial-gradient(circle at 35% 28%,#e0d0ff,#ac94ed 30%,#7768c5 56%,#3c7c80 82%);
  box-shadow:0 0 65px #bfabf84a,inset 0 0 20px #fff2;display:flex;align-items:center;justify-content:center;z-index:2}
.rv-wave{display:flex;align-items:center;gap:6px}
.rv-wave i{display:block;width:6px;height:16px;border-radius:6px;background:#eafff6;box-shadow:0 0 7px #eafff633}
.rv-wave i:nth-child(2),.rv-wave i:nth-child(6){height:29px}
.rv-wave i:nth-child(3),.rv-wave i:nth-child(5){height:44px}
.rv-wave i:nth-child(4){height:62px}
.rv-mini{position:absolute;z-index:3;display:flex;align-items:center;gap:8px;border:1px solid #e8e0ff35;background:#29263fd9;color:#f2ecff;padding:10px 13px;
  border-radius:11px;font-size:12px;white-space:nowrap;box-shadow:0 4px 16px #15152c35}
.rv-mini.m1{top:32px;left:0}.rv-mini.m2{right:0;bottom:28px}
.rv-mini-dot{width:7px;height:7px;border-radius:9px;background:#b9f5d9;box-shadow:0 0 9px #b9f5d94a}
.rv-mini.m2 .rv-mini-dot{background:#c0aaff}
.rv-feature{background:#fff;border:1px solid var(--rv-border);border-radius:17px;padding:19px 19px 20px;min-height:148px;box-shadow:0 5px 20px #33235905}
.rv-feature-icon{width:37px;height:37px;display:flex;align-items:center;justify-content:center;border-radius:12px;background:#eeeafd;color:#6754c7;font-size:19px;font-weight:650;margin-bottom:12px}
.rv-feature.mint .rv-feature-icon{background:#dff5ec;color:#286d5a}
.rv-feature h3{font-size:17px!important;letter-spacing:-.025em;margin:0 0 6px!important;padding:0!important}
.rv-feature p{font-size:13px;line-height:1.55;color:#66677d;margin:0}
.rv-page-head{margin:0 0 12px}
.rv-page-head h1{font-size:35px!important;line-height:1.15!important;margin:0 0 8px!important;padding:0!important;letter-spacing:-.048em}
.rv-page-head p{font-size:14px;color:#696a81;margin:0}
@media(max-width:800px){.rv-hero{grid-template-columns:1fr;gap:10px;padding:30px;min-height:0}.rv-visual{height:190px}.rv-ring{height:180px;width:180px}.rv-ring.r2{height:160px;width:160px}.rv-ring.r3{height:140px;width:140px}.rv-iris{height:112px;width:112px}.rv-mini.m1{left:8%;top:22px}.rv-mini.m2{right:7%;bottom:17px}}
@media(max-width:480px){.rv-hero{padding:23px}.rv-hero h1{font-size:35px!important}.rv-visual{height:160px}.rv-ring{height:151px;width:151px}.rv-ring.r2{height:132px;width:132px}.rv-ring.r3{height:115px;width:115px}.rv-iris{height:95px;width:95px}.rv-wave{gap:4px}.rv-wave i{width:4px}.rv-mini{font-size:10px;padding:7px 9px}.rv-mini.m1{left:0;top:12px}.rv-mini.m2{right:0;bottom:12px}}
</style>
"""
BRAND_HTML = """<div class="rv-brand"><div class="rv-logo" aria-hidden="true"><span class="rv-logobars"><i></i><i></i><i></i><i></i><i></i></span></div><div><strong>RetinaVoice AI</strong><small>Voice-first healthcare demo</small></div></div>"""
HERO_HTML = """<section class="rv-hero">
<div class="rv-hero-copy"><div class="rv-hero-kicker">RetinaVoice AI · Research prototype</div>
<h1>Retinal follow-up.<br><em>One conversation.</em></h1>
<p>A voice agent for explaining synthetic screening reports, arranging specialist appointments, and requesting human review.</p></div>
<div class="rv-visual" aria-hidden="true"><div class="rv-ring"></div><div class="rv-ring r2"></div><div class="rv-ring r3"></div>
<div class="rv-iris"><span class="rv-wave"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></span></div>
<div class="rv-mini m1"><span class="rv-mini-dot"></span> Real-time voice</div><div class="rv-mini m2"><span class="rv-mini-dot"></span> Tool calling</div></div>
</section>"""


def navigate(page):
    st.session_state['navigation'] = page


def pretty_header(title, description):
    # Only fixed internal page titles/descriptions are passed here.
    st.markdown(f'<div class="rv-page-head"><h1>{title}</h1><p>{description}</p></div>', unsafe_allow_html=True)


def metrics(appointments, events, reviews):
    latency = events.latency_ms.dropna()
    a,b,c,d = st.columns(4)
    a.metric('Recorded calls', events.call_id.nunique())
    b.metric('Active appointments', len(appointments))
    c.metric('Human review requests', len(reviews))
    d.metric('Mean tool latency', f'{latency.mean():.1f} ms' if len(latency) else '—')


def home(appointments, events, reviews):
    st.markdown(HERO_HTML, unsafe_allow_html=True)
    a,b,c = st.columns([1,1,2])
    with a:
        st.button('Start voice demo', type='primary', on_click=navigate, args=('Voice agent',), width='stretch')
    with b:
        st.button('View operations', on_click=navigate, args=('Overview',), width='stretch')
    st.caption('Research demonstration · Synthetic records only · Not for clinical use')
    st.subheader('Workspace at a glance')
    metrics(appointments, events, reviews)
    st.subheader('Explore the workflow')
    a,b,c = st.columns(3)
    with a:
        st.markdown('<div class="rv-feature"><div class="rv-feature-icon" aria-hidden="true">≈</div><h3>Live voice agent</h3><p>Speak to RetinaVoice, follow the conversation, and see verified actions during the call.</p></div>', unsafe_allow_html=True)
        st.button('Open voice workspace', on_click=navigate, args=('Voice agent',), width='stretch', key='home-voice')
    with b:
        st.markdown('<div class="rv-feature mint"><div class="rv-feature-icon" aria-hidden="true">✓</div><h3>Patient operations</h3><p>Review synthetic patient records and the appointments handled through voice tools.</p></div>', unsafe_allow_html=True)
        st.button('View appointments', on_click=navigate, args=('Appointments',), width='stretch', key='home-appts')
    with c:
        st.markdown('<div class="rv-feature"><div class="rv-feature-icon" aria-hidden="true">↗</div><h3>Call intelligence</h3><p>Inspect complete transcripts, tool events and measured execution latency after a call.</p></div>', unsafe_allow_html=True)
        st.button('Explore call analytics', on_click=navigate, args=('Call analytics',), width='stretch', key='home-analytics')


def themed_bar(data, **kwargs):
    fig = px.bar(data, color_discrete_sequence=['#7c69d3'], **kwargs)
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                      font=dict(color='#4f4c6b',family='Segoe UI, Arial'),
                      margin=dict(l=12,r=18,t=15,b=12))
    fig.update_xaxes(gridcolor='#e1dfec',zeroline=False)
    fig.update_yaxes(gridcolor='#e1dfec',zeroline=False)
    return fig


st.set_page_config(page_title='RetinaVoice AI', page_icon='👁', layout='wide')
st.markdown(APP_CSS, unsafe_allow_html=True)
@st.cache_resource
def get_store():
    backend = Store(require_cloud=os.getenv("RETINAVOICE_REQUIRE_CLOUD") == "1")
    backend.initialize()
    return backend

if "rv_scope" not in st.session_state:
    st.session_state.rv_scope = uuid.uuid4().hex

try:
    store = get_store()
    frames = store.dashboard_rows(st.session_state.rv_scope)
    appointments, events, reviews = (pd.DataFrame(rows, columns=names).drop(columns=["scope"], errors="ignore") for names, rows in frames)
except StorageError:
    st.error("Unable to connect to the demo database. Check the DATABASE_URL secret.")
    st.stop()

with st.sidebar:
    st.markdown(BRAND_HTML, unsafe_allow_html=True)
    page = st.radio('Workspace', ['Home','Overview','Voice agent','Patient records','Appointments','Call analytics','Human review','Retinal screening'], key='navigation')
    st.button('Refresh data', width='stretch', help='Refreshes your demo session records. End an active call first.')
    st.markdown('<div class="rv-side-note"><strong>Research demo</strong><br>Synthetic data only. Not for clinical use.<br>Bookings, transcripts and reviews are isolated to your current browser session.</div>', unsafe_allow_html=True)

PAGE_HEADERS = {
 'Overview': ('Voice operations', 'An overview of recorded calls, clinical workflow actions and system performance.'),
 'Voice agent': ('Live voice call', 'Speak with RetinaVoice and follow tool actions and conversation turns in real time.'),
 'Patient records': ('Patient records', 'Synthetic screening reports used by the demonstration agent.'),
 'Appointments': ('Appointments', 'View active bookings and changes recorded by the voice agent.'),
 'Call analytics': ('Call analytics', 'Explore recorded conversations, tool actions and measured execution latency.'),
 'Human review': ('Human review', 'Simulated review queue. No live staff notification or transfer.'),
 'Retinal screening': ('Retinal screening', 'Experimental pretrained image classifier; separate from the voice workflow.'),
}
if page != 'Home':
    pretty_header(*PAGE_HEADERS[page])
if page=='Home':
    home(appointments,events,reviews)
elif page=='Overview':
    metrics(appointments,events,reviews)
    st.subheader('Workflow activity')
    counts=events.event.value_counts().rename_axis('Event').reset_index(name='Count')
    counts['Event']=counts.Event.str.replace('_',' ').str.title()
    if len(counts): st.plotly_chart(themed_bar(counts,x='Count',y='Event',orientation='h'),width='stretch')
    else: st.info('Start a voice call to record your first activity.')
    st.subheader('Recent events'); st.dataframe(events.tail(10).iloc[::-1][['created_at','event','details']],hide_index=True,width='stretch')
elif page=='Voice agent':
    voice_panel()
    with st.expander('Connection help'):
        st.write('Allow microphone playback and access in your browser. If the agent is unavailable, end the call and prepare a new one later.')
    st.subheader('Demo identities'); st.dataframe(pd.DataFrame([(k,v[0]) for k,v in PATIENTS.items()],columns=['Patient ID','Name']),hide_index=True)
elif page=='Patient records':
    for k,(name,result,followup) in PATIENTS.items():
        with st.container(border=True):
            st.subheader(name); st.caption(k); st.write(result); st.write(followup)
elif page=='Appointments':
    st.info('Your current demo session’s active bookings only. Cancellations are recorded in call events.')
    st.dataframe(appointments,hide_index=True,width='stretch')
    st.subheader('Booking activity'); st.dataframe(events[events.event.str.startswith('appointment')],hide_index=True,width='stretch')
elif page=='Call analytics':
    if events.empty: st.info('No calls recorded yet.')
    else:
        call=st.selectbox('Call ID',events.call_id.unique()[::-1]); data=events[events.call_id==call]
        start=data[data.event=='call_started'].created_at; end=data[data.event=='call_closed'].created_at
        duration=(pd.to_datetime(end.iloc[-1])-pd.to_datetime(start.iloc[0])).total_seconds() if len(start) and len(end) else None
        a,b=st.columns(2); a.metric('Recorded duration',f'{duration:.0f} s' if duration is not None else 'Not available'); b.metric('Events',len(data))
        st.subheader('Conversation transcript')
        for row in data[data.event.isin(['user_transcript','assistant_transcript'])].itertuples():
            with st.chat_message('user' if row.event=='user_transcript' else 'assistant'): st.text(re.sub(r'<[^>]+>','',row.details))
        st.subheader('Measured tool latency (not voice response latency)'); measured=data.dropna(subset=['latency_ms'])
        if len(measured): st.plotly_chart(themed_bar(measured,x='event',y='latency_ms',labels={'latency_ms':'Milliseconds'}),width='stretch')
        st.subheader('Event log'); st.dataframe(data,hide_index=True,width='stretch')
elif page=='Human review':
    st.dataframe(reviews,hide_index=True,width='stretch')
else:
    st.warning('Experimental classifier has low observed accuracy. Predictions are not clinical results and are not used by the voice agent.')
    st.write('Choose a bundled sample image to inspect experimental inference.')
    samples=sorted((ROOT/'sample_images').glob('*.jpg'))
    if samples:
        sample=st.selectbox('Sample image',samples,format_func=lambda p:p.name); st.image(str(sample),width=256)
        if st.button('Run experimental inference'):
            try:
                import sys
                sys.path.insert(0,str(ROOT/'src'))
                from retinal_classifier import predict
                st.json(predict(sample))
            except Exception as exc: st.error(str(exc))
    else: st.info('Sample images are not included in this hosted demo. The experimental classifier remains separate from the voice agent.')



