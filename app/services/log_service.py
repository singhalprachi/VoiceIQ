# """
# app/services/log_service.py
# Saves conversation logs to local JSON + TXT files in /logs directory
# FIX: unanswered questions now also written to admin_unanswered.json
# """

# import json
# import logging
# from pathlib import Path
# from datetime import datetime

# logger = logging.getLogger(__name__)

# LOGS_DIR       = Path("logs")
# ADMIN_LOG_FILE = Path("logs/admin_unanswered.json")

# LOGS_DIR.mkdir(exist_ok=True)


# # ── Admin unanswered log ──────────────────────────────────────────────────────

# def _save_to_admin_log(
#     session_id: str,
#     phone_number: str,
#     doc_filename: str,
#     unanswered_qs: list,
#     timestamp: str,
# ):
#     """
#     Write unanswered questions to admin_unanswered.json.
#     This is what the admin panel reads from /api/admin/unanswered.
#     FIX: Previously this was NEVER called — that was the bug.
#     """
#     if not unanswered_qs:
#         logger.info("[LOG] No unanswered questions — skipping admin log write.")
#         return

#     existing = []
#     if ADMIN_LOG_FILE.exists():
#         try:
#             existing = json.loads(ADMIN_LOG_FILE.read_text(encoding="utf-8"))
#         except Exception as e:
#             logger.warning(f"[LOG] Could not read admin log: {e}")
#             existing = []

#     existing.append({
#         "session_id": session_id,
#         "phone":      phone_number,
#         "doc_id":     doc_filename,
#         "timestamp":  timestamp,
#         "questions":  [
#             {"question": q["question"], "timestamp": q.get("timestamp", "—")}
#             for q in unanswered_qs
#         ],
#     })

#     ADMIN_LOG_FILE.parent.mkdir(exist_ok=True)
#     ADMIN_LOG_FILE.write_text(
#         json.dumps(existing, indent=2, ensure_ascii=False),
#         encoding="utf-8"
#     )
#     logger.info(f"[LOG] ✅ Admin log updated — {len(unanswered_qs)} unanswered question(s) saved.")


# # ── Main log saver ────────────────────────────────────────────────────────────

# def save_call_log(session_id: str, phone_number: str, doc_filename: str, qa_log: list, unanswered: list = None):
#     """Save full call conversation to JSON + TXT files, and push unanswered to admin panel."""

#     if unanswered is None:
#         unanswered = []

#     timestamp  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
#     date_str   = datetime.now().strftime("%Y-%m-%d")
#     time_str   = datetime.now().strftime("%H-%M-%S")
#     short_id   = session_id[:8].upper()

#     # ── Separate entries ──────────────────────────────────────────────────────
#     answered_qs  = []
#     cached_qs    = []

#     for e in qa_log:
#         try:
#             is_answered = getattr(e, 'answered', True)
#             answer_text = getattr(e, 'answer', '')
#             question    = getattr(e, 'question', '')
#             ts          = getattr(e, 'timestamp', 0)

#             if not is_answered:
#                 continue

#             if str(answer_text).startswith("[CACHED]"):
#                 cached_qs.append({
#                     "question":  question,
#                     "answer":    str(answer_text).replace("[CACHED] ", ""),
#                     "timestamp": datetime.fromtimestamp(ts).strftime("%H:%M:%S") if ts else "—",
#                 })
#             else:
#                 answered_qs.append({
#                     "question":  question,
#                     "answer":    answer_text,
#                     "timestamp": datetime.fromtimestamp(ts).strftime("%H:%M:%S") if ts else "—",
#                 })
#         except Exception as ex:
#             logger.warning(f"[LOG] Skipping entry: {ex}")
#             continue

#     unanswered_qs = []
#     for e in unanswered:
#         try:
#             unanswered_qs.append({
#                 "question":  getattr(e, 'question', str(e)),
#                 "timestamp": datetime.fromtimestamp(getattr(e, 'timestamp', 0)).strftime("%H:%M:%S"),
#             })
#         except Exception:
#             unanswered_qs.append({"question": str(e), "timestamp": "—"})

#     total = len(answered_qs) + len(cached_qs) + len(unanswered_qs)

#     # ── JSON ──────────────────────────────────────────────────────────────────
#     json_data = {
#         "session_id":   session_id,
#         "phone_number": phone_number,
#         "document":     doc_filename,
#         "call_time":    timestamp,
#         "summary": {
#             "total_questions":     total,
#             "answered":            len(answered_qs),
#             "answered_from_cache": len(cached_qs),
#             "unanswered":          len(unanswered_qs),
#         },
#         "answered":            answered_qs,
#         "answered_from_cache": cached_qs,
#         "unanswered":          unanswered_qs,
#     }

#     json_path = LOGS_DIR / f"{date_str}_{time_str}_{short_id}.json"
#     with open(json_path, "w", encoding="utf-8") as f:
#         json.dump(json_data, f, indent=2, ensure_ascii=False)

#     # ── TXT ───────────────────────────────────────────────────────────────────
#     txt_path = LOGS_DIR / f"{date_str}_{time_str}_{short_id}.txt"
#     with open(txt_path, "w", encoding="utf-8") as f:
#         f.write("=" * 60 + "\n")
#         f.write("       VoiceIQ - Call Conversation Log\n")
#         f.write("=" * 60 + "\n")
#         f.write(f"Date       : {timestamp}\n")
#         f.write(f"Phone      : {phone_number}\n")
#         f.write(f"Document   : {doc_filename}\n")
#         f.write(f"Session ID : {session_id}\n")
#         f.write("-" * 60 + "\n")
#         f.write(f"Total      : {total} questions\n")
#         f.write(f"Answered   : {len(answered_qs)}\n")
#         f.write(f"From Cache : {len(cached_qs)}\n")
#         f.write(f"Unanswered : {len(unanswered_qs)}\n")
#         f.write("=" * 60 + "\n\n")

#         if answered_qs:
#             f.write("ANSWERED QUESTIONS\n")
#             f.write("-" * 60 + "\n")
#             for i, e in enumerate(answered_qs, 1):
#                 f.write(f"[{e['timestamp']}] Q{i}: {e['question']}\n")
#                 f.write(f"           A{i}: {e['answer']}\n\n")

#         if cached_qs:
#             f.write("ANSWERED FROM CACHE (repeated questions)\n")
#             f.write("-" * 60 + "\n")
#             for i, e in enumerate(cached_qs, 1):
#                 f.write(f"[{e['timestamp']}] Q{i}: {e['question']}\n")
#                 f.write(f"           A{i}: {e['answer']}\n\n")

#         if unanswered_qs:
#             f.write("UNANSWERED QUESTIONS\n")
#             f.write("-" * 60 + "\n")
#             for i, e in enumerate(unanswered_qs, 1):
#                 f.write(f"[{e['timestamp']}] Q{i}: {e['question']}\n\n")

#         if total == 0:
#             f.write("No questions were asked during this call.\n\n")

#         f.write("=" * 60 + "\n")
#         f.write("        Thank you for using VoiceIQ!\n")
#         f.write("=" * 60 + "\n")

#     logger.info(f"[LOG] Saved: {json_path.name} | {total} questions total")

#     # ── ✅ FIX: Push unanswered to admin panel ────────────────────────────────
#     _save_to_admin_log(
#         session_id    = session_id,
#         phone_number  = phone_number,
#         doc_filename  = doc_filename,
#         unanswered_qs = unanswered_qs,
#         timestamp     = timestamp,
#     )

#     return str(json_path), str(txt_path)


# def list_logs() -> list:
#     files = []
#     for f in sorted(LOGS_DIR.glob("*.json"), reverse=True):
#         try:
#             with open(f, encoding="utf-8") as fp:
#                 data = json.load(fp)
#             files.append({
#                 "filename": f.name,
#                 "call_time": data.get("call_time", ""),
#                 "phone":     data.get("phone_number", ""),
#                 "document":  data.get("document", ""),
#                 "summary":   data.get("summary", {}),
#             })
#         except Exception:
#             pass
#     # The `return files` statement in the `list_logs` function is returning a list of dictionaries
#     # containing information about each log file found in the `LOGS_DIR` directory. Each dictionary
#     # represents a log file and includes details such as the filename, call time, phone number,
#     # document, and summary of the log data extracted from the JSON file. This function is used to
#     # list and retrieve information about the saved log files for further processing or display.
#     return files
"""
app/services/log_service.py
Full Version - Fixed Admin Log sync
"""

import json
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)
LOGS_DIR       = Path("logs")
ADMIN_LOG_FILE = Path("logs/admin_unanswered.json")
LOGS_DIR.mkdir(exist_ok=True)

def _save_to_admin_log(session_id: str, phone_number: str, doc_filename: str, unanswered_qs: list, timestamp: str):
    if not unanswered_qs:
        return

    existing = []
    if ADMIN_LOG_FILE.exists():
        try:
            content = ADMIN_LOG_FILE.read_text(encoding="utf-8").strip()
            if content:
                existing = json.loads(content)
        except Exception as e:
            logger.warning(f"Admin log reset: {e}")
            existing = []

    existing.append({
        "session_id": session_id,
        "phone":      phone_number,
        "doc_id":     doc_filename,
        "timestamp":  timestamp,
        "questions":  unanswered_qs
    })

    ADMIN_LOG_FILE.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")

def save_call_log(session_id: str, phone_number: str, doc_filename: str, qa_log: list, unanswered: list = None):
    if unanswered is None: unanswered = []

    timestamp  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    date_str   = datetime.now().strftime("%Y-%m-%d")
    time_str   = datetime.now().strftime("%H-%M-%S")
    short_id   = session_id[:8].upper()

    answered_qs = []
    cached_qs   = []

    for e in qa_log:
        try:
            question = getattr(e, 'question', '')
            answer = getattr(e, 'answer', '')
            ts = getattr(e, 'timestamp', 0)
            
            entry = {
                "question": question,
                "answer": str(answer).replace("[CACHED] ", ""),
                "timestamp": datetime.fromtimestamp(ts).strftime("%H:%M:%S") if ts else "—"
            }
            if "[CACHED]" in str(answer):
                cached_qs.append(entry)
            else:
                answered_qs.append(entry)
        except: continue

    unanswered_qs = []
    for q in unanswered:
        try:
            unanswered_qs.append({
                "question": getattr(q, 'question', str(q)),
                "timestamp": datetime.now().strftime("%H:%M:%S")
            })
        except: pass

    # --- SAVE JSON ---
    json_data = {
        "session_id": session_id,
        "phone_number": phone_number,
        "document": doc_filename,
        "call_time": timestamp,
        "summary": {
            "total_questions": len(answered_qs) + len(cached_qs) + len(unanswered_qs),
            "answered": len(answered_qs),
            "answered_from_cache": len(cached_qs),
            "unanswered": len(unanswered_qs),
        },
        "answered": answered_qs,
        "answered_from_cache": cached_qs,
        "unanswered": unanswered_qs,
    }

    json_path = LOGS_DIR / f"{date_str}_{time_str}_{short_id}.json"
    json_path.write_text(json.dumps(json_data, indent=2, ensure_ascii=False), encoding="utf-8")

    # --- SAVE TXT (Original format) ---
    txt_path = LOGS_DIR / f"{date_str}_{time_str}_{short_id}.txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(f"Call Log - {timestamp}\n")
        f.write(f"Phone: {phone_number}\n\n")
        for e in answered_qs:
            f.write(f"Q: {e['question']}\nA: {e['answer']}\n\n")

    # Update Admin Log
    _save_to_admin_log(session_id, phone_number, doc_filename, unanswered_qs, timestamp)
    
    return str(json_path), str(txt_path)