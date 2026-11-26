# MOODI 0.8.0

## AI reflection without an API key

The reflection now runs on a free AI model on your own computer through
Ollama. No OpenAI key, no account, and nothing is sent over the internet.

- One-time setup: `curl -fsSL https://ollama.com/install.sh | sh` and
  `ollama pull llama3.2`.
- The AI reflection window checks that Ollama is running, lists your
  installed models, and explains the setup if it is missing.
- Notes, ideas and project names are included by default because they stay
  on the computer; untick the box to use moods and ratings only.
- Small models sometimes bend the reply format. MOODI fixes harmless slips
  (a single observation given as text, a caption that is too long) and asks
  the model once more if the reply cannot be read.
- `MOODI_LOCAL_MODEL` and `MOODI_OLLAMA_URL` change the default model and
  the Ollama address.

Tested with a mocked Ollama server (27 unit tests, 5 GUI smoke tests). A real
model run needs Ollama installed on your computer.
