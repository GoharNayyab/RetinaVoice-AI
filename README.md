# RetinaVoice AI

**Voice-first retinal follow-up, in one conversation.**

RetinaVoice AI is an end-to-end, real-time voice agent prototype for retinal screening follow-up. It combines conversational speech, function tools, persistent local workflow state, and an operational dashboard.

Built around a simple question: what if a patient could retrieve an existing screening report, understand it, and coordinate their next appointment through a natural conversation?

> **Research demonstration only.** All patient identities, screening records, appointments and human review requests are synthetic or simulated. This is not a clinical product, diagnosis service, or medical device. Do not enter real patient information.

## What it does

- **Real-time voice:** microphone input, speech recognition, conversational LLM, speech synthesis, turn detection, and interruption handling.
- **Grounded report retrieval:** identity verification precedes retrieval of a synthetic, pre-existing screening result.
- **Agentic workflows:** check availability, book, list, reschedule, and cancel simulated appointments using structured function tools.
- **Persistent actions:** actual SQLite writes, not fabricated confirmations; ownership and booking conflict checks.
- **Human review:** creates a local simulated review request. It does not contact real staff.
- **Operational interface:** branded landing page, embedded live call, mute/end controls, completed conversation turns, tool activity, appointment records, and call analytics.
- **Optional image inference:** a separate pretrained MobileViT ONNX classifier for educational experimentation. Its predictions never feed the voice agent's patient reports.

## Architecture

```mermaid
flowchart LR
    U["Caller microphone"] <-->|"WebRTC audio"| R["LiveKit room"]
    R <-->|"Real-time audio"| A["Python AgentSession"]
    A --> STT["AssemblyAI STT"]
    STT --> LLM["Gemma 4 LLM"]
    LLM --> TTS["Fish Audio TTS"]
    TTS --> A
    LLM <-->|"Function tools"| F["Verify / Report / Appointments / Review"]
    F <--> DB[("Local SQLite")]
    A -->|"Transcript and tool events"| DB
    DB -->|"Room-scoped reads"| UI["Streamlit dashboard"]
    UI -->|"Short-lived room token"| R
    IMG["Optional retinal sample"] --> ONNX["MobileViT / ONNX Runtime"]
    ONNX -->|"Experimental result only"| UI
```

The Streamlit server generates short-lived, room-scoped tokens; API secrets stay server-side. A named LiveKit development deployment connects the browser to the intended worker. Completed conversation events are recorded under the LiveKit room ID, allowing the dashboard to refresh the active call's transcript independently of the audio connection.

### Stack

| Layer | Implementation |
| --- | --- |
| Voice transport / orchestration | LiveKit, WebRTC, LiveKit Agents |
| Speech-to-text | AssemblyAI (LiveKit Inference) |
| Language model | Google Gemma 4 31B IT (LiveKit Inference) |
| Text-to-speech | Fish Audio S3 Pro (LiveKit Inference) |
| Turn detection / audio | LiveKit turn detector, ai_coustics |
| Workflow tools | Typed Python functions, SQLite |
| Interface | Streamlit, LiveKit JavaScript SDK, HTML/CSS |
| Experimental image model | MobileViT-Small, ONNX Runtime, Pillow, NumPy |

## Run locally

Requirements: Git, Python 3.11–3.13, [uv](https://docs.astral.sh/uv/), the [LiveKit CLI](https://docs.livekit.io/intro/basics/cli/), a LiveKit Cloud project with access to the specified inference models, a browser with microphone permissions, and an internet connection. Model availability, provider quotas and usage charges depend on your LiveKit project.

### 1. Clone and install

```powershell
git clone https://github.com/GoharNayyab/RetinaVoice-AI.git
cd RetinaVoice-AI
uv sync
Copy-Item .env.example .env.local
```

Open `.env.local` and enter your own LiveKit URL, API key and secret. Do not share those values or commit the file. The CLI's selected project must be the same project as the credentials.

### 2. Start the agent worker

In the project directory:

```powershell
lk cloud auth
lk agent dev --deployment retinavoice-demo
```

Select your LiveKit project if prompted. Wait until the worker is registered. The worker initializes an empty local SQLite database automatically. Keep this terminal open.

### 3. Start the application

In a second terminal, from the same project directory:

```powershell
uv run streamlit run dashboard_studio.py --server.address 127.0.0.1
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501), choose **Start voice demo**, then **Start call**. Allow microphone access. End the call before navigating or refreshing. Use **Prepare a new call** for a fresh session.

### 4. Try the synthetic walkthrough

Use only one of the demo identities:

| Demo ID | Name |
| --- | --- |
| RV1001 | Ayesha Khan |
| RV1002 | Ahmed Ali |
| RV1003 | Sara Malik |

1. "Hi, I'm Ayesha Khan. My patient ID is RV1001."
2. "Can you explain my screening report in simple language?"
3. "What specialist appointments are available?"
4. "Please book the first available slot." Confirm the exact doctor, date, and time when asked.
5. "Can you move my appointment to another available time?" Confirm the proposed change.
6. "I'm concerned about my report. Can you request a human review?"
7. End the call; refresh the dashboard and inspect appointments, human review and call analytics.

The demo's appointment slots are 10:00 AM, 11:30 AM, and 02:00 PM over the next three days. Availability changes with local bookings.

### Optional: retinal image experiment

The voice workflow does not require image-model weights or a retinal image dataset.

```powershell
uv run python scripts/prepare_model.py
New-Item -ItemType Directory -Force sample_images
```

Place a properly licensed, de-identified sample retinal JPEG in `sample_images/`, or supply its path to:

```powershell
uv run python src/retinal_classifier.py sample_images/example.jpg
```

The optional wrapper downloads the [Mithu-ViT MobileViT classifier](https://huggingface.co/Shadow0482/mithu-mobilevit-dr) from its author and runs CPU ONNX inference. The wrapper follows the model's supplied preprocessing configuration. Model assets are not redistributed here. No training or clinical validation was performed for this demonstration; model scores are uncalibrated and must not inform patient decisions. Small exploratory checks showed poor classification performance, so the voice agent deliberately uses independent synthetic reports instead.

### Offline smoke checks

```powershell
uv run python -m unittest discover -s tests
uv run python -m py_compile src/agent.py src/retinal_classifier.py dashboard_studio.py
```

## Engineering decisions

| Challenge | Approach |
| --- | --- |
| Keeping a conversation grounded | Verified identity, retrieved records, bounded function tools, tool-result-based confirmations |
| Real-time interaction | Managed speech/LLM/TTS pipeline, LiveKit turn detection, interruption handling |
| Durable workflow state | SQLite transactions, patient ownership conditions, unique booking constraint |
| Correct call routing | Named development deployment and intentionally scoped temporary room tokens |
| Missing remote captions | Room-scoped database event log for both completed conversation turns; independently refreshing UI fragment |
| Medical safety | Synthetic records, simulated actions, no diagnostic claims or prescribing, isolated image experiment |

## Project structure

```text
RetinaVoice-AI/
├── dashboard_studio.py      # Landing page, live voice workspace and analytics
├── src/
│   ├── agent.py             # Real-time agent, function tools and event logging
│   └── retinal_classifier.py # Optional pretrained ONNX experiment
├── scripts/
│   └── prepare_model.py     # Download optional model artifacts
├── tests/
│   └── test_preprocessing.py # Offline preprocessing smoke tests
├── pyproject.toml
├── .env.example             # Placeholder configuration only
├── .gitignore
└── README.md
```

## Scope and limitations

- Developed and manually exercised on a Windows workstation; a fresh clone and independent cloud session still require credentials, provider access and microphone testing. Dependency ranges for the dashboard are specified in `pyproject.toml`; a lock file from a fresh installation is not included.
- Local synthetic identity checks are not real patient authentication. SQLite is a prototype data store, not an EHR.
- Recorded transcripts and review requests stay in the local database; voice-model processing uses external providers. Do not enter personal or medical data.
- Human review requests are queue entries only, not actual clinician referrals or live handoffs.
- Agent responses may make mistakes. No clinical accuracy, calibrated classifier confidence, or end-to-end latency claims are made. The analytics dashboard displays measured tool timings where available, not speech-response latency.
- The model and framework names are credited to their respective creators; this project is an integration prototype, not a newly trained model.

## Author

Gohar Nayyab · MS Artificial Intelligence, LUMS

[GitHub](https://github.com/GoharNayyab)
