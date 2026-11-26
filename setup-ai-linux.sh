#!/bin/sh
# One-time setup for MOODI's free local AI reflection (Ollama + llama3.2).
# Run from the moodi-desktop folder:   bash setup-ai-linux.sh
set -eu

MODEL="${MOODI_LOCAL_MODEL:-llama3.2}"

if ! command -v curl >/dev/null 2>&1; then
    echo "curl is needed first. Install it with:  sudo apt install curl"
    exit 1
fi

if command -v ollama >/dev/null 2>&1; then
    echo "Ollama is already installed: $(ollama --version 2>/dev/null || echo unknown version)"
else
    echo "Installing Ollama (it will ask for your password)..."
    curl -fsSL https://ollama.com/install.sh | sh
fi

echo "Checking that Ollama is running..."
if ! curl -fsS http://127.0.0.1:11434 >/dev/null 2>&1; then
    if command -v systemctl >/dev/null 2>&1; then
        sudo systemctl enable --now ollama 2>/dev/null || true
    fi
    sleep 3
fi
if ! curl -fsS http://127.0.0.1:11434 >/dev/null 2>&1; then
    echo "Starting Ollama in the background..."
    nohup ollama serve >/tmp/ollama.log 2>&1 &
    sleep 5
fi
if ! curl -fsS http://127.0.0.1:11434 >/dev/null 2>&1; then
    echo "Ollama did not start. See /tmp/ollama.log and send it to Claude."
    exit 1
fi
echo "Ollama is running."

echo "Downloading the model $MODEL (about 2 GB, only the first time)..."
ollama pull "$MODEL"

echo
ollama list
echo
echo "Done. In MOODI open My day -> AI reflection and press 'Check again'."
