import imaplib
import os
import sys
from dotenv import load_dotenv
from logger_setup import setup_logger

# Enable verbose output from imaplib for raw protocol details
imaplib.Debug = 4

logger = setup_logger(__name__)

def main():
    """
    Connects to an IMAP server with full debugging enabled to diagnose connection issues.
    """
    load_dotenv()

    server = os.getenv("IMAP_SERVER")
    username = os.getenv("EMAIL_ADDRESS")
    password = os.getenv("EMAIL_PASSWORD")

    logger.info("--- IMAP Deep Dive Diagnostic Tool ---")
    logger.info(f"Attempting to connect to '{server}' as '{username}'...")
    logger.info("NOTE: The following output is the raw IMAP conversation. Look for errors related to AUTHENTICATE, TLS, or CAPABILITY.")
    logger.info("-" * 35)

    if not all([server, username, password]):
        logger.error("IMAP_SERVER, EMAIL_ADDRESS, or EMAIL_PASSWORD not found in .env file.")
        sys.exit(1)

    try:
        # Connect to the server over SSL
        with imaplib.IMAP4_SSL(server) as client:
            logger.info("--- Connection Successful ---")
            logger.info(f"Server capabilities: {client.capabilities}")
            
            logger.info("--- Attempting Login ---")
            # Try to login
            return_code, response = client.login(username, password)
            logger.info(f"Login Response Code: {return_code}")
            logger.info(f"Server Response: {response}")

            if return_code == 'OK':
                logger.info("--- LOGIN SUCCESSFUL! ---")
                logger.info("Your credentials and connection settings are correct.")
                client.logout()
            else:
                logger.warning("--- LOGIN FAILED ---")
                logger.warning("The server rejected the login, but the connection was established.")

    except imaplib.IMAP4.error as e:
        logger.error("--- IMAP CONNECTION ERROR ---", exc_info=True)
        logger.error("This often indicates an issue with the server address, port, or a network block (firewall).")
    except Exception as e:
        logger.critical("--- UNEXPECTED ERROR ---", exc_info=True)
        logger.critical("Please check the full debug output above for clues.")

if __name__ == "__main__":
    main()
