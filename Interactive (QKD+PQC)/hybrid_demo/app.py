"""
app.py - the live demo server.

Run:    python app.py
Phones: http://<address>:5000/          (join, get a role, send / receive)
Screen: http://<address>:5000/screen    (the page you project)

1- terminal 1 : ngrok http 5000
2- terminal 2 : python app.py
"""
import json
import secrets
import urllib.request


from flask_socketio import SocketIO, emit, join_room
from flask import Flask, render_template, request

from hybrid import run_exchange

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# ---------------- the server's memory ----------------
waiting = None   # the ONE waiting spot: {"sid": ..., "name": ...} or None
sessions = {}    # session id -> {"alice": {...}, "bob": {...}, "eve": False}
players = {}     # phone id (sid) -> {"session": id, "role": "alice"/"bob"}


@app.route("/")
def phone():
    return render_template("phone.html")


def public_url():
    """Ask the ngrok running on this laptop for its public address."""
    try:
        with urllib.request.urlopen(
                "http://127.0.0.1:4040/api/tunnels", timeout=0.5) as reply:
            for tunnel in json.load(reply)["tunnels"]:
                if tunnel["public_url"].startswith("https"):
                    return tunnel["public_url"] + "/"
    except Exception:
        pass
    return ""          # ngrok is not running: the page uses its own address


@app.route("/screen")
def screen():
    return render_template("screen.html", join_url=public_url())


# ---------------- the big screen ----------------
@socketio.on("screen_join")
def screen_join():
    join_room("screen")
    for sid, s in sessions.items():      # redraw pairs if the page is reloaded
        emit("pair_created", pair_info(sid, s))


def pair_info(session_id, s):
    return {"session": session_id,
            "alice": s["alice"]["name"], "bob": s["bob"]["name"]}


# ---------------- matching: the waiting list ----------------
@socketio.on("join")
def join(data):
    global waiting
    me = {"sid": request.sid, "name": (data.get("name") or "Guest")[:20]}

    if request.sid in players or (waiting and waiting["sid"] == request.sid):
        return                                    # already joined

    if waiting is None:                           # spot is empty -> wait
        waiting = me
        emit("waiting")
        return

    # Spot is taken -> make a pair. First to arrive is Alice, newcomer is Bob.
    alice, bob, waiting = waiting, me, None
    session_id = secrets.token_hex(3)
    sessions[session_id] = {"alice": alice, "bob": bob, "eve": False}
    players[alice["sid"]] = {"session": session_id, "role": "alice"}
    players[bob["sid"]] = {"session": session_id, "role": "bob"}

    emit("role", {"role": "alice", "partner": bob["name"]}, to=alice["sid"])
    emit("role", {"role": "bob", "partner": alice["name"]}, to=bob["sid"])
    emit("pair_created", pair_info(session_id, sessions[session_id]), to="screen")


# ---------------- Eve button ----------------
@socketio.on("eve")
def arm_eve():
    player = players.get(request.sid)
    if not player:
        return
    sessions[player["session"]]["eve"] = True     # attack the next exchange
    emit("eve_armed", {"session": player["session"]}, to="screen")
    emit("eve_ready")


# ---------------- Alice presses send ----------------
@socketio.on("send_message")
def send_message(data):
    player = players.get(request.sid)
    if not player or player["role"] != "alice":
        return
    session_id = player["session"]
    s = sessions[session_id]
    message = (data.get("text") or "").strip()[:200]
    if not message:
        return

    if s["eve"]:                                  # Eve taps the quantum channel
        s["eve"] = False
        report = run_exchange(message, eve=True)
        report["session"] = session_id
        emit("exchange", public(report), to="screen")
        if report["status"] == "aborted":
            for p in (s["alice"], s["bob"]):
                emit("eve_detected", {"qber": report["qber"]}, to=p["sid"])
            socketio.sleep(3)                     # let the red alert be seen

    report = run_exchange(message)                # clean run with a fresh key
    report["session"] = session_id
    emit("exchange", public(report), to="screen")
    emit("keys", report["alice_keys"], to=s["alice"]["sid"])   # own phone only
    emit("keys", report["bob_keys"], to=s["bob"]["sid"])
    emit("received", {"text": report["plaintext"], "from": s["alice"]["name"]},
         to=s["bob"]["sid"])
    emit("delivered", to=s["alice"]["sid"])


def public(report):
    """What the big screen may see: no secret message and no full keys."""
    private = ("plaintext", "alice_keys", "bob_keys")
    return {k: v for k, v in report.items() if k not in private}


# ---------------- someone closes the page : when a partner disconnects the connection should end! ----------------
@socketio.on("disconnect")
def disconnect():
    global waiting
    if waiting and waiting["sid"] == request.sid:
        waiting = None
        return
    player = players.pop(request.sid, None)
    if not player:
        return
    s = sessions.pop(player["session"], None)
    if s:
        other = s["bob"] if player["role"] == "alice" else s["alice"]
        players.pop(other["sid"], None)
        emit("partner_left", to=other["sid"])
        emit("pair_removed", {"session": player["session"]}, to="screen")


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, allow_unsafe_werkzeug=True)
