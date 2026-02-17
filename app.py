from fastapi import FastAPI
from eligibility_engine import eligibility_engine
from pydantic import BaseModel

app = FastAPI(title="Niti-Setu Eligibility Engine")

class UserInput(BaseModel):
    land_size: float
    income_tax_payer: bool
    pension: float
    annual_income: float
    electricity_connection: bool
    category: str
    state: str

@app.post("/check-eligibility")
def check_eligibility(user: UserInput):
    result = eligibility_engine(user.dict())
    return result
