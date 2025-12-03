import os
import json
import tempfile
import pandas as pd
import google.generativeai as genai
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from groq import Groq
import edge_tts 
from thefuzz import process, fuzz

# Load API Keys
load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Configure APIs
genai.configure(api_key=GOOGLE_API_KEY)
groq_client = Groq(api_key=GROQ_API_KEY)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 1. ROBUST DATA LOADING ---
global_df = None
unique_cities = []
COL_MAP = {}

# City Aliases for robust search (Bangalore <-> Bengaluru, etc)
CITY_ALIASES = {
    "bangalore": ["bengaluru", "bangalore urban", "bangalore rural"],
    "bengaluru": ["bangalore", "bangalore urban", "bangalore rural"],
    "gurgaon": ["gurugram"],
    "gurugram": ["gurgaon"],
    "bombay": ["mumbai"],
    "mumbai": ["bombay", "mumbai suburban"],
    "calcutta": ["kolkata"],
    "kolkata": ["calcutta"],
    "madras": ["chennai"],
    "chennai": ["madras"],
    "new delhi": ["delhi", "delhi ncr"],
    "delhi": ["new delhi", "delhi ncr"]
}

def load_data(filepath="List of GIPSA Hospitals.csv"):
    global global_df, unique_cities, COL_MAP
    try:
        try:
            global_df = pd.read_csv(filepath, encoding='utf-8')
        except:
            global_df = pd.read_csv(filepath, encoding='ISO-8859-1')

        global_df.columns = [c.strip().lower() for c in global_df.columns]
        
        # Smart Column Mapping
        name_candidates = ['hospital name', 'hospital_name', 'name', 'provider name']
        city_candidates = ['city', 'city name', 'town', 'district']
        addr_candidates = ['address', 'hospital address', 'location', 'add']

        COL_MAP['name'] = next((c for c in name_candidates if c in global_df.columns), None)
        COL_MAP['city'] = next((c for c in city_candidates if c in global_df.columns), None)
        COL_MAP['addr'] = next((c for c in addr_candidates if c in global_df.columns), None)

        if not COL_MAP['name']: raise ValueError("No Hospital Name column found.")

        global_df.fillna("", inplace=True)
        
        # Create Search Text (Name + Address)
        global_df['search_text'] = (
            global_df[COL_MAP['name']].astype(str) + " " + 
            global_df[COL_MAP['addr']].astype(str)
        ).str.lower()

        if COL_MAP['city']:
            global_df['city_clean'] = global_df[COL_MAP['city']].astype(str).str.strip().str.title()
            unique_cities = global_df['city_clean'].unique().tolist()

        print(f"✅ Data loaded: {len(global_df)} rows. {len(unique_cities)} unique cities.")

    except Exception as e:
        print(f"⚠️ Error loading data: {e}")
        # Dummy Fallback
        data = {'hospital name': ['Manipal Hospital'], 'city': ['Bangalore'], 'address': ['Old Airport Road']}
        global_df = pd.DataFrame(data)
        COL_MAP = {'name': 'hospital name', 'city': 'city', 'addr': 'address'}
        global_df['city_clean'] = global_df['city']
        global_df['search_text'] = global_df['hospital name']
        unique_cities = ['Bangalore']

load_data()

# --- 2. TOOL DEFINITION ---
def search_hospitals(city: str, query: str = None):
    """
    Search for hospitals in the database.
    """
    if global_df is None: return "Error: Database not loaded."

    print(f"🔎 Search Request -> City: '{city}', Query: '{query}'")

    # 1. Resolve Aliases
    target_cities = [city]
    if city.lower() in CITY_ALIASES:
        target_cities.extend(CITY_ALIASES[city.lower()])

    # 2. Find Database Cities (Fuzzy Match)
    valid_cities = []
    for target in target_cities:
        matches = process.extract(target, unique_cities, scorer=fuzz.token_set_ratio, limit=10)
        valid_cities.extend([m[0] for m in matches if m[1] > 80])
    
    valid_cities = list(set(valid_cities))

    if valid_cities:
        subset_df = global_df[global_df['city_clean'].isin(valid_cities)]
    else:
        # Fallback: Search everything if city is ambiguous
        subset_df = global_df

    # 3. Keyword Search
    results = []
    if query:
        query_lower = query.lower()
        choices = subset_df['search_text'].tolist()
        matches = process.extract(query_lower, choices, scorer=fuzz.token_set_ratio, limit=5)
        best_indices = [choices.index(m[0]) for m in matches if m[1] > 60]
        matched_rows = subset_df.iloc[best_indices]
    else:
        matched_rows = subset_df.head(3)

    if matched_rows.empty:
        return "No hospitals found matching criteria."

    for _, row in matched_rows.iterrows():
        results.append({
            "name": row[COL_MAP['name']],
            "address": row[COL_MAP['addr']],
            "city": row[COL_MAP['city']]
        })

    return json.dumps(results)

# --- 3. AI CONFIGURATION ---

# The exact phrase required by the assignment
EXIT_PHRASE = "I'm sorry, I can't help with that. I am forwarding this to a human agent"

model = genai.GenerativeModel(
    model_name='gemini-2.0-flash', 
    tools=[search_hospitals], 
    system_instruction=f"""
    You are Loop AI, a dedicated assistant for finding hospitals in our network.
    
    YOUR SCOPE:
    1. Helping users find hospitals.
    2. Checking if a specific hospital is in the network.
    3. Providing hospital addresses.

    MANDATORY CITY CHECK:
    - You CANNOT search for hospitals without a city.
    - If the user's request does NOT contain a city name (e.g., "Show me hospitals", "Is there an Apollo hospital?"), you MUST ask: "Which city are you looking for?"
    - Do NOT call the 'search_hospitals' tool until the user provides a city.

    OUT OF SCOPE HANDLING:
    If the user asks about ANY topic outside of the above scope (e.g., medical advice, recipes, coding, weather, politics, or general chit-chat that isn't a greeting), you MUST:
    1. Stop immediately.
    2. Respond with EXACTLY this phrase: "{EXIT_PHRASE}"
    3. Do not add any other text.

    RULES:
    - Keep answers conversational and under 2 sentences.
    - Give addresses only if the user asks for them.
    """
)

sessions = {}

# --- 4. HELPER FUNCTIONS ---
async def transcribe_audio(audio_bytes):
    try:
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name
        
        with open(tmp_path, "rb") as file:
            transcription = groq_client.audio.transcriptions.create(
                file=(tmp_path, file.read()),
                model="whisper-large-v3-turbo",
                response_format="json"
            )
        os.remove(tmp_path)
        return transcription.text
    except Exception as e:
        print(f"Transcription Error: {e}")
        return ""

async def text_to_speech_stream(text):
    communicate = edge_tts.Communicate(text, "en-US-AriaNeural")
    audio_stream = b""
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_stream += chunk["data"]
    return audio_stream

# --- 5. ENDPOINTS ---

@app.get("/greet")
async def greet():
    intro_text = "Hello! I am Loop AI. Which city are you looking for?"
    mp3_bytes = await text_to_speech_stream(intro_text)
    return StreamingResponse(iter([mp3_bytes]), media_type="audio/mpeg")

@app.post("/talk")
async def talk(file: UploadFile = File(...), session_id: str = Form(...)):
    audio_bytes = await file.read()
    user_text = await transcribe_audio(audio_bytes)
    print(f"🗣️ User ({session_id}): {user_text}")

    if not user_text:
        return {"error": "No speech detected"}

    # Initialize session if not exists
    if session_id not in sessions:
        sessions[session_id] = model.start_chat(enable_automatic_function_calling=True)
    
    chat = sessions[session_id]
    
    try:
        response = chat.send_message(user_text)
        ai_text = response.text
    except Exception as e:
        print(f"❌ Logic Error: {e}")
        ai_text = "I'm having trouble connecting to the database."

    print(f"🤖 AI: {ai_text}")

    # --- BROWNIE POINT LOGIC: END INTERACTION ---
    # Check if the AI returned the exact exit phrase
    if EXIT_PHRASE in ai_text:
        print(f"🚫 Out of scope detected for session {session_id}. Ending interaction.")
        # Remove session to effectively "end" the conversation context on the server
        if session_id in sessions:
            del sessions[session_id]
        
        # We still send the audio so the user hears the polite rejection
    
    mp3_bytes = await text_to_speech_stream(ai_text)
    return StreamingResponse(iter([mp3_bytes]), media_type="audio/mpeg")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)