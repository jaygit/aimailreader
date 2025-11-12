import sqlite3
from sqlite3 import Error
from logger_setup import setup_logger

logger = setup_logger(__name__)
DB_FILE = "job_applications.db"

def setup_database():
    """ create a database connection and the required tables """
    conn = None
    try:
        conn = sqlite3.connect(DB_FILE)
        logger.info(f"Connected to SQLite, version {sqlite3.version}")
        c = conn.cursor()

        # Table for raw emails
        c.execute("""
        CREATE TABLE IF NOT EXISTS emails (
            uid INTEGER PRIMARY KEY,
            from_address TEXT,
            date TEXT,
            subject TEXT,
            raw_message TEXT NOT NULL,
            folder TEXT NOT NULL,
            source TEXT NOT NULL,
            analysis INTEGER DEFAULT 0,
            UNIQUE(uid, folder, source)
        );
        """)

        # Table to track sync state
        c.execute("""
        CREATE TABLE IF NOT EXISTS folder_sync_state (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            folder_name TEXT NOT NULL,
            last_synced_uid INTEGER,
            uid_validity INTEGER,
            UNIQUE(source, folder_name)
        );
        """)

        # Table for analysed job applications
        c.execute("""
        CREATE TABLE IF NOT EXISTS job_applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email_uid INTEGER,
            date TEXT,
            role TEXT NOT NULL,
            company TEXT NOT NULL,
            link TEXT,
            status TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (email_uid) REFERENCES emails (uid)
        );
        """)

        conn.commit()
        logger.info("Database tables are ready.")
    except Error as e:
        logger.error(f"Database setup error: {e}", exc_info=True)
    return conn

# --- Sync State Functions ---

def get_folder_sync_state(conn, source, folder_name):
    """ Fetches the last sync state for a given folder. """
    logger.info("Database fetching sync status")
    cur = conn.cursor()
    cur.execute("SELECT last_synced_uid, uid_validity FROM folder_sync_state WHERE source=? AND folder_name=?", (source, folder_name))
    row = cur.fetchone()
    return row if row else (0, 0) # last_synced_uid, uid_validity

def update_folder_sync_state(conn, source, folder_name, last_synced_uid, uid_validity):
    """ Updates or inserts the sync state for a folder. """
    logger.info("Database updating sync status")
    sql = ''' INSERT INTO folder_sync_state(source, folder_name, last_synced_uid, uid_validity)
              VALUES(?,?,?,?)
              ON CONFLICT(source, folder_name) DO UPDATE SET
              last_synced_uid=excluded.last_synced_uid,
              uid_validity=excluded.uid_validity; '''
    cur = conn.cursor()
    cur.execute(sql, (source, folder_name, last_synced_uid, uid_validity))
    conn.commit()

# --- Email Data Functions ---

def clear_emails_for_folder(conn, source, folder):
    """ Deletes all emails and related job applications for a folder that needs resyncing. """
    cur = conn.cursor()
    logger.warning(f"UIDVALIDITY changed for {folder}. Clearing local cache for resync...")
    # Delete job applications linked to the emails from this folder first
    cur.execute("DELETE FROM job_applications WHERE email_uid IN (SELECT uid FROM emails WHERE source=? AND folder=?)", (source, folder))
    # Then delete the emails themselves
    cur.execute("DELETE FROM emails WHERE source=? AND folder=?", (source, folder))
    conn.commit()
    logger.info(f"Cleared old entries for {folder}.")

def insert_email(conn, uid, from_addr, date, subject, raw_message, folder, source):
    """ Inserts a new raw email message. """
    logger.info("Database adding email record {uid}")
    sql = ''' INSERT OR IGNORE INTO emails(uid, from_address, date, subject, raw_message, folder, source)
              VALUES(?,?,?,?,?,?,?) '''
    cur = conn.cursor()
    cur.execute(sql, (uid, from_addr, str(date), subject, raw_message, folder, source))
    conn.commit()

# --- Analysis Functions ---

def get_unanalysed_emails(conn):
    """ Fetches all emails that have not yet been analysed. """
    cur = conn.cursor()
    query = """
        SELECT uid, raw_message 
        FROM emails
        WHERE analysis = 0 
          AND subject NOT LIKE 'RE%'
          AND subject NOT LIKE 'Re%'
          AND subject NOT LIKE 'Fwd%'
          AND subject NOT LIKE 'FWD%';
    """
    cur.execute(query)
    return cur.fetchall()

def mark_email_as_analysed(conn, email_uid):
    """ Marks an email as analysed in the database. """
    sql = "UPDATE emails SET analysis = 1 WHERE uid = ?"
    cur = conn.cursor()
    cur.execute(sql, (email_uid,))
    conn.commit()

def mark_email_as_failed(conn, email_uid):
    """ Marks an email as analysed in the database. """
    sql = "UPDATE emails SET analysis = 2 WHERE uid = ?"
    cur = conn.cursor()
    cur.execute(sql, (email_uid,))
    conn.commit()

def mark_email_as_rejected(conn, email_uid):
    """ Marks an email as analysed in the database. """
    sql = "UPDATE emails SET analysis = 3 WHERE uid = ?"
    cur = conn.cursor()
    cur.execute(sql, (email_uid,))
    conn.commit()

def insert_job_application(conn, email_uid, date, role, company, link, status):
    """ Creates a new job application entry from an analysis. """
    sql = ''' INSERT INTO job_applications(email_uid, date, role, company, link, status)
              VALUES(?,?,?,?,?,?) '''
    cur = conn.cursor()
    cur.execute(sql, (email_uid, date, role, company, link, status))
    conn.commit()
    return cur.lastrowid
