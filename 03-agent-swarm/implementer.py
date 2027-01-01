import json
import time
import streamlit as st

import change_queue as queue

st.set_page_config(page_title="5G Implementer", layout="wide")
st.title("5G Implementer")
st.caption("Change approved")
queue.setup()


@st.fragment(run_every=0.5)
def monitor():
    changes = queue.changes()
    ids = [change["request_id"] for change in changes]
    if "seen_changes" not in st.session_state:
        st.session_state.seen_changes = set(ids)
        st.session_state.incoming_job = None
    else:
        arrivals = [job for job in ids if job not in st.session_state.seen_changes]
        if arrivals:
            st.session_state.incoming_job = arrivals[0]
            st.session_state.seen_changes.update(arrivals)
    view = [(c, queue.stage(c)) for c in changes]
    if view != st.session_state.get("implementer_view"):
        st.session_state.implementer_view = view
        st.rerun()


monitor()
view = st.session_state.get("implementer_view", [])
items = {c["request_id"]: (c, status) for c, status in view}
incoming = "Incoming requests"
choice = st.sidebar.selectbox("Change request", [incoming, *items], key="change_view",
                              format_func=lambda j: incoming if j == incoming else f"#{j} · {items[j][0]['cell']}")
job = st.session_state.incoming_job if choice == incoming else choice
if job not in items:
    st.stop()
change, status = items[job]
cell, old, new = change["cell"], change["old"], change["new"]
st.caption(f"Optimizer request #{job}")
with st.chat_message("assistant"):
    st.write(f"Received the Optimizer’s recommendation for **{cell}**. "
             f"Change **A5 threshold 1** from **{old:g} to {new:g} dBm**.")
    if change["conditional"]:
        st.caption("Conditional trial. The starting value is assumed from the rulebook.")
    st.write("Do you approve this change? Reply **approved** to proceed.")
if status != "waiting":
    with st.expander("Change details"):
        st.code(json.dumps({"cell": cell, "parameter": "A5 threshold 1",
                            "from_dbm": old, "to_dbm": new}, indent=2), language="json")

if status == "waiting":
    reply = st.chat_input("Type approved to proceed", key=f"approval_{job}")
    if reply and reply.strip().lower().rstrip(".!") == "approved":
        queue.approve(job)
        st.rerun()
    elif reply:
        st.info("Awaiting explicit approval. Type approved when ready.")
else:
    with st.chat_message("user"):
        st.write("Approved")
    with st.chat_message("assistant"):
        if status == "success":
            message = f"Success. {cell} A5 threshold 1 changed from {old:g} to {new:g} dBm."
            st.success(message)
            if choice == incoming and job not in st.session_state.setdefault("announced", set()):
                st.toast(message, icon="✅")
                st.session_state.announced.add(job)
        else:
            st.progress(min(0.99, max(0.0, (time.time()-change["approved"])/queue.TOTAL_SECONDS)), text=status)
