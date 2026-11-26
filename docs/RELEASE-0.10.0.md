# MOODI 0.10.0

## Paint my day (online, optional)

A painted, cartoon-style illustration of the whole day, in the spirit of a
busy hand-drawn scene.

- The local AI (Ollama) writes a scene description from the day's check-ins
  and notes, on your computer. Without Ollama, MOODI writes a simple one.
- You read and edit it, and can describe how you look; that description is
  remembered.
- Only the scene description is sent to OpenAI's image service
  (`gpt-image-2.5-flare` by default), after a confirmation. Journal entries
  are not sent. Needs your own API key; usually a few cents per picture.
- The painting is saved in the private data folder and shown again when you
  reopen the window. **Save a copy…** exports a PNG.

The comic from 0.9.0 is now called **My day as a comic**.

Tested with a mocked image service (36 unit tests, 5 GUI smoke tests). A real
painting needs an OpenAI account with image access.
