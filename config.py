import os
from groq import Groq
from dotenv import load_dotenv

# Load .env
load_dotenv()

# Get API key
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not found in .env")

# Initialize Groq client
client = Groq(api_key=GROQ_API_KEY)

# 🔥 BEST MODEL (fast + low tokens)
MODEL_NAME = "llama-3.1-8b-instant"

def generate_response(prompt, temperature=0.4):
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=temperature,
            max_tokens=800
        )

        return response.choices[0].message.content

    except Exception as e:
        print("Groq error:", e)
        raise RuntimeError("Groq API failed")