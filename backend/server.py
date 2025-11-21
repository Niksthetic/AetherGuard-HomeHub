from fastapi import FastAPI, APIRouter, HTTPException, WebSocket, WebSocketDisconnect, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import asyncio
import random
import bcrypt
import jwt

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
SECRET_KEY = os.environ.get('JWT_SECRET', 'aetherguard-secret-key-2025')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")
security = HTTPBearer()

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass

manager = ConnectionManager()

# Models
class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    email: str
    password_hash: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class UserLogin(BaseModel):
    email: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: dict

class SensorData(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    gas_level: float
    rain_detected: bool
    temperature: float
    humidity: float
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class DeviceStatus(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    led_status: bool
    fan_status: bool
    fan_speed: int = 0  # 0-100
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class DeviceControl(BaseModel):
    device: str  # "led" or "fan"
    status: bool
    speed: Optional[int] = None

class Alert(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str  # "gas" or "rain"
    message: str
    severity: str  # "high", "medium", "low"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ActivityLog(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    action: str
    details: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Weather(BaseModel):
    temperature: float
    condition: str
    humidity: float
    wind_speed: float

# Helper Functions
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

# Authentication Routes
@api_router.post("/auth/register", response_model=Token)
async def register(user_data: UserCreate):
    # Check if user exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Hash password
    password_hash = bcrypt.hashpw(user_data.password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    # Create user
    user = User(
        username=user_data.username,
        email=user_data.email,
        password_hash=password_hash
    )
    
    doc = user.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.users.insert_one(doc)
    
    # Log activity
    await log_activity(f"User {user.username} registered", "New user registration")
    
    # Create token
    access_token = create_access_token({"sub": user.email, "id": user.id})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {"id": user.id, "username": user.username, "email": user.email}
    }

@api_router.post("/auth/login", response_model=Token)
async def login(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Verify password
    if not bcrypt.checkpw(credentials.password.encode('utf-8'), user['password_hash'].encode('utf-8')):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Log activity
    await log_activity(f"User {user['username']} logged in", "User login")
    
    # Create token
    access_token = create_access_token({"sub": user['email'], "id": user['id']})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {"id": user['id'], "username": user['username'], "email": user['email']}
    }

# Sensor Routes
@api_router.get("/sensor/current")
async def get_current_sensor_data(user=Depends(verify_token)):
    sensor = await db.sensors.find_one({}, {"_id": 0}, sort=[("timestamp", -1)])
    if not sensor:
        # Return default values if no data
        return {
            "gas_level": 150.0,
            "rain_detected": False,
            "temperature": 24.5,
            "humidity": 55.0,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    return sensor

@api_router.get("/sensor/history")
async def get_sensor_history(user=Depends(verify_token)):
    sensors = await db.sensors.find({}, {"_id": 0}).sort("timestamp", -1).limit(50).to_list(50)
    return sensors

# Device Control Routes
@api_router.get("/device/status")
async def get_device_status(user=Depends(verify_token)):
    device = await db.devices.find_one({}, {"_id": 0}, sort=[("timestamp", -1)])
    if not device:
        return {
            "led_status": False,
            "fan_status": False,
            "fan_speed": 0,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    return device

@api_router.post("/device/control")
async def control_device(control: DeviceControl, user=Depends(verify_token)):
    # Get current status
    current = await db.devices.find_one({}, sort=[("timestamp", -1)])
    
    device_status = DeviceStatus(
        led_status=current['led_status'] if current else False,
        fan_status=current['fan_status'] if current else False,
        fan_speed=current['fan_speed'] if current else 0
    )
    
    # Update based on control
    if control.device == "led":
        device_status.led_status = control.status
        action = "LED turned ON" if control.status else "LED turned OFF"
    elif control.device == "fan":
        device_status.fan_status = control.status
        if control.speed is not None:
            device_status.fan_speed = control.speed
            action = f"Fan turned {'ON' if control.status else 'OFF'} at {control.speed}% speed"
        else:
            action = "Fan turned ON" if control.status else "Fan turned OFF"
    
    # Save to database
    doc = device_status.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    await db.devices.insert_one(doc)
    
    # Log activity
    await log_activity(action, f"Device control: {control.device}")
    
    # Broadcast to all connected clients
    await manager.broadcast({
        "type": "device_update",
        "data": doc
    })
    
    return device_status

# Alert Routes
@api_router.get("/alerts")
async def get_alerts(user=Depends(verify_token)):
    alerts = await db.alerts.find({}, {"_id": 0}).sort("timestamp", -1).limit(20).to_list(20)
    return alerts

# Activity Logs
@api_router.get("/logs")
async def get_activity_logs(user=Depends(verify_token)):
    logs = await db.activity_logs.find({}, {"_id": 0}).sort("timestamp", -1).limit(50).to_list(50)
    return logs

async def log_activity(action: str, details: str):
    log = ActivityLog(action=action, details=details)
    doc = log.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    await db.activity_logs.insert_one(doc)

# Mock Weather API
@api_router.get("/weather")
async def get_weather(user=Depends(verify_token)):
    # Mock weather data
    conditions = ["Sunny", "Cloudy", "Partly Cloudy", "Rainy", "Clear"]
    return Weather(
        temperature=round(random.uniform(20, 35), 1),
        condition=random.choice(conditions),
        humidity=round(random.uniform(40, 80), 1),
        wind_speed=round(random.uniform(5, 25), 1)
    )

# WebSocket endpoint
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive and send updates
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# Background task for sensor simulation
async def simulate_sensors():
    while True:
        # Simulate sensor readings
        gas_level = round(random.uniform(50, 400), 1)
        rain_detected = random.choice([True, False]) if random.random() > 0.7 else False
        
        sensor_data = SensorData(
            gas_level=gas_level,
            rain_detected=rain_detected,
            temperature=round(random.uniform(20, 35), 1),
            humidity=round(random.uniform(40, 80), 1)
        )
        
        doc = sensor_data.model_dump()
        doc['timestamp'] = doc['timestamp'].isoformat()
        await db.sensors.insert_one(doc)
        
        # Check for alerts
        if gas_level > 300:
            alert = Alert(
                type="gas",
                message=f"Gas leak detected! Level: {gas_level}",
                severity="high"
            )
            alert_doc = alert.model_dump()
            alert_doc['timestamp'] = alert_doc['timestamp'].isoformat()
            await db.alerts.insert_one(alert_doc)
            
            await log_activity("Gas leak detected", f"Gas level: {gas_level}")
            
            # Broadcast alert
            await manager.broadcast({
                "type": "alert",
                "alert_type": "gas",
                "data": alert_doc
            })
        
        if rain_detected:
            alert = Alert(
                type="rain",
                message="Rain detected!",
                severity="medium"
            )
            alert_doc = alert.model_dump()
            alert_doc['timestamp'] = alert_doc['timestamp'].isoformat()
            await db.alerts.insert_one(alert_doc)
            
            await log_activity("Rain detected", "Rain sensor triggered")
            
            # Broadcast alert
            await manager.broadcast({
                "type": "alert",
                "alert_type": "rain",
                "data": alert_doc
            })
        
        # Broadcast sensor data
        await manager.broadcast({
            "type": "sensor_update",
            "data": doc
        })
        
        await asyncio.sleep(5)  # Update every 5 seconds

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(simulate_sensors())

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)
