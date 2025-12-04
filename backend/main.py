from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List
from sqlalchemy import create_engine, Column, Integer, String, Float
from sqlalchemy.orm import sessionmaker, declarative_base

#scheduled cleanup imports
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime

#data export imports
import io

#enviornment variables imports and config
import os
from dotenv import load_dotenv

#imports for AI summary
from openai import OpenAI

load_dotenv()  # loads .env into environment variables

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY is not set in backend/.env")


app = FastAPI(title="Contract Mini-Manager")

# Allow local Vite dev server and any other origin for simplicity in a coding test
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, lock this down.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# --- DB setup (SQLite) ---
engine = create_engine("sqlite:///./contracts.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

class ContractORM(Base):
    __tablename__ = "contracts"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    counterparty = Column(String, nullable=False)
    value = Column(Float, nullable=True)
    start_date = Column(String, nullable=True)
    end_date = Column(String, nullable=True)
    status = Column(String, nullable=False, default="draft")  # draft|active|expired
    notes = Column(String, nullable=True)
    summary = Column(String, nullable=True)

Base.metadata.create_all(bind=engine)

# --- Schemas ---
class ContractCreate(BaseModel):
    title: str
    counterparty: str
    value: Optional[float] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    status: str = Field(default="draft", pattern="^(draft|active|expired)$")
    notes: Optional[str] = None
    summary: Optional[str] = None

class ContractUpdate(BaseModel):
    title: Optional[str] = None
    counterparty: Optional[str] = None
    value: Optional[float] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(draft|active|expired)$")
    notes: Optional[str] = None
    summary: Optional[str] = None


class ContractRead(ContractCreate):
    id: int
    class Config:
        orm_mode = True

# --- Helpers ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def csv_escape(value):
    """Properly escape CSV values"""
    if not value:
        return ""

    return f'"{str(value).replace(chr(34), chr(34)*2)}"'

def auto_expire_contracts():
    db = SessionLocal()
    try:
        today = datetime.now().date()
        contracts = db.query(ContractORM).filter(
            ContractORM.end_date.isnot(None),
            ContractORM.status != "expired"
        ).all()
        
        expired_count = 0
        for contract in contracts:
            try:
                end_date = datetime.strptime(contract.end_date, "%Y-%m-%d").date()
                if end_date < today:
                    contract.status = "expired"
                    expired_count += 1
            except ValueError:
                pass
        
        if expired_count > 0:
            db.commit()
    finally:
        db.close()

def validate_contract_data(title: str, counterparty: str, value: Optional[float], 
                           start_date: Optional[str], end_date: Optional[str]):
    """Validate contract data and raise HTTPException if invalid"""
    errors = []
    
    # Check value is positive
    if value is not None and value < 0:
        errors.append("Value must be a positive number")
    
    # Check dates if both provided
    if start_date and end_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
            if end <= start:
                errors.append("End date must be after start date")
        except ValueError:
            errors.append("Invalid date format. Use YYYY-MM-DD")
    
    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors))


# --- Routes ---
@app.get("/health")
def health():
    return {"ok": True}

@app.get("/contracts", response_model=List[ContractRead])
def list_contracts(status: Optional[str] = None, q: Optional[str] = None):
    db = next(get_db())
    query = db.query(ContractORM)
    if status:
        query = query.filter(ContractORM.status == status)
    if q:
        like = f"%{q}%"
        query = query.filter((ContractORM.title.like(like)) | (ContractORM.counterparty.like(like)))
    return [c for c in query.order_by(ContractORM.id.desc()).all()]

@app.post("/contracts", response_model=ContractRead, status_code=201)
def create_contract(payload: ContractCreate):
    # Validate data
    validate_contract_data(payload.title, payload.counterparty, payload.value, 
                          payload.start_date, payload.end_date)
    
    db = next(get_db())
    obj = ContractORM(**payload.dict())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

@app.patch("/contracts/{contract_id}", response_model=ContractRead)
def update_contract(contract_id: int, payload: ContractUpdate):
    db = next(get_db())
    obj = db.query(ContractORM).get(contract_id)

    if not obj:
        raise HTTPException(status_code=404, detail="Contract not found")
    
    # Get updated values or keep existing
    updated_fields = payload.dict(exclude_unset=True)
    title = updated_fields.get('title', obj.title)
    counterparty = updated_fields.get('counterparty', obj.counterparty)
    value = updated_fields.get('value', obj.value)
    start_date = updated_fields.get('start_date', obj.start_date)
    end_date = updated_fields.get('end_date', obj.end_date)
    
    # Validate merged data
    validate_contract_data(title, counterparty, value, start_date, end_date)
    
    non_summary_updates = {k: v for k, v in updated_fields.items() if k != 'summary'}
    if non_summary_updates:
        obj.summary = None 
    
    for k, v in updated_fields.items():
        setattr(obj, k, v)
    
    db.commit()
    db.refresh(obj)
    return obj


@app.get("/contracts/export")
def export_contracts():
    #changing the database schema requires the changing of this route aswell
    db = next(get_db())
    contracts = db.query(ContractORM).order_by(ContractORM.id).all()
    
    output = io.StringIO()
    
    output.write("ID,Title,Counterparty,Value,Start Date,End Date,Status,Notes,Summary\n")
    
    for c in contracts:
        title = csv_escape(c.title)
        counterparty = csv_escape(c.counterparty)
        value = str(c.value) if c.value else ""
        start_date = c.start_date or ""
        end_date = c.end_date or ""
        status = c.status or ""
        notes = csv_escape(c.notes)
        summary = csv_escape(c.summary)

        output.write(f"{c.id},{title},{counterparty},{value},{start_date},{end_date},{status},{notes},{summary}\n")

    csv_content = output.getvalue()
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=contracts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        }
    )

@app.post("/contracts/{contract_id}/summarize")
def generate_summary(contract_id: int):
    db = next(get_db())
    contract = db.query(ContractORM).get(contract_id)
    
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    
    # Build a description of the contract for the AI
    contract_description = f"""
Contract Details:
- Title: {contract.title}
- Counterparty: {contract.counterparty}
- Value: ${contract.value if contract.value else 'Not specified'}
- Start Date: {contract.start_date or 'Not specified'}
- End Date: {contract.end_date or 'Not specified'}
- Status: {contract.status}
- Notes: {contract.notes or 'None'}
"""
    
    key_to_use = OPENAI_API_KEY
    
    if not key_to_use:
        raise HTTPException(status_code=400, detail="No OpenAI API key available")
    
    try:
        # Initialize OpenAI client
        client = OpenAI(api_key=key_to_use)
        
        # Call OpenAI API
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful assistant that summarizes contract information concisely in 2-3 sentences."
                },
                {
                    "role": "user",
                    "content": f"Summarize this contract:\n\n{contract_description}"
                }
            ],
            max_tokens=150,
            temperature=0.7
        )
        
        # Extract summary from response
        summary = response.choices[0].message.content.strip()
        
        contract.summary = summary
        db.commit()
        db.refresh(contract)
        
        return {
            "id": contract.id,
            "summary": summary,
            "success": True
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OpenAI API error: {str(e)}")


#--actions--
scheduler = BackgroundScheduler()
#TODO: for production set argument hours to 24 and remove minutes = 1 so it run every day instead of every minute
scheduler.add_job(auto_expire_contracts, 'interval', minutes = 1) 
scheduler.start()

auto_expire_contracts()