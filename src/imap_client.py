import email
import socket
from imapclient import IMAPClient
from imapclient.exceptions import IMAPClientError, LoginError
from database import get_folder_sync_state, update_folder_sync_state, insert_email, clear_emails_for_folder
from pyzmail import PyzMessage
from logger_setup import setup_logger
from tqdm import tqdm

logger = setup_logger(__name__)

def sync_emails(db_conn, server, username, password, mailbox, source):
    """
    Synchronizes emails from a mailbox to the local database, fetching only new messages.
    """
    try:
        with IMAPClient(server) as client:
            client.login(username, password)

            if not client.folder_exists(mailbox):
                logger.error(f"Mailbox '{mailbox}' does not exist.")
                return

            folder_status = client.select_folder(mailbox, readonly=True)
            # current_uid_validity = folder_status[b'UIDVALIDITY']
            current_uid_validity = folder_status[b'UIDVALIDITY'] 
            
            last_synced_uid, stored_uid_validity = get_folder_sync_state(db_conn, source, mailbox)

            # If UIDVALIDITY has changed, the mailbox state is different. Resync needed.
            if current_uid_validity != stored_uid_validity:
                clear_emails_for_folder(db_conn, source, mailbox)
                last_synced_uid = 0 # Force fetch from the beginning
            
            # Search for messages with a UID greater than the last one we synced
            search_criteria_str = f"'UID', '{last_synced_uid+1}:*'" if last_synced_uid > 0 else 'ALL'

            message_uids = []
            # --- Robust UID Search ---
            # This logic handles multiple versions of IMAPClient. Version 3.0.0 introduced
            # a dedicated uid_search(), which is preferred. Older versions used a different pattern.
            # We try the modern method first and fall back to the legacy one if it fails.
            try:
                # Modern method (IMAPClient >= 3.0.0)
                message_uids = client.search([search_criteria_str])
                logger.debug(f"Using modern 'uid_search' method. Found {len(message_uids)} new email(s).")
            except AttributeError:
                # Fallback for older versions (e.g., IMAPClient 2.x)
                logger.warning("Current 'IMAPClient' version is outdated, falling back to legacy search method. Consider running 'make prune' to fix your environment.")
                message_uids = client.uid('search', search_criteria_str.encode())
                logger.debug(f"Using legacy 'uid(\"search\", ...)' method. Found {len(message_uids)} new email(s).")

            if not message_uids:
                logger.info("No new emails to sync.")
                # Still update state in case UIDVALIDITY was the only thing that changed
                update_folder_sync_state(db_conn, source, mailbox, last_synced_uid, current_uid_validity)
                return

            logger.info(f"Fetching {len(message_uids)} new emails to sync.")
            
            # Fetch envelope and the full message body using UIDs.
            # The response dict will be keyed by UID.
            response = client.fetch(message_uids, ["ENVELOPE", "RFC822"])

            latest_uid = last_synced_uid
            # The keys of the response are the UIDs.
            for uid, data in tqdm(response.items(), desc="Syncing emails", unit="email"):
                envelope = data[b'ENVELOPE']
                raw_message_bytes = data[b'RFC822']

                # Use PyzMessage to parse the raw email bytes
                msg = PyzMessage.factory(raw_message_bytes)

                # Extract sender and subject using PyzMessage's properties
                # PyzMessage handles decoding headers automatically
                from_addr = msg.get_addresses("from")[0][1]
                subject = msg.get_subject() or "No Subject"

                # Get envelope for other details
                # (though pyzmail often handles most)
                # envelope = message_data.get(b'ENVELOPE')
                # Can be parse further if needed
                date = msg.get_decoded_header("date")
                # body = self._get_email_body(msg)

                insert_email(db_conn, uid, from_addr, date, subject, raw_message_bytes, mailbox, source)
                
                if uid > latest_uid:
                    latest_uid = uid

            # Update the sync state with the latest UID we've processed
            update_folder_sync_state(db_conn, source, mailbox, latest_uid, current_uid_validity)
            logger.info(f"Sync complete. Last UID processed: {latest_uid}")

    except LoginError as e:
        logger.error(f"Authentication failed: {e}", exc_info=True)
    except (IMAPClientError, socket.error) as e:
        logger.error(f"IMAP connection error: {e}", exc_info=True)
    

