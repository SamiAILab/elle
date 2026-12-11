# Elle

**An open-source Northern Sámi writing environment**

Elle is a browser-based writing application developed by **Sámi AI Lab at Sámi Allaskuvla (Sámi University of Applied Sciences)**.

Elle brings together existing Sámi language technologies in a single writing environment. It combines spelling and grammar checking, morphological analysis, dictionary and terminology information, and optional AI-assisted contextual review.

The project aims to make Sámi language technologies more accessible and support further research, development and collaboration.

## Features

- **Text editing:** A browser-based rich-text editor built with Tiptap 3 and ProseMirror, including basic formatting, word counting and Undo/Redo.
- **Spelling and grammar:** Continuous Northern Sámi checking using Divvun and GiellaLT, with interactive corrections.
- **Word Information:** Morphological analysis, dictionary information and terminology through Neahttadigisánit (NDS) and Sátni.
- **AI Review:** Optional, user-initiated contextual review using Google Gemini, supported by Divvun and NDS evidence. Suggestions can be examined and applied individually or in compatible batches.
- **Multilingual interface:** Northern Sámi, Norwegian, Finnish, Russian and English.

The application uses a Python Flask backend and modular JavaScript frontend.

**Status:** Elle is a functional research prototype intended for local use, experimentation and further development. It is not yet a production-ready public service.

## Installation

### Requirements

- Python 3.10 or later.
- Python `pip` and `venv`.
- A modern web browser.
- An internet connection for external language services and frontend dependencies.
- Optional: Node.js for the JavaScript test.
- Optional: a Gemini API key for AI Review.

### Windows (PowerShell)

Clone or download the repository, open its root directory, and run:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

### Linux and macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

To stop the server, press Ctrl+C in the terminal.

The application uses Flask's development server and is intended to run locally. Do not expose this configuration directly to the internet.

## Optional AI Review

Elle includes optional AI-assisted contextual review using Google Gemini, supported by Divvun and NDS linguistic evidence.

AI Review is disabled by default. To enable it locally, you need a Gemini API key. API usage may incur charges.

### 1. Configure and start AI Review

Open PowerShell in Elle's project directory with the Python virtual environment activated.

```powershell
# AI Review settings (100 requests, 90-minute session)
$env:SAMI_CONTEXT_DEV_ENABLED = "1"
$env:SAMI_CONTEXT_DEV_MAX_REQUESTS = "100"
$env:SAMI_CONTEXT_DEV_SESSION_SECONDS = "5400"

# Gemini API key (hidden input)
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host "Gemini API key" -AsSecureString)).Password

# Generate a development token
$env:SAMI_CONTEXT_DEV_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"

# Start Elle
python -m flask --app app run --host 127.0.0.1 --port 5000 --no-debugger --no-reload
```

You can adjust the limits by changing `100` (maximum AI Review attempts per server process) and `5400` (browser session duration in seconds).

### 2. Unlock AI Review

Open **http://127.0.0.1:5000** and open your browser's developer console (usually F12).

Paste and run:

```javascript
fetch('/api/context/unlock', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
        'X-Sami-Context-Unlock': prompt('Enter the unlock code from the Flask terminal')
    }
}).then(async response => console.log(response.status, await response.json()));
```

A dialog will appear. Enter the one-time unlock code displayed in the Flask terminal.

A successful unlock returns HTTP status `200` and `authorized: true`.

You can now select **Review with AI** in Elle.

### Notes

- The one-time unlock code is valid for ten minutes and can only be used once.
- Browser authorisation lasts 90 minutes with the settings above.
- The 100-request allowance is shared across the running Flask process and resets when the server restarts.
- Increasing the request allowance does not limit or control Gemini API costs.
- Never commit API keys or development tokens to Git.
- Use non-sensitive test material. This setup is intended for local development, not public hosting.

## Testing

Run the Python tests:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

Run the JavaScript regression test with Node.js:

```powershell
node tests/test-check-scheduler.mjs
```

The Python tests primarily use mocked providers. Additional diagnostic scripts are available in `scripts/`, where live external requests require an explicit `--live` option.

## Privacy and limitations

Although Elle runs locally, its language tools communicate with external services.

- **Divvun / GiellaLT:** Changed paragraphs are sent automatically for spelling and grammar checking.
- **NDS and Sátni:** Selected words and relevant lexical information are submitted when Word Information is requested.
- **Google Gemini:** Reviewed text and collected linguistic evidence are submitted only when the user explicitly requests AI Review.
- **Frontend dependencies:** Tiptap, Tailwind and Inter currently load through external services.

Over a writing session, automatic paragraph checking may transmit much of a document in separate requests.

Elle does not currently provide document saving, user accounts or cloud document storage. Copy important text elsewhere before closing the editor.

External services have their own data-processing practices and terms. Do not use the prototype for confidential, sensitive or culturally restricted material without the necessary permissions.

AI-generated suggestions and other linguistic results can contain errors. The writer remains responsible for evaluating proposed changes.

Some interface translations have not yet undergone professional review.

## Licence and attribution

Elle is developed by **Sámi AI Lab at Sámi Allaskuvla (Sámi University of Applied Sciences)** and released under the **Apache License 2.0**.

If you use or build upon Elle's code, please credit Sámi AI Lab at Sámi Allaskuvla and include a link to the original repository.

See [LICENSE](LICENSE) for the full licence terms.

### Third-party technologies

Elle uses the following independently developed technologies:

| Technology | Purpose |
|---|---|
| [Divvun](https://divvun.no/en/index.html) and [GiellaLT](https://giellalt.github.io/) | Spelling and grammar checking |
| [Neahttadigisánit](https://sanit.oahpa.no/) | Morphological and lexical information |
| [Sátni](https://satni.org/) | Dictionary and terminology |
| [Google Gemini](https://ai.google.dev/) | Optional contextual AI review |
| [Tiptap](https://tiptap.dev/) / ProseMirror | Rich-text editing |
| [Tailwind CSS](https://tailwindcss.com/) | Interface styling |
| [Inter](https://rsms.me/inter/) | Typography |

The Python backend also uses Flask, Requests, truststore and Google's `google-genai` SDK.

These technologies remain subject to their own licences and service terms. Elle's software licence does not extend to independently operated services or their underlying language resources.

### Branding and Sámi Made

The Apache 2.0 licence does not grant general permission to use Sámi Allaskuvla institutional branding or third-party trademarks.

**Sámi AI Lab is certified to use the Sámi Made trademark.** The [Sámi Made](https://samitrademarks.com/om-sami-made/) certification recognises authorised users of the mark, but this authorisation does not automatically extend to others who download, modify or redistribute Elle.

The **Sámi Made certification mark is not included in the public repository**. Other users must obtain their own authorisation through the Sámi Made certification process before displaying it.

An authorised installation can supply the image locally at:

`static/images/Sami-made-logo.png`

The logo can then be enabled before starting Elle:

```powershell
$env:ELLE_SAMI_MADE_ENABLED = "1"
```

The application displays the logo only when the setting is enabled and the image is present. This technical option does not itself grant permission to use the certification mark.

## Project

Developed by **Sámi AI Lab at Sámi Allaskuvla**.

- Sámi AI Lab: https://samiailab.github.io/
- Sámi Allaskuvla: https://samas.no

Elle is intended to remain an extensible environment for integrating and experimenting with Sámi language technologies.