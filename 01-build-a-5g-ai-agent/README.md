# 5G KPI Analysis Agent

This is the Python app from the **Our Technology Planet** tutorial on building a telecom AI agent with Streamlit and Google Gemini. Give the agent a KPI rule, attach a spreadsheet, and ask it to identify the cells that meet your criteria. You can ask follow-up questions in the same chat.

## 1. Install the Python packages

Download the repository from GitHub using **Code → Download ZIP** and extract it. Open a terminal in the folder containing `app.py`. The tutorial uses Python 3.13.

On Windows, run:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade streamlit pandas openpyxl google-genai python-dotenv
```

## 2. Create your own .env file

**Each viewer needs their own Gemini API key.** Sign in to [Google AI Studio](https://aistudio.google.com/apikey), create an API key, and copy it.

In the same folder as `app.py`, create a plain text file named exactly `.env`. If you use Windows Notepad, choose **Save as type → All files** so the filename stays `.env` instead of `.env.txt`.

Paste this line into the file, replace the placeholder with your own key, and save it:

```dotenv
GEMINI_API_KEY=your_actual_key_here
```

The app reads this file when it starts. Keep it on your computer

## 3. Run the app

In the same terminal, run:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Open the local URL shown in the terminal. To stop the app, press **Ctrl+C**. If you change your API key, stop the app and start it again.
