from fastapi import FastAPI
from pydantic import BaseModel
from eligibility_engine import eligibility_engine

app = FastAPI()

class FarmerProfile(BaseModel):
    land_size: float
    income_tax_payer: bool
    pension: float
    electricity_connection: bool

@app.post("/evaluate")
def evaluate(profile: FarmerProfile):
    result = eligibility_engine(profile.dict())
    return result
