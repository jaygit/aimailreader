.PHONY: help dev prod clean prune setup-model diagnose debug-imap

# Allows passing command-line arguments to the Python script, e.g., make dev ARGS="--sync"
ARGS ?=

help:
	@echo "Commands:"
	@echo "  dev          - Build and run the application container using docker-compose."
	@echo "  setup-model  - Pulls a recommended local model (phi3) into Ollama."
	@echo "  clean        - Stop and remove all containers, networks, and volumes."
	@echo "  prune        - DANGER: Remove ALL unused Docker data (containers, images, volumes)."
	@echo "  diagnose     - Run network connectivity tests from within the app container."
	@echo "  debug-imap   - Run a deep-dive IMAP connection diagnostic script."
	@echo "  "
	@echo "Arguments can be passed via the ARGS variable:"
	@echo "  make dev ARGS=\"--sync --folder=Sent\""
	@echo "  make dev ARGS=\"--analyse\""

# Build and run development environment
# 'run --rm' ensures the container is removed after the script finishes, keeping things clean.
dev:
	@echo "--- Building and running development environment ---"
	docker-compose up -d ollama # Start ollama in the background
	docker-compose run --rm --service-ports app python src/main.py $(ARGS)

# Pull a model into the running ollama container
setup-model:
	@echo "--- Pulling local model 'phi3' into Ollama service... This may take a while. ---"
	docker-compose exec ollama ollama pull phi3
	@echo "--- Model pull complete. You can now run the application. ---"

# Stop and remove containers, networks, and volumes created by 'up'.
clean:
	@echo "--- Stopping and removing containers, networks, and volumes ---"
	docker-compose down -v --remove-orphans

# DANGER: This will remove ALL unused Docker containers, images, and volumes.
prune:
	@echo "--- WARNING: Performing a deep clean of the Docker system. ---"
	@echo "--- This will remove all unused containers, images, and volumes. ---"
	docker system prune -a -f --volumes
	@echo "--- Docker system prune complete. ---"

# Diagnose network connectivity issues from within the app container
diagnose:
	@echo "--- Checking DNS resolution for imap.gmail.com ---"
	@docker-compose run --rm app nslookup imap.gmail.com
	@echo "\n--- Checking connectivity to Google DNS (8.8.8.8) ---"
	@docker-compose run --rm app ping -c 4 8.8.8.8
	@echo "\n--- Checking connectivity to Ollama container ---"
	@docker-compose run --rm app ping -c 4 ollama

# Run the deep IMAP diagnostic script
debug-imap:
	@echo "--- Running IMAP Deep Diagnostic Script inside Docker ---"
	@docker-compose run --rm app python src/debug_imap.py
