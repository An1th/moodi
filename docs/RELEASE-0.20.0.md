# MOODI 0.20.0

## Prompt of the day

"Paint my day" is no longer a separate window. The description of your day as
a picture now sits under the AI reflection, in a section called "Prompt of
the day".

- When you press "Reflect on my day", MOODI's local AI writes the reflection
  and then the prompt: a detailed scene of your day (where you were, your
  posture and expression, the objects around you, the colours and the light)
  followed by a drawing style.
- "Copy the prompt" puts it on the clipboard. Paste it into ChatGPT, or any
  other image tool, to get the picture yourself.
- "How you look in the picture" is optional and remembered. "Write the prompt
  again" gives a new version without changing the reflection.
- The prompt is shown in the reflection window, in the daily report under the
  reflection, and in the Markdown export.
- If Ollama is not available, MOODI writes a simple prompt from your feelings
  and pressure.

## Removed

The "Paint my day (online)" buttons, the window, and the code that sent the
description to OpenAI are gone. MOODI no longer asks for an OpenAI API key
and no longer contacts any image service. Pictures you painted earlier are
still in the "pictures" folder inside MOODI's data folder.

A reflection saved before this version has no prompt yet. Open the AI
reflection window for that day and press "Write the prompt again".

Reflecting takes a little longer now, because the model is asked for the
prompt as well.

Tested on Linux with 74 unit tests and 11 desktop smoke tests, using stand-in
answers for the model.
