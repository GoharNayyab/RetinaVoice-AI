
import logging
import time as clock
import uuid
import textwrap
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    RunContext,
    STTContextOptions,
    TurnHandlingOptions,
    function_tool,
    cli,
    inference,
    room_io,
)
from livekit.plugins import ai_coustics

logger = logging.getLogger("retinavoice")

load_dotenv(".env.local")

DB_PATH = Path(__file__).resolve().parent.parent / "retinavoice.db"

# synthetic patient records
PATIENTS = {
    "RV1001": {
        "name": "Ayesha Khan",
        "screening": "Signs of mild diabetic retinopathy",
        "recommendation": "Routine ophthalmologist follow-up",
    },
    "RV1002": {
        "name": "Ahmed Ali",
        "screening": "Signs of moderate diabetic retinopathy",
        "recommendation": "Prompt ophthalmologist review",
    },
    "RV1003": {
        "name": "Sara Malik",
        "screening": "No apparent diabetic retinopathy",
        "recommendation": "Routine screening as advised by clinician",
    },
}

DOCTORS = [
    "Dr. Fatima Ahmed",
    "Dr. Hassan Malik",
]

TIMES = ["10:00 AM", "11:30 AM", "02:00 PM"]


# initialize appointment database
def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT NOT NULL,
                doctor TEXT NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(doctor, date, time)
            )
        """)


def init_analytics():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS call_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL,
            event TEXT NOT NULL, details TEXT NOT NULL,
            latency_ms REAL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS review_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id TEXT NOT NULL,
            reason TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")


def available_slots():
    slots = []

    with sqlite3.connect(DB_PATH) as conn:
        booked = set(conn.execute(
            "SELECT doctor, date, time FROM appointments"
        ).fetchall())

    for offset in range(1, 4):
        date = (datetime.now() + timedelta(days=offset)).strftime(
            "%Y-%m-%d"
        )

        for doctor in DOCTORS:
            for time in TIMES:
                if (doctor, date, time) not in booked:
                    slots.append({
                        "doctor": doctor,
                        "date": date,
                        "time": time,
                    })

    return slots


class Assistant(Agent):

    def __init__(self) -> None:
        self.patient_id = None
        self.call_id = uuid.uuid4().hex

        super().__init__(
            llm=inference.LLM(
                model="google/gemma-4-31b-it"
            ),
            instructions=textwrap.dedent("""
                You are RetinaVoice, a warm and professional
                AI retinal screening follow-up coordinator.

                You are a demonstration healthcare assistant
                using synthetic patient records and simulated
                appointments.

                Your responsibilities:
                - Verify patient identity.
                - Retrieve existing screening reports.
                - Explain reports in simple language.
                - Help patients schedule specialist appointments.
                - Answer general retinal screening questions.

                Conversation style:
                - Sound natural, calm and empathetic.
                - Keep responses short and conversational.
                - Ask one question at a time.
                - Avoid unnecessary medical jargon.
                - Never read markdown or raw tool outputs.
                - Adapt to the patient's preferred language
                  when supported by the voice pipeline.

                Patient workflow:
                - Ask for the patient's demo ID and full name.
                - Verify identity using the verification tool.
                - Never disclose reports before verification.
                - Retrieve the report using the available tool.
                - Explain that screening is not a diagnosis.
                - Offer to arrange a specialist consultation.
                - Check appointment availability.
                - Confirm doctor, date and time with the patient
                  before booking.
                - Only confirm a booking after tool success.

                Additional workflow:
                - Use list_appointments before cancelling or rescheduling.
                - Confirm the exact reference and proposed change before acting.
                - Use request_human_review when a verified caller requests staff assistance.
                - A review request is only a local simulated queue entry, not a live transfer.
                - For urgent symptoms, recommend immediate emergency eye care first.
                - Speak English or Urdu if requested and supported; if speech recognition
                  fails, offer English or ask the caller to repeat. Do not claim fluency.
                - Remember the verified patient and current task within this call.
                - If a tool fails, apologize briefly and offer a safe next step.
                - Do not use experimental classifier predictions as clinical reports.

                Safety:
                - Never invent screening results.
                - Never diagnose or prescribe medication.
                - Never recommend changing medication.
                - If a patient reports sudden vision loss,
                  severe eye pain, new flashes, many new floaters,
                  or a curtain over their vision, recommend
                  immediate emergency eye care.
                - Do not delay urgent care for routine booking.
                - Never claim to contact emergency services.
                - Do not request real sensitive medical information.
                - Clearly distinguish simulated appointments
                  from actual clinical bookings.
            """),
        )

    def record_event(self, event, details="", latency_ms=None):
        try:
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute("INSERT INTO call_events (call_id,event,details,latency_ms) VALUES (?,?,?,?)",
                             (self.call_id, event, details, latency_ms))
        except sqlite3.Error:
            logger.exception("Analytics write failed")

    @function_tool
    async def verify_patient(
        self,
        context: RunContext,
        patient_id: str,
        full_name: str,
    ) -> str:
        """Verify a synthetic patient using their ID and full name."""

        self.patient_id = None

        patient_id = patient_id.upper().replace(" ", "").replace("-", "")
        patient = PATIENTS.get(patient_id)

        if not patient:
            return "Patient verification failed. Check the demo ID."

        if patient["name"].casefold() != full_name.strip().casefold():
            return "Patient verification failed. Check the full name."

        self.patient_id = patient_id

        logger.info("Demo patient verified")
        self.record_event("verification_success")

        return f"Verification successful. Patient: {patient['name']}."

    @function_tool
    async def get_screening_report(
        self,
        context: RunContext,
    ) -> str:
        """Retrieve the verified patient's synthetic retinal report."""

        if not self.patient_id:
            return "Patient verification is required first."

        patient = PATIENTS[self.patient_id]

        logger.info("Screening report retrieved")
        self.record_event("report_retrieved")

        return (
            f"Simulated screening result: {patient['screening']}. "
            f"Recommended follow-up: {patient['recommendation']}. "
            "This screening result is not a clinical diagnosis."
        )

    @function_tool
    async def check_availability(
        self,
        context: RunContext,
    ) -> str:
        """Find available simulated ophthalmologist appointments."""

        if not self.patient_id:
            return "Patient verification is required first."

        start = clock.perf_counter()
        slots = available_slots()[:6]
        self.record_event("availability_checked", latency_ms=(clock.perf_counter()-start)*1000)

        if not slots:
            return "No simulated appointments are currently available."

        return "\n".join(
            f"{s['doctor']} on {s['date']} at {s['time']}"
            for s in slots
        )

    @function_tool
    async def book_appointment(
        self,
        context: RunContext,
        doctor: str,
        date: str,
        time: str,
        confirmed: bool,
    ) -> str:
        """Book a simulated appointment after explicit patient confirmation.

        Args:
            doctor: Doctor's full name from available slots.
            date: Appointment date in YYYY-MM-DD format.
            time: Appointment time from available slots.
            confirmed: Whether the patient explicitly confirmed the booking.
        """

        if not self.patient_id:
            return "Patient verification is required first."

        if not confirmed:
            return "Ask the patient to confirm the appointment first."

        slot = {
            "doctor": doctor,
            "date": date,
            "time": time,
        }

        if slot not in available_slots():
            return "That appointment is unavailable. Check availability again."

        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO appointments
                    (patient_id, doctor, date, time)
                    VALUES (?, ?, ?, ?)
                    """,
                    (self.patient_id, doctor, date, time),
                )
                booking_id = cursor.lastrowid

        except sqlite3.IntegrityError:
            return "That appointment was already booked. Choose another slot."

        logger.info("Demo appointment booked")
        self.record_event("appointment_booked")

        return (
            f"Simulated appointment successfully booked. "
            f"Reference: RVB{booking_id:04d}. "
            f"Doctor: {doctor}. Date: {date}. Time: {time}."
        )



    @function_tool
    async def list_appointments(self, context: RunContext) -> str:
        """List upcoming simulated appointments for the verified patient."""
        if not self.patient_id:
            return "Patient verification is required first."
        try:
            with sqlite3.connect(DB_PATH) as conn:
                rows = conn.execute("SELECT id,doctor,date,time FROM appointments WHERE patient_id=? AND date>=? ORDER BY date,time", (self.patient_id, datetime.now().date().isoformat())).fetchall()
        except sqlite3.Error:
            return "Unable to retrieve appointments. Please try again."
        self.record_event("appointments_listed")
        return "\n".join(f"RVB{i:04d}: {d}, {day}, {t}" for i,d,day,t in rows) or "No upcoming simulated appointments."

    @function_tool
    async def cancel_appointment(self, context: RunContext, reference: str, confirmed: bool) -> str:
        """Cancel an owned simulated appointment only after explicit confirmation."""
        if not self.patient_id:
            return "Patient verification is required first."
        if not confirmed:
            return "Ask the patient to explicitly confirm cancellation first."
        ref = reference.strip().upper().replace(" ", "")
        if not ref.startswith("RVB") or not ref[3:].isdigit():
            return "Invalid booking reference. List appointments first."
        start = clock.perf_counter()
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cur = conn.execute("DELETE FROM appointments WHERE id=? AND patient_id=? AND date>=?", (int(ref[3:]), self.patient_id, datetime.now().date().isoformat()))
                changed = cur.rowcount
        except sqlite3.Error:
            return "Cancellation failed. Please try again."
        if not changed:
            return "No matching upcoming appointment for this patient."
        self.record_event("appointment_cancelled", latency_ms=(clock.perf_counter()-start)*1000)
        return f"Simulated appointment {ref} cancelled successfully."

    @function_tool
    async def reschedule_appointment(self, context: RunContext, reference: str, doctor: str, date: str, time: str, confirmed: bool) -> str:
        """Move an owned appointment to an available slot after explicit confirmation."""
        if not self.patient_id:
            return "Patient verification is required first."
        if not confirmed:
            return "Confirm the new doctor, date and time with the patient first."
        ref = reference.strip().upper().replace(" ", "")
        if not ref.startswith("RVB") or not ref[3:].isdigit():
            return "Invalid booking reference. List appointments first."
        if {"doctor":doctor,"date":date,"time":time} not in available_slots():
            return "New slot unavailable. Check availability again."
        start = clock.perf_counter()
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cur = conn.execute("UPDATE appointments SET doctor=?,date=?,time=? WHERE id=? AND patient_id=? AND date>=?", (doctor,date,time,int(ref[3:]),self.patient_id,datetime.now().date().isoformat()))
                changed = cur.rowcount
        except sqlite3.IntegrityError:
            return "New slot already booked. Original appointment unchanged."
        except sqlite3.Error:
            return "Rescheduling failed. Please try again."
        if not changed:
            return "No matching upcoming appointment for this patient."
        self.record_event("appointment_rescheduled", latency_ms=(clock.perf_counter()-start)*1000)
        return f"Simulated appointment {ref} rescheduled to {doctor}, {date}, {time}."

    @function_tool
    async def request_human_review(self, context: RunContext, reason: str) -> str:
        """Create a simulated staff review request; does not contact real staff or emergency services."""
        if not self.patient_id:
            return "Patient verification is required first. For urgent symptoms seek immediate emergency care without waiting."
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cur = conn.execute("INSERT INTO review_requests (patient_id,reason) VALUES (?,?)", (self.patient_id, reason[:500]))
                ref = cur.lastrowid
        except sqlite3.Error:
            return "Unable to save simulated review request."
        self.record_event("human_review_requested")
        return f"Simulated staff review request RVR{ref:04d} saved locally. No real staff have been contacted."


init_db()
init_analytics()

server = AgentServer()


@server.rtc_session(agent_name="RetinaVoice-AI")
async def my_agent(ctx: JobContext):

    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    session = AgentSession(
        stt=inference.STT(
            model="assemblyai/assemblyai-stt-3-7-realtime-agent"
        ),
        stt_context_options=STTContextOptions(
            keyterms=[
                "RetinaVoice",
                "retinopathy",
                "ophthalmologist",
                "Ayesha Khan",
                "Ahmed Ali",
                "Sara Malik",
            ],
            keyterm_detection={"enabled": True},
        ),
        tts=inference.TTS(
            model="fishaudio/s3-pro",
            voice="fa4c9eb3dccc4806b382b40d61c6b10a",
        ),
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector(version="v1"),
            preemptive_generation={"enabled": True},
        ),
        expressive=True,
    )

    assistant = Assistant()
    # Match analytics to the exact LiveKit room used by the dashboard.
    assistant.call_id = ctx.room.name
    assistant.record_event("call_started")

    @session.on("user_input_transcribed")
    def on_transcript(event):
        if event.is_final:
            assistant.record_event("user_transcript", event.transcript)

    @session.on("conversation_item_added")
    def on_item(event):
        item = event.item
        if getattr(item, "role", None) == "assistant":
            content = getattr(item, "text_content", None)
            if isinstance(content, str) and content:
                assistant.record_event("assistant_transcript", content)

    @session.on("close")
    def on_close(event):
        assistant.record_event("call_closed")

    await session.start(
        agent=assistant,
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=ai_coustics.audio_enhancement(
                    model=ai_coustics.EnhancerModel.QUAIL_VF_S
                ),
            ),
        ),
    )

    await ctx.connect()

    await session.generate_reply(
        instructions=(
            "Introduce yourself as RetinaVoice, a demo retinal "
            "screening follow-up assistant. Warmly greet the "
            "patient and ask how you can help today."
        )
    )


if __name__ == "__main__":
    cli.run_app(server)
