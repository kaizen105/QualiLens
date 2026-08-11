import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# Custom Exception for LLM errors
class LLMCallError(Exception):
    """
    Raised when the Groq API call fails (e.g., rate limit, invalid key, network error).
    
    Why a custom exception?
    Instead of letting the graph crash unhandled and returning a 500 error to the user,
    by raising a specific exception, our graph nodes (or API endpoints) can catch it 
    and return a graceful error message (e.g. "Sorry, our AI service is currently busy. 
    Please try again.").
    """
    pass

# Initialize the Groq client
# It automatically reads the GROQ_API_KEY environment variable if not passed explicitly.
try:
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
except Exception as e:
    # Handle the case where the SDK fails to initialize (e.g. missing API key)
    print(f"Warning: Groq client failed to initialize: {e}")
    client = None

def call_llm(prompt: str, model: str = "llama-3.1-8b-instant", fallback_model: str = "llama-3.3-70b-versatile") -> str:
    """
    Wrapper for calling the Groq API.
    
    What it does:
    Takes a raw string prompt, sends it to the specified model, and returns the string response.
    
    Args:
        prompt: The fully constructed string prompt.
        model: Primary model to use (fast, efficient).
        fallback_model: Model to use if the primary model fails or isn't capable enough.
    
    Returns:
        The text content of the LLM's response.
    """
    if not client:
        raise LLMCallError("Groq client is not initialized. Check your GROQ_API_KEY.")

    try:
        response = client.chat.completions.create(
            messages=[
                {"role": "user", "content": prompt}
            ],
            model=model,
            # We might want to adjust temperature later for extraction vs chat
            temperature=0.0 
        )
        return response.choices[0].message.content
        
    except Exception as e:
        # Wrap any network, rate limit, or auth errors from the groq SDK
        raise LLMCallError(f"Failed to communicate with LLM provider: {str(e)}")
