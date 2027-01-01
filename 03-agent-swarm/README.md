# 5G Agent Swarm in Python

An "Our Technology Planet" project. 
Follow a 5G cell from a KPI alert to an approved change using three Streamlit chats, Google Gemini and a shared SQLite database. All changes stay on your machine.

## How the three agents work together

| App | Port | Role |
| --- | --- | --- |
| KPI Analyst (`app2.py`) | 8503 | Reads CSV or Excel data, flags suspected downlink congestion, and asks Gemini to interpret the findings. |
| Optimizer (`optimizer.py`) | 8502 | Checks neighbour configuration and load, applies the engineering rulebook, and asks Gemini to explain its recommendation. |
| Implementer (`implementer.py`) | 8504 | Receives the proposed change, waits for you to type **approved**, and shows the local execution sequence. |

The Analyst writes a request to `knowledge1.db`. While its tab is open, the Optimizer checks for pending requests every three seconds and saves its result under the same request ID. When you forward a recommendation, the Implementer checks its queue every half second. All three apps use the same database file. The handoffs use Python and SQLite directly.

## Set up on Windows

Download or clone this repository and open Command Prompt in the folder containing `app2.py`. Use Python 3.13 and run:

```cmd
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a file named `.env` beside `app2.py` and add your [Google Gemini API key](https://aistudio.google.com/apikey):

```dotenv
GEMINI_API_KEY=your_key_here
```

Gemini receives KPI evidence for assessments and relevant context for chat replies. Use sample data or data you are authorised to share. SQLite creates `knowledge1.db` automatically on first run.

## Start the three apps

Open **three Command Prompt windows in the same project folder**. Run one command in each, then open all three browser tabs before starting the walkthrough.

**1. [KPI Analyst](http://127.0.0.1:8503)**

```cmd
.\.venv\Scripts\python.exe -m streamlit run app2.py --server.address 127.0.0.1 --server.port 8503
```

**2. [Optimizer](http://127.0.0.1:8502)**

```cmd
.\.venv\Scripts\python.exe -m streamlit run optimizer.py --server.address 127.0.0.1 --server.port 8502
```

**3. [Implementer](http://127.0.0.1:8504)**

```cmd
.\.venv\Scripts\python.exe -m streamlit run implementer.py --server.address 127.0.0.1 --server.port 8504
```


1. **Analyst:** Attach the CSV and type **Check DL congestion** in the same message. The Analyst flags ABC4 because 85% exceeds the 80% source threshold. One snapshot indicates suspected congestion.
2. **Analyst:** Type **Send ABC4 to the optimizer**. The reply gives you a request ID.
3. **Optimizer:** Read the incoming recommendation. With the supplied configuration and default rules, ABC8 has the lowest eligible target load at 30%. The proposed trial raises **serving A5 threshold 1 from −116 to −112 dBm**. The **65%** ceiling applies to the target cell.
4. **Optimizer:** Reply **yes** to forward the proposal. You can also type **Any update?** in the originating Analyst chat to retrieve the saved recommendation.
5. **Implementer:** Review the cell, parameter and values, then type **approved**. Watch the three stages: preparing the script, accessing the node and running the script. Each stage takes about three seconds before the success message appears.

To replay the same case, refresh the Optimizer and Implementer tabs first and leave **Incoming requests** selected. Choose **New Chat** in the Analyst, attach the file again and repeat the steps. This creates a fresh request ID while keeping earlier requests available in the sidebars. Press **Ctrl+C** in each terminal to stop the apps.

## Project files

| Files | Purpose |
| --- | --- |
| `app2.py`, `analyst_tools.py` | Analyst interface, persistent rule memory, KPI screening and chat handoff commands |
| `optimizer.py`, `handoff.py`, `narration.py` | Optimizer chat, request storage, recommendation logic and Gemini explanations |
| `implementer.py`, `change_queue.py` | Change review, approval and execution progress |
| `optimizer_rules.txt` | Editable target load ceiling, A5 trial settings and explanation guidance |
| `data/kpis.csv` | Bundled example for the Analyst’s **Run demo** command |
| `data/relations.csv` | Example source and target cells, layers and configured A5 parameters |
| `data/neighbour_measurements.csv` | Neighbour signal measurements for time-matched KPI windows |
| `requirements.txt`, `.gitignore` | Python dependencies and local files to exclude from Git |

**Customising the demo:** Edit `optimizer_rules.txt` to change the trial settings. Edit `data/relations.csv` to supply your own neighbour relationships. For a cell with no configured relation, the Optimizer can provide a conditional trial based on the rulebook. The current automated workflow handles downlink congestion.
