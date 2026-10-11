import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
app = FastAPI(title="Symptom Education API", version="1.0")

class SymptomRequest(BaseModel):
    symptoms: str = Field(min_length=3, max_length=2000)

class Assessment(BaseModel):
    possible_conditions: list[str]
    follow_up_questions: list[str]
    general_treatment_information: list[str]
    medication_safety_considerations: list[str]
    when_to_seek_care: str
    disclaimer: str

# Checks whether my backend is running
@app.get("/health")
def health():
    return {"status": "ok"}

# response_model=Assessment tells FastAPI to validate and structure the response using your Pydantic Assessment model defined above.
@app.post("/assess", response_model=Assessment)
def assess(request: SymptomRequest):
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(status_code=503, detail="OPENAI_API_KEY not configured")
    try:
        client = OpenAI()
        response = client.responses.parse(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            instructions=("You are a cautious health education assistant, not a clinician. "
                "Never claim to diagnose, prescribe, or provide personalized dosing. "
                "Give a few possible causes, useful follow-up questions, general treatment options, "
                "medication safety considerations including common side effects when relevant, "
                "and clear red flags for urgent care. Do not assume missing medical history. "
                "For potentially emergency symptoms advise immediate emergency care. "
                "Always include a disclaimer that this is educational and not medical advice."),
            input=f"User-reported symptoms: {request.symptoms}",
            text_format=Assessment,
        )
        if response.output_parsed is None:
            raise ValueError("No structured response returned")
        return response.output_parsed
    except Exception as exc:
        raise HTTPException(status_code=502, detail="AI service request failed") from exc
