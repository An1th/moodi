# MOODI project history

MOODI began as a walking desktop companion for logging feelings, pressure, ideas, and work progress. This summary covers the changes through v0.20.0. See the versioned release notes in this directory for details.

| Area | Updates since 0.5.1 |
| --- | --- |
| Transparency | X11 wrapper clipping and subsequent rendering fixes address the square background, flicker, and dark flashes. |
| Movement | Bottom-left entry/exit, side-profile walking/running, smoother steps, blinking, breathing, and a turn toward the user. |
| Characters | Redrawn chibi cast; running, jumping, dancing, floating hearts, and feeling-specific gestures. |
| Feelings | Sleepy, Motivated/Spark, Demotivated/Slump, Productive/Focus, and Unproductive/Drift expand the original seven to twelve. |
| Quick updates | Text directly in the bubble; Enter saves, Shift+Enter adds a line, and Add more carries text into the full form. |
| To-dos | Scrolling task list beside check-ins, completion celebrations, persistent open tasks, and completed tasks included in reports. |
| Kind words | Visits every 20 minutes between hourly check-ins, matched to a feeling recorded in the last hour, plus hydration reminders. Supersedes the earlier 30-minute idea; does not reset check-in timing. |
| Local AI | Ollama replaces the earlier OpenAI reflection integration, with installed-model selection and no API key. The default endpoint is local; MOODI_OLLAMA_URL can override it. |
| Reflection style | Fuller, warmer second-person paragraphs, meaningful observations, and an encouraging next step; one retry for thin answers. |
| Daily comic | Up to four chronological panels with emotion characters, captions, and pressure indicators. Portrait/story PNG exports. |
| Weekly report | Monday–Sunday columns: tasks done, work progress, brainstorming ideas, and overall feelings from logged entries. Outstanding tasks below; Markdown/CSV export. |
| Fonts | Installed sans-serif font selection on Linux and MOODI_FONT override. |
| Prompt of the day | Detailed scene and drawing style below the reflection, also in daily reports and Markdown export. Remembered optional appearance, copy button, and independent regeneration. Simple fallback without Ollama. |

The online “Paint my day” feature introduced in 0.10.0 was removed in 0.20.0. MOODI no longer requests an OpenAI API key or contacts an image service. Copy the prompt into an external image tool yourself. Earlier pictures remain in the data folder. Review prompts and comic captions before sharing because they may draw on notes.

Clear finished tasks now preserves completed tasks for reports; deleting via the cross removes them everywhere. Tasks cleared before 0.17.0 cannot be recovered by this change. Quick updates saved before 0.18.0 lack the newer marker; the current weekly layout includes quick updates among feeling notes.

Daily AI reflections remain on-demand; the default 20:00 invitation does not automatically run the model. Local reflections require Ollama and a downloaded model. Comics/cards support portrait 1080 × 1350 and story 1080 × 1920 PNGs.

