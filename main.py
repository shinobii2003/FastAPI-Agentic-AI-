from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
import models
from database import engine, SessionLocal
from passlib.context import CryptContext

# jwt
from jose import JWTError, jwt
from datetime import datetime, timedelta
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

# ai
from groq import Groq
import json

app = FastAPI()

models.Base.metadata.create_all(bind=engine)

# ---------------- DB ----------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---------------- PASSWORD ----------------
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str):
    return pwd_context.hash(password)

def verify_password(plain, hashed):
    return pwd_context.verify(plain, hashed)

# ---------------- JWT ----------------
SECRET_KEY = "key"
ALGORITHM = "--"

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

def create_token(data: dict):
    return jwt.encode(data, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
    except:
        raise HTTPException(401, "Invalid token")

    user = db.query(models.User).filter(models.User.email == email).first()
    if not user:
        raise HTTPException(404, "User not found")

    return user

# ---------------- SCHEMAS ----------------
class UserCreate(BaseModel):
    email: EmailStr
    password: str

class AIQuery(BaseModel):
    query: str

# ---------------- AUTH ----------------

@app.post("/signup")
def signup(user: UserCreate, db: Session = Depends(get_db)):
    new_user = models.User(
        email=user.email,
        password=hash_password(user.password)
    )
    db.add(new_user)
    db.commit()
    return {"message": "User created"}

@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == form.username).first()

    if not user or not verify_password(form.password, user.password):
        raise HTTPException(400, "Invalid credentials")

    token = create_token({"sub": user.email})
    return {"access_token": token, "token_type": "bearer"}

# ---------------- SINGLE CRUD LOGIC ----------------

def handle_crud(action, data, db, user):

    # CREATE
    if action == "create":
        student = models.Student(
            name=data.get("name"),
            age=data.get("age"),
            course=data.get("course"),
            user_id=user.id
        )
        db.add(student)
        db.commit()
        db.refresh(student)
        return student

    # READ
    elif action == "read":
        return db.query(models.Student).filter(
            models.Student.user_id == user.id
        ).all()

    # UPDATE
    elif action == "update":
        student_id = data.get("id")
        
        if not student_id:
            return {"error": "ID required"}

        student = db.query(models.Student).filter(
            models.Student.id == student_id,
            models.Student.user_id == user.id
        ).first()
        
        if not student:
            return {"error": "Student not found"}

    # partial update
    # 
        if "name" in data:
            student.name = data["name"]

        if "age" in data:
            student.age = data["age"]

        if "course" in data:
            student.course = data["course"]
            
        db.commit()
        db.refresh(student)
        
        return student

    # DELETE
    elif action == "delete":
        student = db.query(models.Student).filter(
            models.Student.id == data["id"],
            models.Student.user_id == user.id
        ).first()

        if not student:
            raise HTTPException(404, "Not found")

        db.delete(student)
        db.commit()
        return {"message": "Deleted"}

    else:
        return {"error": "Invalid action"}

# ---------------- AI AGENT ----------------

client = Groq(api_key="grok app key ")

@app.post("/ai-agent")
def ai_agent(ai: AIQuery, db: Session = Depends(get_db), user = Depends(get_current_user)):

    response = client.chat.completions.create(
        messages=[
            {
                "role": "system",
                "content": """
You are an AI agent.

Convert user query into JSON:
{"action": "...", "data": {...}}

Actions:
create, read, update, delete
"""
            },
            {"role": "user", "content": ai.query}
        ],
        model="llama-3.1-8b-instant"
    )

    ai_output = response.choices[0].message.content

    # clean JSON
    cleaned = ai_output.strip()
    if "{" in cleaned:
        cleaned = cleaned[cleaned.index("{"): cleaned.rindex("}") + 1]

    try:
        parsed = json.loads(cleaned)
    except Exception as e:
        return {"error": "AI failed", "raw": ai_output}

    action = parsed.get("action")
    data = parsed.get("data", {})

    # 🔥 SINGLE ENTRY POINT
    return handle_crud(action, data, db, user)