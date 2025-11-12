from imapclient import IMAPClient
from pyzmail import PyzMessage
from logger_config import logger
from bs4 import BeautifulSoup  # Import BeautifulSoup


class MailClient:
    """
    A class to handle IMAP operations for Mail using IMAPClient.
    Provides methods to connect, fetch unread emails, and get summaries.
    """

    def __init__(self, imap_server, email_address, app_password):
        """
        Initializes the MailHandler with IMAP server details and
        credentials.
        """
        if not all([imap_server, email_address, app_password]):
            logger.error(
                "IMAP Server, email address, or app password is empty."
            )
            raise ValueError(
                "IMAP server, email address, and app password cannot be empty."
            )
        self.imap_server = imap_server
        self.email_address = email_address
        self.app_password = app_password
        self.client = None  # IMAPClient object will be stored here
        self.folder_name = "INBOX"

    def connect_and_login(self):
        """
        Establishes a secure IMAP connection to the Yahoo Mail server and logs
        in.
        Returns True on successful connection and login, False otherwise.
        """
        logger.info(f"Attempting to connect to {self.imap_server}...")
        try:
            # Use IMAPClient for a secure (encrypted connection
            self.client = IMAPClient(self.imap_server, use_uid=True, ssl=True,
                                     port=993)
            # Log in to the Yahoo Mail account using the app password
            self.client.login(self.email_address, self.app_password)
            logger.info("Successfully connected and logged in as "
                        f" {self.email_address}")
            # Select INBOX by default
            self.client.select_folder(self.folder_name)
            logger.info(f"Selected {self.folder_name} folder.")
        except IMAPClient.Error as e:
            logger.error(f"IMAP connect or login error: {e}",
                         exc_info=True)
            self.client = None  # Ensure client object is None on failure
            return False
        except Exception as e:
            logger.critical(
                f"An unexpected critical error occured during connection: {e}",
                exc_info=True,
            )
            self.client = None
            return False
        finally:
            return True

    def select_folder(self, folder_name):
        if not self.client:
            self.connect_and_login()  # Reconnect if connection lost
        try:
            self.client.select_folder(folder_name)
            logger.info(f"Selected folder: {folder_name}")
            self.folder_name = folder_name
        except Exception as e:
            logger.error(f"Failed to select '{self.folder_name}': {e}",
                         exc_info=True)
            raise

    def fetch_latest_uids(self, last_uid, last_uid_validity):
        if not self.client:
            logger.error("IMAP client not in a valid state to fetch UIDs ")
            self.connect_and_login()
            self.select_folder(self.folder_name)

        current_uid_validity, uid_next = \
            self.get_folder_status(self.folder_name)

        logger.debug(f"current_uid_validity: {current_uid_validity} \n"
                     f"uid_next: {uid_next} \n"
                     f"last_uid_validity: {last_uid_validity} \n"
                     f"last_uid: {last_uid} \n")

        uids = []
        if last_uid == 0 or current_uid_validity != last_uid_validity:
            # Full resync: Fetch all UIDs
            logger.info(f"Performing full sync for {self.folder_name}."
                        " UIDVALIDITY changed or first sync.")
            uids = self.client.search(['ALL'])
        elif uid_next > last_uid + 1:
            # Incremental sync: Fetch UIDs greater than last_uid
            logger.info(f"Performing incremental sync for "
                        f"{self.folder_name} since UID {last_uid}.")
            # THe IMAP 'UID X:*' search command gets UIDs from X to the
            # highest.
            # We want UIDs *after* last_uid, so we search from last_uid + 1.
            uids = self.client.search(['UID', f'{last_uid+1}:*'])
        else:
            logger.info(f"No new UIDs found in {self.folder_name} since"
                        f" UID {last_uid}")
        # ensure UIDs are sorted if not already
        uids.sort()
        return current_uid_validity, uids

    def folders(self):
        """
        Get server level mail folders
        """
        if self.client is None:
            if not self.connect:
                return False

        # Get list of mailboxes (folders)
        # The client.list_folders() method return tuples: (flags, delimeter,
        # name)
        folders = []
        try:
            for flags, delimiter, name in self.client.list_folders():
                # Filter out system folders that might not be relevant for
                # users. Avoid folders that can't be selected
                if '\\Noselect' not in flags:
                    folders.append(name)
            return sorted(folders)
        except IMAPClient.Error as e:
            logger.error(f"Failure with IMAP : {e}")
        except Exception as e:
            logger.error(f"An unexpected error occured: {e}")

    def close(self):
        """
        Logs out from the IMAP server and closes the connection.
        """
        if self.client:
            try:
                self.client.logout()
                logger.info("Disconnected from Mail.")
            except Exception as e:
                logger.error(f"Error during IMAP logout: {e}",
                             exc_info=True)
            finally:
                self.client = None  # Clear the client object
        else:
            logger.info("No active IMAP connection to disconnect.")

    def get_folder_status(self, folder_name: str) -> tuple[int, int,
                                                           list[int]]:
        """
        Selects a folder and retrieves its UIDVALIDITY, UIDNEXT, and all UIDS.
        Returns (uid_validity, uid_next, all_uids_in_folder).
        Returns (0, 0, []) on failure or if folder is empty.
        """
        if not self.client:
            logger.error("Not connected to IMAP server, Cannot get folder "
                         "status.")
            return 0, 0

        try:
            logger.debug(f"Selecting folder: '{folder_name}' for status "
                         "check.")
            # Select folder. readonly=True is generally good practice for
            # syncing to avoid accidental modifications.
            # This returns info including UIDNEXT and UIDVALIDITY.
            select_info = self.client.select_folder(folder_name, readonly=True)

            current_uid_validity = select_info[b'UIDVALIDITY']
            uid_next = select_info.get(b'UIDNEXT', 0)

            # Fetch ALL UIDs for a comprehensive comparison, especially for
            # deleted items.

            logger.info(f"Folder '{folder_name}' status: "
                        f"UIDVALIDITY={current_uid_validity},\
                        UIDNEXT={uid_next}"
                        )
            return current_uid_validity, uid_next

        except IMAPClient.Error as e:
            logger.error(f"Error getting status for folder '{folder_name}': "
                         f"{e}", exc_info=True)
            raise
        except Exception as e:
            logger.critical(f"Unexpected error getting folder status for "
                            f"'{folder_name}': {e}", exc_info=True)
            raise

    def fetch_email_by_uids(self, folder_name: str, uids: list[int]) ->\
            list[dict]:
        """
        Fetches specific details (UID, RFC822.HEADER) for a list of UIDs from
        folder.
        Parses headers into a dictionary.
        Returns a list of dictionaries, each representing an email.
        """
        if not self.client:
            logger.error("Not connected to IMAP server. Cannot fetch mail "
                         "details.")
            return []
        if not uids:
            logger.debug("No UIDs provided to fetch.")
            return []

        fetched_emails_data = []
        try:
            logger.info(f"Fetching details for {len(uids)} mail(s) from "
                        f"'{folder_name}'.")
            # Ensure folder is selected before fetching (imapclient usuaully
            # handles this
            self.client.select_folder(folder_name, readonly=True)

            # Fetch UID and RFC822.HEADER(contains From, Subject, Date without
            # full body)
            # for full body use: ['UID', 'BODY[]', 'ENVELOPE']
            fetch_results = self.client.fetch(uids,
                                              ['UID', 'BODY[]', 'ENVELOPE'])

            for uid, message_data in fetch_results.items():
                if not message_data:
                    logger.warning(f"No data fetched for UID {uid}. "
                                   "Skipping.")
                    continue

                raw_email_bytes = message_data.get(b"BODY[]")
                if not raw_email_bytes:
                    logger.warning(
                        f"No raw email body found for UID {uid}.  Skipping."
                    )
                    continue

                # Use PyzMessage to parse the raw email bytes
                msg = PyzMessage.factory(raw_email_bytes)

                # Extract sender and subject using PyzMessage's properties
                # PyzMessage handles decoding headers automatically
                decoded_from = msg.get_addresses("from")[0][1]
                decoded_subject = msg.get_subject() or "No Subject"

                # Get envelope for other details
                # (though pyzmail often handles most)
                # envelope = message_data.get(b'ENVELOPE')
                # Can be parse further if needed
                date = msg.get_decoded_header("date")
                body = self._get_email_body(msg)
                body_preview = body[:150]

                fetched_emails_data.append(
                    {
                        "uid": uid,  # Include UID for reference
                        "from_address": decoded_from,
                        "subject": decoded_subject,
                        "raw_message": raw_email_bytes,    # Raw message
                        "body_preview": body_preview,     # Parsed text
                        "body": body,
                        "date": date,
                        "read_date": None,  # Will be set by controller/db on
                    }
                )
                logger.debug(
                    f"Processes email UID {uid}: "
                    f"Subject = '{decoded_subject}'"
                )

        except Exception as e:
            logger.critical(
                f"An unexpected error occurred: {e}", exc_info=True
            )
        return fetched_emails_data

    def _get_email_body(self, msg: PyzMessage, max_chars=None):
        """
        Extracts a plain text summary from the email body using PyzMessage.
        Handles multipart emails by prioritizing plain text parts.
        """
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
                    soup = BeautifulSoup(html_content, 'lxml')
                    # Get text, seperate with space, strip whitespace
                    body = soup.get_text(separator=' ',
                                         strip=True)
                    logger.debug("Successfully extracted text from HTML")

                except Exception as e:
                    logger.warning(
                        f"Failed to decode HTML part payload: {e}",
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

        # Clean up common email forwarding/reply markers
        body_lines = body.splitlines()
        clean_lines = []
        for line in body_lines:
            stripped_line = line.strip()
            if stripped_line.startswith(">") or (
                stripped_line.startswith("On ") and "wrote:" in stripped_line
            ):
                continue
            if stripped_line == "-----Original Message-----":
                break
            clean_lines.append(line)

        cleaned_body = "\n".join(clean_lines).strip()

        if max_chars is not None:
            return (
                (cleaned_body[:max_chars] + "...")
                if len(cleaned_body) > max_chars
                else cleaned_body
            )
        else:
            return cleaned_body
