import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai import errors
import json
from bs4 import BeautifulSoup
from database import get_unanalysed_emails, insert_job_application, mark_email_as_analysed
from database import mark_email_as_failed, mark_email_as_rejected
from email.utils import parsedate_to_datetime
from logger_setup import setup_logger
from local_analyser import analyse_email_content_local
from pyzmail import PyzMessage
from tqdm import tqdm

logger = setup_logger(__name__)
load_dotenv()

class QuotaExceededError(Exception):
    """Custom exception raised when the Gemini API quota is exceeded."""
    pass

def parse_raw_email(msg: PyzMessage):
    # Ensure raw_message is bytes
    # Use PyzMessage to parse the raw email bytes

    body = ""

    if msg.text_part:
        try:
            payload_content = msg.text_part.get_payload()
            if isinstance(payload_content, bytes):
                charset = msg.text_part.charset or "utf-8"
                body = payload_content.decode(charset, errors="replace")
            else:
                body = str(payload_content)
        except Exception as e:
            logger.warning(
                f"Could not get or decode text part payload: {e}",
                exc_info=True,
            )
            body = ""

    # If no plain text, tr HTML part and use BeautifulSoup
    if not body and msg.html_part:
        if msg.html_part:
            logger.debug(
                "No plain text part found, attempting to get HTML content."
            )
            try:
                payload_content = msg.html_part.get_payload()
                html_content = ""
                if isinstance(payload_content, bytes):
                    charset = msg.html_part.charset or "utf-8"
                    body = payload_content.decode(
                        charset, errors="replace"
                    )
                else:
                    html_content = str(payload_content)

                # Use BS4 to extract text from HTML
                soup = BeautifulSoup(html_content, 'html.parser')
                # Get text, seperate with space, strip whitespace
                body = soup.get_text(separator=' ',
                                     strip=True)
                logger.debug("Successfully extracted text from HTML")

            except Exception as e:
                logger.warning( f"Failed to decode HTML part payload: {e}",
                    exc_info=True,
                )
                body = ""

    # Fallback if body is still not a string after all atempts
    if not isinstance(body, str):
        logger.error(
            "Email body is still not a string after all decoding "
            "attempts. Attempting final cast."
        )
        if isinstance(body, bytes):
            body = body.decode("utf-8", errors="replace")
        else:
            body = str(body)

    return body

def analyse_email_content(email_text: str):
    """
    Core analysis function using the Gemini API.
    Raises QuotaExceededError if the API token/quota limit is reached.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.error("GOOGLE_API_KEY environment variable not set.")
        return None

    if (api_key.startswith("'") and api_key.endswith("'")) or \
       (api_key.startswith('"') and api_key.endswith('"')):
        api_key = api_key.strip("'\"")

    client = genai.Client(api_key=api_key)
    system_instruction = """
    You are an intelligent assistant that analyses job application emails.
    Your task is to extract the single, primary set of job application details.
    Identify one job role, one company name, one current status, and one URL link to the job application if present.
    If multiple roles are mentioned, choose the most prominent one that is the subject of the application.
    The status must be one of: 'Applied', 'Interview Scheduled', 'Rejected', 'Offer', 'Follow-up', 'Acknowledgement'.
    If a URL is not found, the "link" field should be null.
    Respond with only a single, valid JSON object with the keys "role", "company", "status", and "link".
    """
    

    prompt = f"Analyze the following email content:\n---\n{email_text}\n---"
    
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            config=types.GenerateContentConfig(
                system_instruction=system_instruction
            ),
            contents=prompt
        )
        return_value = json.loads(response.text)
        logger.info(return_value)
        return return_value
    except errors.APIError as e:
        # This specific exception is typically raised for quota/rate limit errors.
        logger.debug(f"Gemini API quota exceeded. Falling back to local model for analysis. Details: {e}")
        return_value = analyse_email_content_local(email_text)
        logger.info(return_value)

    except Exception as e:
        logger.error(f"Error calling Gemini API: {e}", exc_info=True)
        return None

def process_unanalysed_emails(db_conn):
    """
    Fetches unanalysed emails from the DB, processes them, and stores the results.
    """
    logger.info("--- Starting Analysis Stage ---")
    unanalysed_emails = get_unanalysed_emails(db_conn)

    if not unanalysed_emails:
        logger.info("No new emails to analyse.")
        return

    logger.info(f"Found {len(unanalysed_emails)} emails to analyse.")
    max_emails = os.getenv("EMAIL_FETCH_LIMIT")
    max_emails = int(max_emails) if max_emails else len(unanalysed_emails) 
    try:
        for email_uid, raw_message in tqdm(unanalysed_emails, desc="Analysing emails", unit="record"):
            max_emails -= 1
            if max_emails < 0:
                break

            logger.info(f"Processing email UID: {email_uid}...")
            
            msg = PyzMessage.factory(raw_message) 
            from_address = msg.get_addresses("from")[0][1]
            subject = msg.get_subject() or "No Subject"
            date = msg.get_decoded_header("date")
            email_body = parse_raw_email(msg)
            email_body = f"{from_address} {subject} {email_body}"

            if not email_body:
                logger.warning(f"Could not extract body for email UID {email_uid}. Marking as analysed.")
                mark_email_as_rejected(db_conn, email_uid)
                continue

            analysis = analyse_email_content(email_body)
            
            if analysis and analysis.get('role') and analysis.get('company'):
                logger.info(f"Analysis successful: Role='{analysis['role']}', Company='{analysis['company']}'")
                insert_job_application(
                    db_conn,
                    email_uid,
                    date,
                    analysis['role'],
                    analysis['company'],
                    analysis.get('link'),
                    analysis.get('status', 'Unknown')
                )
                mark_email_as_analysed(db_conn, email_uid)
            else:
                logger.warning(f"Analysis failed or did not return required fields for email UID {email_uid}.")
                mark_email_as_failed(db_conn, email_uid)


    except QuotaExceededError:
        # The error is already logged by analyse_email_content.
        # We catch it here to gracefully stop the loop.
        logger.warning("Halting the analysis process due to the API quota issue")
        return
    logger.info("--- Analysis Stage Finished ---")
