# Add memory to a 5G KPI analysis agent with SQLite

In this **Our Technology Planet** tutorial, you teach a Streamlit agent a KPI rule once and use it again after restarting the app. Python saves the rule in a local SQLite file called `knowledge.db` beside `app1.py`. Each time you ask an analysis question, the app reads the saved rules and supplies them to Google Gemini along with the current conversation.

## 1. Set up Python

Download and extract the repository, then open a terminal in the folder containing `app1.py`. The tutorial uses Python 3.13 on Windows. Run these commands to create a virtual environment and install the packages:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade streamlit pandas openpyxl google-genai python-dotenv
```

SQLite comes with Python. The app creates the database the first time it runs.

## 2. Create your private .env file

Get your own Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). If you followed the first tutorial, you can reuse your key.

Create a plain text file named exactly `.env` **in the same folder as app1.py**. In Windows Notepad, choose **Save as type → All files** to avoid saving it as `.env.txt`. Paste the following line, replace the placeholder with your key, and save:

```dotenv
GEMINI_API_KEY=your_actual_key_here
```

Keep your API key private. 

## 3. Start the app

```powershell
.\.venv\Scripts\python.exe -m streamlit run app1.py --server.address 127.0.0.1
```

Open the local URL printed in the terminal. The sidebar shows your saved entries under **Permanent memory → View saved rulebook**.

## What the app remembers

Messages beginning with `Remember:` save rule text to SQLite. Ordinary chat messages and file contents stay in the current Streamlit session. To analyze the same spreadsheet in a new chat, attach it again. To carry your saved rules to another computer, stop the app and copy `knowledge.db` into the folder beside `app1.py` on the new machine.

The app accepts CSV and Excel (`.xlsx`) files with up to **1,000 data rows** and reads the first worksheet of an Excel file. Saving a rule happens locally. Analysis requests send the saved rules, current chat history, and any attached table data in that history to Gemini. Use synthetic data or information approved for that purpose.
