from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class RequestData(BaseModel):
    message: str

@app.get("/")
def home():
    # raise Exception("Customized error: This is a test exception for demonstration purposes.")
    return {"status": "running", "service": "champ"}

@app.post("/process")
def process(data: RequestData):
    return {
        "original": data.message,
        "processed": data.message.upper(),
        "length": len(data.message),
        "status": "success"
    }