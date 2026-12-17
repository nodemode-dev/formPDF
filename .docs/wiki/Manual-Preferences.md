# Preferences

Help, Preferences… (Mod+,) opens Preferences: a rail of pages at the left, each page's groups at the right. Changes are kept in the data folder. "Preferences" in `docs/MANUAL.md` describes the older AI page; this page follows the code of v0.73.1.

| Page | Groups |
| --- | --- |
| General | **Comments and stamps** (Author: the name written on comments you apply), **Applications menu** (Linux AppImage only: Add to the applications menu (AppImage)), **Network** (every connection FormPDF could make and whether it does), **Settings Storage** (the data folder) and **Reset** (Reset All Preferences...: theme, language, layout and settings go back to how FormPDF comes; documents are kept) |
| Interface | **Language** (26 languages), **Theme** (dark and light themes including AMOLED Black, and an Accent with a custom colour), **Interface size** (Size and Custom size) |
| Units & Rulers | **Measurements**: Units (Points, Inches, Centimetres) |
| Type | **Spelling**: the dictionary Language and Your words, one per line. More languages are Hunspell .dic and .aff pairs in a folder per language under `~/Formpdf/dictionaries` |
| File Handling | **Signing** (Timestamp server, used only when you tick Add a timestamp) and **Forms** (Scripts: run the standard form calculations, formats and checks) |
| Plugins | **Plug-ins** (each plug-in with its state and a switch) and **Outside Agents** (Agent access: Ask each time, Allowed or Blocked; Agents seen; and where the Claude Code, Codex, Cursor and other agent programs are) |
| AI | the provider the Assistant tab and the other AI tools use, see below |
| About | the third-party notices |

## AI providers

Since v0.73.0 the AI page offers OpenCode, OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama and LM Studio, and any OpenAI-compatible provider you add with its Name, Server address, API key and Model. **List models** fills the model from the provider's own list, **Test the connection** checks it, and **Remove** deletes a provider you added. A **Picture server** on your computer can make pictures for Generate a picture. Your agent can also be the provider: ask in the Assistant tab, then tell Claude Code, Codex or Cursor "answer my formpdf question".

Keys are kept in the system keychain, or in an encrypted file where there is none, and never shown again. A setting from before v0.73.0 moves to the new list on first start.

The agent dock's **Providers** tab chooses the same provider and opens the Assistant.

## Languages

The window speaks 26 languages; English is the default. What is translated: every label, menu, tooltip and dialog, and the messages the engine sends the window. What stays English: the PDF's own text, what agents and the command line read, and HTML reports. The list is in "Languages" in `docs/MANUAL.md`.

## Agent access

| Value | What happens |
| --- | --- |
| Ask each time (the default) | agents read freely; the first change asks in the window. With no window open, a change is refused |
| Allowed | agents change PDFs and write files in the folders agents may use without asking. Other files, overwrites, window and extension commands, signing, protect, unlock and plug-in actions still ask |
| Blocked | every agent call is refused, reads included |

Only the FormPDF window can change Agent access. See [[Manual-Agents-and-Assistant]].

Related: [[User-Manual]] · [[Manual-Extensions-and-Plugins]]
