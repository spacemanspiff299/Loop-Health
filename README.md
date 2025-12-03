# 🏥 Loop AI Hospital Assistant

A voice-enabled AI assistant designed to help users locate GIPSA network hospitals. This application combines **FastAPI**, **Google Gemini (LLM)**, **Groq (Whisper STT)**, and **Edge TTS** to create a seamless, conversational voice interface.

## 🚀 Overview

Loop AI allows users to speak naturally to find hospitals in specific cities. It employs **Function Calling** to query a CSV dataset and uses **Fuzzy Matching** to handle typos and city aliases (e.g., understanding that "Bombay" means "Mumbai").

The system includes strict guardrails to ensure the AI remains on-topic, rejecting queries unrelated to hospital searches (e.g., politics, coding, general chatter).

## ✨ Key Features

-   **🎙️ Voice-to-Voice Interface:**
    -   **STT:** Real-time speech transcription using **Groq (Whisper Large v3)**.
    -   **TTS:** Natural-sounding speech synthesis using **Edge TTS**.
-   **🧠 Intelligent Search:**
    -   **LLM Powered:** Uses **Google Gemini 2.0 Flash** for natural conversation and intent detection.
    -   **Tool Use:** The AI autonomously decides when to search the database based on user input.
    -   **Robust Data Handling:** Handles messy CSV data, column mapping, and fuzzy text matching (`thefuzz`) to find hospitals even with partial names.
-   **🏙️ City Awareness:**
    -   Includes a dictionary of city aliases (e.g., Gurgaon ↔ Gurugram, Calcutta ↔ Kolkata).
    -   Enforces a "City First" logic: The AI will not search until a city is provided.
-   **🛡️ Guardrails (Brownie Points Logic):**
    -   Strictly scoped to hospital queries.
    -   Automatically detects out-of-scope topics and ends the session with a polite exit phrase.
-   **🌐 Modern Stack:**
    -   Backend: **FastAPI** (Async).
    -   Frontend: Pure **HTML/JS** (No frameworks required).

## 🛠️ Tech Stack

-   **Language:** Python 3.9+
-   **Framework:** FastAPI / Uvicorn
-   **AI Models:**
    -   LLM: Google Gemini (`gemini-2.0-flash`)
    -   Transcriber: Groq (`whisper-large-v3-turbo`)
-   **Data Processing:** Pandas, TheFuzz
-   **Audio:** Edge-TTS

## 📋 Prerequisites

Before running the project, ensure you have:

1.  **Python Installed**
2.  **API Keys:**
    -   [Google AI Studio Key](https://aistudio.google.com/) (for Gemini)
    -   [Groq Cloud Key](https://console.groq.com/) (for Whisper)
3.  **Hospital Data:** A CSV file named `List of GIPSA Hospitals.csv` in the root directory.

## ⚙️ Installation

1.  **Clone the repository** (or save the files provided):
    ```bash
    mkdir loop-ai-assistant
    cd loop-ai-assistant
    ```

2.  **Create a virtual environment:**
    ```bash
    python -m venv venv
    # Windows
    venv\Scripts\activate
    # Mac/Linux
    source venv/bin/activate
    ```

3.  **Install dependencies:**
    Create a `requirements.txt` file or run:
    ```bash
    pip install fastapi uvicorn pandas google-generativeai groq edge-tts thefuzz python-dotenv python-multipart
    ```

4.  **Configure Environment Variables:**
    Create a `.env` file in the root directory and add your keys:
    ```env
    GOOGLE_API_KEY=your_google_api_key_here
    GROQ_API_KEY=your_groq_api_key_here
    ```

## 🏃‍♂️ Usage

1.  **Start the Backend Server:**
    Save the Python code as `main.py` and run:
    ```bash
    python main.py
    # Or explicitly with uvicorn:
    # uvicorn main:app --host 0.0.0.0 --port 5000 --reload
    ```
    *You should see "✅ Data loaded" in the console.*

2.  **Launch the Frontend:**
    Save the HTML code as `index.html`. Open this file directly in your browser.

3.  **Interact:**
    -   Click **"Start Conversation"**.
    -   The AI will greet you.
    -   Click the **Microphone** icon to speak.
    -   *Example Query:* "Are there any Apollo hospitals in Bangalore?"

## 📂 Project Structure

```text
loop-ai-assistant/
│
├── main.py                     # FastAPI Backend & AI Logic
├── index.html                  # Frontend Interface
├── List of GIPSA Hospitals.csv # Data Source (Required)
├── .env                        # API Keys (Not committed)
└── README.md                   # Documentation
```