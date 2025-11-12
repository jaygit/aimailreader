import os
import argparse
from dotenv import load_dotenv
from imap_client import sync_emails
from gemini_analyser import process_unanalysed_emails
from database import setup_database
from logger_setup import setup_logger

load_dotenv()
logger = setup_logger(__name__)

def main():
    # --- Command-Line Argument Parsing ---
    parser = argparse.ArgumentParser(description="Job Application Email Analyzer")
    parser.add_argument("--sync", action="store_true", help="Run only the email synchronization process.")
    parser.add_argument("--analyse", action="store_true", help="Run only the email analysis process.")
    parser.add_argument("--folder", type=str, help="Specify the mailbox folder to sync (overrides .env).")
    parser.add_argument("--source", type=str, help="Specify the email source profile to use (e.g., 'Gmail', 'Yahoo').")
    args = parser.parse_args()

    run_sync = args.sync
    run_analyse = args.analyse
    if not run_sync and not run_analyse:
        logger.info("No specific stage selected, running full pipeline (sync and analyse).")
        run_sync = True
        run_analyse = False

    # --- Configuration Loading & Validation ---
    logger.info("--- Loading Configuration ---")

    # 1. Determine the source profile to use
    source_name = args.source or os.getenv("EMAIL_SOURCE")
    if not source_name:
        logger.critical("Email source not specified. Please set EMAIL_SOURCE in .env or use the --source argument.")
        return
    
    logger.info(f"Using source profile: '{source_name}'")

    # 2. Dynamically load settings based on the source profile name
    source_prefix = source_name.upper()
    imap_server = os.getenv(f"{source_prefix}_IMAP_SERVER")
    email_address = os.getenv(f"{source_prefix}_EMAIL_ADDRESS")
    password = os.getenv(f"{source_prefix}_EMAIL_PASSWORD")

    # 3. Validate the loaded configuration
    config_valid = True
    if not imap_server:
        logger.error(f"'{source_prefix}_IMAP_SERVER' not found in .env for source '{source_name}'.")
        config_valid = False
    if not email_address:
        logger.error(f"'{source_prefix}_EMAIL_ADDRESS' not found in .env for source '{source_name}'.")
        config_valid = False
    if not password:
        logger.error(f"'{source_prefix}_EMAIL_PASSWORD' not found in .env for source '{source_name}'.")
        config_valid = False

    if not config_valid:
        logger.critical("Configuration is incomplete for the selected source. Please check your .env file. Exiting.")
        return

    # Mailbox can still be overridden by command line, falling back to .env setting
    mailbox = args.folder or os.getenv("MAILBOX", "JobApplications")

    logger.info(f"Source: {source_name}, Mailbox: {mailbox}")
    logger.info(f"IMAP Server: {imap_server}")
    logger.info(f"Email Address: {email_address}")
    logger.info("Email Password: [Loaded]")
    logger.info("-----------------------------")

    # Setup database
    db_conn = setup_database()
    if not db_conn:
        logger.critical("Failed to initialize database. Exiting.")
        return

    # --- STAGE 1: Sync Emails ---
    if run_sync:
        logger.info("--- Starting Sync Stage ---")
        sync_emails(db_conn, imap_server, email_address, password, mailbox, source_name)
        logger.info("--- Sync Stage Finished ---")

    # --- STAGE 2: Analyze Synced Emails ---
    if run_analyse:
        process_unanalysed_emails(db_conn)

    db_conn.close()
    logger.info("Process finished.")

if __name__ == "__main__":
    main()
