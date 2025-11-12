import os
import json
import requests
from logger_setup import setup_logger

logger = setup_logger(__name__)

# Default URL for the Ollama service, can be overridden by an environment variable
OLLAMA_URL = os.getenv("LOCAL_MODEL_URL", "http://ollama:11434/api/generate")
# The model to use with Ollama. Recommend a small, fast model.
OLLAMA_MODEL = os.getenv("LOCAL_MODEL_NAME", "phi3")

def analyse_email_content_local(email_text: str):
    """
    Analysis function using a local LLM via Ollama.
    """
    logger.info(f"Attempting analysis with local model '{OLLAMA_MODEL}' at {OLLAMA_URL}...")

    prompt = f"""
    Analyse the job application email below. Extract the job role, company name, current status, and a URL link if present.
    The status must be one of: 'Applied', 'Interview Scheduled', 'Rejected', 'Offer', 'Follow-up', 'Acknowledgement'.
    If a URL is not found, the "link" field should be null.
    Respond with ONLY a valid JSON object with keys "role", "company", "status", and "link". Do not include any other text, greetings, or explanations.

    Email Content:
    ---
    {email_text}
    ---

    JSON Response:
    """


    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,  # We want the full response at once
        "format": "json"  # Instruct Ollama to ensure the output is valid JSON
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=120) # 120-second timeout
        response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)

        # The response from Ollama with format="json" is a JSON object where 'response' key contains the JSON string.
        response_data = response.json()
        json_string = response_data.get("response", "{}")

        # Parse the JSON string from the model's response
        analysis_result = json.loads(json_string)
        logger.info("Successfully analysed email with local model.")
        return analysis_result

    except requests.exceptions.RequestException as e:
        logger.error(f"Could not connect to local model at {OLLAMA_URL}. Is the Ollama container running? Error: {e}")
        return None
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON from local model response. Raw response: '{response.text}'. Error: {e}")
        return None
    except Exception as e:
        logger.error(f"An unexpected error occurred while using the local model: {e}", exc_info=True)
        return None
