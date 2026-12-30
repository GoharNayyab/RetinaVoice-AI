# RetinaVoice AI

**Voice-first retinal follow-up, in one conversation.**

[**Open the live demo**](https://retinavoice-ai.streamlit.app) · [Source code](https://github.com/GoharNayyab/RetinaVoice-AI)

RetinaVoice AI is an end-to-end, real-time voice agent prototype for retinal screening follow-up. It combines conversational speech, structured function tools, a cloud database and an operational dashboard.

Built around a simple question: what if a patient could retrieve an existing screening report, understand it, and coordinate their next appointment through a natural conversation?

> **Research demonstration only.** All patient identities, screening reports, appointments and review requests are synthetic or simulated. This is not a clinical product, diagnosis service, medical device or EHR. Do not enter real patient information. The demo records conversation text.

## Try the live demo

1. Open [RetinaVoice Studio](https://retinavoice-ai.streamlit.app).
2. Select **Voice agent**, acknowledge the synthetic-data notice, and prepare a new call.
3. Allow microphone access and start the call.
4. Use a fictional patient identity below. End the call before navigating to appointments or call analytics.

| Demo ID | Name |
| --- | --- |
| RV1001 | Ayesha Khan |
| RV1002 | Ahmed Ali |
| RV1003 | Sara Malik |

Example: “Hi, I'm Ayesha Khan. My patient ID is RV1001. Could you check my screening report and help me book an appointment?”

The public demo has three-minute calls and limited daily/monthly call reservations to conserve free-tier resources. Availability is subject to provider quotas. Each browser session has its own simulated appointments, transcripts and review requests; these do not constitute real patient accounts. Starting a new browser session does not restore a previous workspace.

## What it does

- **Real-time voice:** microphone input, speech recognition, conversational LLM, speech synthesis, turn detection and natural interruption handling.
- **Grounded report retrieval:** synthetic identity verification precedes retrieval of a pre-existing fictional screening result.
- **Agentic workflows:** check availability, book, list, reschedule and cancel simulated appointments using structured function tools.
- **Persistent actions:** PostgreSQL transactions, scoped ownership checks and booking conflict prevention; local SQLite fallback for development.
- **Human review:** creates a simulated review request, not a live transfer or actual staff notification.
- **Operational interface:** branded landing page, live voice call, mute/end controls, completed conversation turns, tool activity, appointment records and call analytics.
- **Optional image inference:** separate pretrained MobileViT ONNX classifier for educational experimentation. Predictions never feed the voice agent's patient reports.

## Architecture

```mermaid
flowchart LR
    U["Caller microphone"] <-->|"WebRTC audio"| R["LiveKit Cloud"]
    R <-->|"Real-time audio"| A["Python AgentSession · cloud worker"]
    A --> STT["AssemblyAI STT"]
    STT --> LLM["Gemma 4 LLM"]
    LLM --> TTS["Fish Audio TTS"]
    TTS --> A
    LLM <-->|"Function tools"| F["Verify / Report / Appointments / Review"]
    F <--> DB[("Neon PostgreSQL")]
    A -->|"Completed transcripts and tool events"| DB
    DB -->|"Session-scoped reads"| UI["Streamlit Community Cloud"]
    UI -->|"Short-lived room token"| R
    IMG["Optional local retinal sample"] --> ONNX["MobileViT / ONNX Runtime"]
    ONNX -->|"Experimental result only"| UI
```

The Streamlit server generates short-lived, room-scoped voice tokens. API credentials remain server-side. The cloud agent claims prepared demo rooms and records completed events to a shared database. The dashboard retrieves only records scoped to the current session. Database operations in the voice worker run separately from the audio event loop.

### Stack

| Layer | Implementation |
| --- | --- |
| Voice transport / orchestration | LiveKit Cloud, WebRTC, LiveKit Agents |
| Speech-to-text | AssemblyAI (LiveKit Inference) |
| Language model | Google Gemma 4 31B IT (LiveKit Inference) |
| Text-to-speech | Fish Audio S3-Pro (LiveKit Inference) |
| Turn detection / audio | LiveKit turn detector, ai_coustics |
| Workflow tools | Typed Python functions, Neon PostgreSQL; SQLite for local development |
| Interface | Streamlit Community Cloud, LiveKit JavaScript SDK, HTML/CSS |
| Experimental image model | MobileViT-Small, ONNX Runtime, Pillow, NumPy |

## Run locally

Requirements: Git, a compatible Python version specified in `pyproject.toml`, [uv](https://docs.astral.sh/uv/), the [LiveKit CLI](https://docs.livekit.io/intro/basics/cli/), a LiveKit Cloud project with access to the specified inference models, and microphone access. Model availability and usage charges depend on your provider plans.

### 1. Clone and install

```powershell
git clone https://github.com/GoharNayyab/RetinaVoice-AI.git
cd RetinaVoice-AI
uv sync --locked
Copy-Item .env.example .env.local
```

Configure your own LiveKit URL, API key and secret in `.env.local`. For a shared cloud database, add `DATABASE_URL` with your own PostgreSQL connection URI. Never commit credentials or local databases.

### 2. Start the agent and dashboard

The public dashboard dispatches to the default production deployment. For independent local development, use a separate LiveKit project rather than the public project's production worker. Register a development worker with `lk agent dev --deployment retinavoice-demo` and configure the dashboard's `RoomAgentDispatch` to target that development deployment. Without `DATABASE_URL`, the local agent and dashboard use a separate demo SQLite database.

```powershell
lk cloud auth
lk agent dev --deployment retinavoice-demo
```

In a second terminal:

```powershell
uv run streamlit run dashboard_studio.py --server.address 127.0.0.1
```

### 3. Exercise the workflow

- Verify a demo patient.
- Retrieve and explain the existing fictional screening result.
- Check availability; choose a doctor, date and time; explicitly confirm booking.
- Reschedule or cancel an owned simulated booking after confirmation.
- Request simulated staff review.
- End the call, then inspect appointments, review requests and call analytics in the same browser session.

Appointment slots are 10:00 AM, 11:30 AM and 02:00 PM over the next three days. Availability changes according to bookings in the demo session.

### Deployment and checks

The agent container launches `src/agent.py` using LiveKit Cloud. The Streamlit entrypoint is `web/app.py`, with dashboard dependencies in `web/requirements.txt`. Supply `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` and `DATABASE_URL` through the hosting platforms' secrets settings. Do not include them in Git.

```powershell
uv run python tests/test_cloud_storage.py
uv run python tests/check_neon.py
uv run python -m py_compile src/agent.py src/retinavoice_db.py dashboard_studio.py
```

The Neon integration check requires a configured database URL. It creates and removes only synthetic test records in a separate test scope. The offline storage tests cover booking conflicts, session isolation and demo-call reservations.

### Optional: retinal image experiment

The voice workflow does not require image-model weights or a retinal image dataset. Sample images are not distributed with the public demo.

```powershell
uv run python scripts/prepare_model.py
New-Item -ItemType Directory -Force sample_images
uv run python src/retinal_classifier.py sample_images/example.jpg
```

Place a properly licensed, de-identified sample retinal JPEG in `sample_images/` before running inference.

The optional wrapper downloads the [Mithu-ViT MobileViT classifier](https://huggingface.co/Shadow0482/mithu-mobilevit-dr) from its author and runs CPU ONNX inference. Model assets are not redistributed here. No training or clinical validation was performed for this demonstration; small exploratory checks showed poor classification performance. Model outputs are not calibrated clinical results and must not inform patient decisions.

## Engineering decisions

| Challenge | Approach |
| --- | --- |
| Grounding conversations | Verified synthetic identity, retrieved reports, bounded tools, confirmations based on tool results |
| Real-time interaction | Managed speech/LLM/TTS pipeline, LiveKit turn detection and interruption handling |
| Durable workflow state | Shared PostgreSQL, transactions and unique slot constraints |
| Public demo isolation | Session-scoped bookings, transcripts and review requests; single-use prepared room reservations |
| Free-tier sustainability | Short calls, scoped temporary room tokens and daily/monthly reservation limits |
| Observability | Completed conversation events and measured tool execution timings |
| Medical safety | Synthetic records, simulated actions, no diagnostic or prescribing claims, separate image experiment |

## Project structure

```text
RetinaVoice-AI/
├── dashboard_studio.py     # Landing page, voice workspace and analytics
├── src/
│   ├── agent.py             # Real-time agent and function tools
│   ├── retinavoice_db.py    # Cloud and local demo data store
│   └── retinal_classifier.py # Optional pretrained ONNX experiment
├── scripts/
│   └── prepare_model.py
├── tests/
│   ├── test_cloud_storage.py
│   ├── check_neon.py
│   └── test_preprocessing.py
├── web/
│   ├── app.py               # Public Streamlit entrypoint
│   └── requirements.txt
├── Dockerfile
├── pyproject.toml
├── uv.lock
└── README.md
```

## Scope and limitations

- This is a research and portfolio prototype, not a production clinical system. The synthetic identity check is not real patient authentication.
- The cloud database holds only demo workflow data; visitors should not enter actual medical or personal details. Voice-model processing uses external providers.
- Human review entries are simulated and do not contact real clinicians. No actual appointment or clinical action occurs.
- Agent responses may be incorrect. The dashboard's recorded tool latency is not end-to-end speech-response latency.
- The hosted demo is subject to free-tier usage caps and cold starts. The public dashboard may need to wake after inactivity.
- Optional retinal image inference is separate from the voice workflow and is not a clinical diagnostic feature.

## Author

Gohar Nayyab · MS Artificial Intelligence, LUMS

[GitHub](https://github.com/GoharNayyab)
