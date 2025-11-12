import logging
import os
import sys
from dotenv import load_dotenv
from pathlib import Path

# Load .env file to get logging settings
load_dotenv()

# --- Core Logging Settings ---
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FORMAT = os.getenv(
    "LOG_FORMAT",
    "%(asctime)s - [%(levelname)s] - %(name)s:%(lineno)d - %(message)s"
)

# --- Handler Configuration ---
# Use .lower() in ('true', '1', 't') for robust boolean conversion from string
LOG_TO_CONSOLE = os.getenv("LOG_TO_CONSOLE", "True").lower() in ('true', '1', 't')
LOG_TO_FILE = os.getenv("LOG_TO_FILE", "False").lower() in ('true', '1', 't')
LOG_FILE_PATH = os.getenv("LOG_FILE_PATH", "logs/app.log")


# A set to keep track of configured logger names to avoid duplicate handlers
_configured_loggers = set()

def setup_logger(name: str) -> logging.Logger:
    """
    Sets up a configured logger instance based on environment settings.
    Avoids adding duplicate handlers to the same logger.
    """
    if name in _configured_loggers:
        return logging.getLogger(name)

    logger = logging.getLogger(name)
    logger.setLevel(LOG_LEVEL)
    logger.propagate = False

    # Create formatter that will be used for all handlers
    formatter = logging.Formatter(LOG_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")

    # --- Console Handler ---
    if LOG_TO_CONSOLE:
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(LOG_LEVEL)
        ch.setFormatter(formatter)
        logger.addHandler(ch)

    # --- File Handler ---
    if LOG_TO_FILE:
        try:
            # Ensure the directory for the log file exists.
            # This is crucial when running in Docker where the volume is mounted.
            log_file = Path(LOG_FILE_PATH)
            log_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Create file handler
            fh = logging.FileHandler(LOG_FILE_PATH, mode='a', encoding='utf-8')
            fh.setLevel(LOG_LEVEL)
            fh.setFormatter(formatter)
            logger.addHandler(fh)
        except Exception as e:
            # If file logging fails, log an error to the console (if available) or stderr
            error_msg = f"Error setting up file logger at '{LOG_FILE_PATH}': {e}"
            if LOG_TO_CONSOLE:
                 logger.error(error_msg, exc_info=True)
            else:
                 # Fallback to printing directly if console logging is off
                 print(f"CRITICAL LOGGER SETUP ERROR: {error_msg}", file=sys.stderr)


    # If no handlers are configured, add a NullHandler to avoid "No handlers found" warnings
    if not logger.handlers:
        logger.addHandler(logging.NullHandler())
        
    _configured_loggers.add(name)
    
    return logger
