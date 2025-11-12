# Job Application Email Analyser

![Python Version](https://img.shields.io/badge/python-3.9%2B-blue)
![Docker](https://img.shields.io/badge/docker-%230db7ed.svg?style=for-the-badge&logo=docker&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Google%20Gemini-8E75B7?style=for-the-badge&logo=google&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-black?style=for-the-badge&logo=ollama&logoColor=white)
![SQLite](https://img.shields.io/badge/sqlite-%2307405e.svg?style=for-the-badge&logo=sqlite&logoColor=white)

An automated pipeline to sync, analyse, and track job application emails. This project uses the Google Gemini API for intelligent data extraction, with a resilient fallback to a local LLM (via Ollama) to ensure continuous operation.

---

## Overview

This project automates the tedious process of tracking job applications. It connects to a specified email folder, downloads new emails, uses AI to extract key details (Role, Company, Status, Link), and stores this structured data in a local SQLite database. The entire application is containerized with Docker for easy setup and consistent deployment.

## Key Features

-   **Automated Email Syncing**: Connects to any IMAP-enabled email server and performs a stateful sync, fetching only new emails since the last run.
-   **AI-Powered Analysis**: Leverages the **Google Gemini API** to accurately parse unstructured email text into a structured JSON format.
-   **Resilient Fallback System**: Seamlessly switches to a local AI model using **Ollama** if the Gemini API quota is exceeded, preventing downtime.
-   **Persistent Storage**: Uses a local **SQLite** database to store raw email content and the final structured application data.
-   **Containerized Environment**: Uses **Docker** and **Docker Compose** to manage the application and its local AI dependency, ensuring a reproducible setup.
-   **Configurable & Modular**: Supports multiple email source profiles (e.g., Gmail, Yahoo) and provides command-line arguments to run specific stages of the pipeline.

## Architecture Flow

The application's architecture is divided into two primary stages: **Email Sync** and **Analysis**, which mirrors the flow diagram in the web interface.

---

### 📊 Stage 1: Email Sync

*This stage is responsible for fetching new emails and storing them locally for processing. The process is stateful, ensuring only new emails are downloaded.*

> **📧 IMAP Server** (e.g., Gmail, Yahoo Mailbox)
>
> `Holds all application emails.`
>
> &nbsp;&nbsp;&nbsp;**↓** _(Connects, authenticates, checks UIDVALIDITY, fetches new UIDs)_
>
> **🐍 Python Sync Script (`imap_client.py`)**
>
> `Checks UIDVALIDITY & fetches new UIDs.`
>
> &nbsp;&nbsp;&nbsp;**↓** _(Stores raw message & metadata, updates sync state)_
>
> **🗃️ SQLite Database (`emails` table)**
>
> `Stores raw email content with 'analysed' flag set to false.`

---

### 🧠 Stage 2: Analysis Flow

*This stage queries the local database for unanalysed emails, uses AI to extract structured data, and includes a critical fallback path to ensure high availability.*

> **🗃️ SQLite Database (`emails` table)**
>
> `Queries for emails where 'analysed' is false.`
>
> &nbsp;&nbsp;&nbsp;**↓** _(Fetches batch of unanalysed emails)_
>
> **🤖 Analysis Engine (`gemini_analyser.py`)**
>
> `Orchestrates the analysis process, attempting Gemini first.`
>
> &nbsp;&nbsp;&nbsp;**↓** _(Primary attempt)_
>
> **💎 Google Gemini API**
>
> `Parses email content into structured JSON.`
>
> &nbsp;&nbsp;&nbsp;**↘** _(If API fails or quota is exceeded...)_
>
> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;**🦙 Ollama (Local LLM via `local_analyser.py`)**
>
> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;`Acts as a resilient fallback for analysis.`
>
> &nbsp;&nbsp;&nbsp;**↙**
>
> **📄 Structured JSON Result**
>
> `Contains {role, company, status, link}.`
>
> &nbsp;&nbsp;&nbsp;**↓** _(Inserts structured data, marks email as analysed)_
>
> **🗃️ SQLite Database (`job_applications` table)**
>
> `Stores the final, structured job application data.`

## Technology Stack

-   **Backend**: Python
-   **AI Analysis**: Google Gemini API, Ollama (`phi3` model)
-   **Email Sync**: `IMAPClient`
-   **Database**: SQLite
-   **Containerization**: Docker, Docker Compose
-   **Dependencies**: `requests`, `beautifulsoup4`, `python-dotenv`, `tqdm`

---

## Getting Started

### Prerequisites

-   [Docker](https://docs.docker.com/get-docker/)
-   [Docker Compose](https://docs.docker.com/compose/install/) (usually included with Docker Desktop)

### Step 1: Clone the Repository

```bash
git clone https://github.com/your-username/job-application-analyser.git
cd job-application-analyser
```

### Step 2: Create Configuration Files

1.  **Docker Compose File**: Create a `docker-compose.yml` file in the project root.

    ```yaml
    # docker-compose.yml
    version: '3.8'

    services:
      app:
        build:
          context: .
          target: development
        container_name: job-analyzer-app
        volumes:
          - ./src:/app/src
          - ./job_applications.db:/app/job_applications.db
          - ./logs:/app/logs
        env_file:
          - .env
        depends_on:
          - ollama
        stdin_open: true
        tty: true

      ollama:
        image: ollama/ollama:latest
        container_name: job-analyzer-ollama
        volumes:
          - ollama_data:/root/.ollama
        ports:
          - "11434:11434"

    volumes:
      ollama_data:
    ```

2.  **Environment Variables**: Create a `.env` file in the project root. Fill in your credentials.

    > **Important**: For Gmail, you **must** use a 16-character [App Password](https://myaccount.google.com/apppasswords), not your regular account password.

    ```ini
    # .env
    # --- General Configuration ---
    EMAIL_SOURCE=Gmail
    MAILBOX=JobApplications

    # --- Gemini API Configuration ---
    GOOGLE_API_KEY=your_gemini_api_key_here

    # --- Local Fallback Model Configuration ---
    LOCAL_MODEL_URL=http://ollama:11434/api/generate
    LOCAL_MODEL_NAME=phi3

    # --- Logging Configuration ---
    LOG_LEVEL=INFO
    LOG_TO_CONSOLE=True
    LOG_TO_FILE=False
    LOG_FILE_PATH=logs/app.log

    # --- Source Profile: Gmail ---
    GMAIL_IMAP_SERVER=imap.gmail.com
    GMAIL_EMAIL_ADDRESS=your_gmail@example.com
    GMAIL_EMAIL_PASSWORD='your_16_char_gmail_app_password'

    # --- Source Profile: Yahoo (Example) ---
    # YAHOO_IMAP_SERVER=imap.mail.yahoo.com
    # YAHOO_EMAIL_ADDRESS=your_yahoo@example.com
    # YAHOO_EMAIL_PASSWORD='your_yahoo_app_password'
    ```

### Step 3: Start Services & Download Model

1.  **Start the Ollama Service**: This command will pull the Ollama image and start the container in the background.

    ```bash
    docker-compose up -d ollama
    ```

2.  **Download the Local Model**: Use the Makefile to download the recommended `phi3` model into the Ollama container. This may take a few minutes.

    ```bash
    make setup-model
    ```

### Step 4: Run the Application

Use the `make dev` command to run the application. You can pass arguments to the Python script using the `ARGS` variable.

```bash
# Run the full pipeline (sync and analyse)
make dev

# Run only the email sync stage
make dev ARGS="--sync"

# Run only the analysis stage
make dev ARGS="--analyse"

# Sync a different folder and use a different source profile
make dev ARGS="--sync --folder=Sent --source=Yahoo"
```

## Makefile Commands

-   `make help`: Shows a list of all available commands.
-   `make dev`: Builds and runs the application via Docker Compose.
-   `make setup-model`: Pulls the `phi3` model into the Ollama service.
-   `make clean`: Stops and removes all containers, networks, and volumes created by `docker-compose`.
-   `make diagnose`: Runs network connectivity tests from within the app container to check DNS, internet, and connection to the Ollama service.
-   `make debug-imap`: Runs a diagnostic script with verbose output to troubleshoot IMAP connection issues.

## Project Structure

```
.
├── src/
│   ├── main.py                # Main entry point of the application
│   ├── imap_client.py         # Handles email synchronization logic
│   ├── gemini_analyser.py     # Core analysis logic with Gemini API and fallback
│   ├── local_analyser.py      # Logic for communicating with the local Ollama model
│   ├── database.py            # SQLite database setup and data access functions
│   ├── email_parser.py        # Utility to extract the body from raw email messages
│   ├── logger_setup.py        # Configurable logging setup
│   └── debug_imap.py          # IMAP diagnostic tool
├── .env                       # (You create this) Environment variables
├── docker-compose.yml         # (You create this) Docker service definitions
├── Dockerfile                 # Defines the Python application container
├── Makefile                   # Helper commands for Docker
└── pyproject.toml             # Project dependencies
```

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.
