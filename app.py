from flask import Flask, render_template, request, jsonify, url_for
import subprocess

app = Flask(__name__)

# -------------------------------------------------------------------
# Server inventory / config
# -------------------------------------------------------------------

SERVER_CONFIG = {
    "Proxmox":      {"host": "XXX.XXX.XXX.XXX", "user": "root",  "password": "yourpassword"},
    "vCenter":      {"host": "XXX.XXX.XXX.XXX", "user": "root",  "password": "yourpassword"},
    "Vyos":         {"host": "XXX.XXX.XXX.XXX",  "user": "root", "password": "yourpassword"},
    "Veeam":        {"host": "XXX.XXX.XXX.XXX", "user": "root", "password": "yourpassword"},
    "Unraid":       {"host": "XXX.XXX.XXX.XXX",  "user": "root", "password": "yourpassword"},
}

SERVER_NAMES = list(SERVER_CONFIG.keys())


# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------

def run_ipmitool(host: str, user: str, password: str, *args: str) -> str:
    """
    Wrapper around ipmitool with lanplus that returns command output as text.
    Raises subprocess.CalledProcessError on failure.
    """
    cmd = ["ipmitool", "-I", "lanplus", "-H", host, "-U", user, "-P", password, *args]
    print("Executing:", " ".join(cmd))
    output = subprocess.check_output(cmd, text=True)
    print("Output:\n", output)
    return output


def get_sensor_list(ipmi_host: str, ipmi_user: str, ipmi_pass: str) -> str:
    """
    Returns 'ipmitool sensor list' output for a given host.
    """
    try:
        return run_ipmitool(ipmi_host, ipmi_user, ipmi_pass, "sensor", "list")
    except subprocess.CalledProcessError as e:
        return f"Error retrieving sensor list:\n{e.output or str(e)}"


def get_sensor_readings(ipmi_host: str, ipmi_user: str, ipmi_pass: str) -> str:
    """
    Returns 'ipmitool sensor' output for a given host.
    """
    try:
        return run_ipmitool(ipmi_host, ipmi_user, ipmi_pass, "sensor")
    except subprocess.CalledProcessError as e:
        return f"Error retrieving sensor readings:\n{e.output or str(e)}"


# -------------------------------------------------------------------
# Routes
# -------------------------------------------------------------------

@app.route("/")
def index():
    # Futuristic loading splash – then redirects to /server_status
    return render_template("loading.html")


@app.route("/server_status")
def server_status():
    # Main selection screen
    return render_template("index.html", server_names=SERVER_NAMES)


@app.route("/action", methods=["POST"])
def perform_action():
    """
    Handles the main form actions:
      1 = Show chassis status
      2 = Power ON
      3 = Power OFF
      4 = Check Sensors (status + sensor list + sensor readings)
    """
    server_choice = request.form.get("server_choice")
    action_choice = request.form.get("action_choice")

    if not server_choice or server_choice not in SERVER_CONFIG:
        return "Invalid server choice.", 400

    cfg = SERVER_CONFIG[server_choice]
    host = cfg["host"]
    user = cfg["user"]
    password = cfg["password"]

    # Defaults for template
    status_output = ""
    sensor_list = ""
    sensor_readings = ""

    try:
        if action_choice == "1":
            # Chassis status only
            status_output = run_ipmitool(host, user, password, "chassis", "status")

        elif action_choice == "2":
            # Power ON: show before & after status
            before = run_ipmitool(host, user, password, "chassis", "status")
            subprocess.run(
                ["ipmitool", "-I", "lanplus", "-H", host, "-U", user, "-P", password,
                 "chassis", "power", "on"],
                check=False,
                text=True
            )
            after = run_ipmitool(host, user, password, "chassis", "status")
            status_output = (
                f"Server {server_choice} power ON requested.\n\n"
                f"Before Power On:\n{before}\n"
                f"\nAfter Power On:\n{after}"
            )

        elif action_choice == "3":
            # Power OFF: show before & after status
            before = run_ipmitool(host, user, password, "chassis", "status")
            subprocess.run(
                ["ipmitool", "-I", "lanplus", "-H", host, "-U", user, "-P", password,
                 "chassis", "power", "off"],
                check=False,
                text=True
            )
            after = run_ipmitool(host, user, password, "chassis", "status")
            status_output = (
                f"Server {server_choice} power OFF requested.\n\n"
                f"Before Power Off:\n{before}\n"
                f"\nAfter Power Off:\n{after}"
            )

        elif action_choice == "4":
            # Sensors: show chassis status + sensor list + sensor readings
            status_output = run_ipmitool(host, user, password, "chassis", "status")
            sensor_list = get_sensor_list(host, user, password)
            sensor_readings = get_sensor_readings(host, user, password)

        else:
            return "Invalid choice. Please select 1, 2, 3, or 4.", 400

        # Render futuristic status page (status.html you already updated)
        return render_template(
            "status.html",
            server_name=server_choice,
            status_output=status_output,
            sensor_list=sensor_list,
            sensor_readings=sensor_readings,
        )

    except subprocess.CalledProcessError as e:
        return f"Error executing ipmitool command:\n{e.output or str(e)}", 500
    except Exception as e:
        return f"An unexpected error occurred: {str(e)}", 500


@app.route("/get_sensor_readings", methods=["POST"])
def get_sensor_readings_route():
    """
    Returns live sensor readings for the selected server in JSON.
    Called by status.html every few seconds via JavaScript fetch().
    """
    try:
        if request.is_json:
            data = request.get_json(silent=True) or {}
            server_choice = data.get("server_choice")
        else:
            server_choice = request.form.get("server_choice")

        if not server_choice or server_choice not in SERVER_CONFIG:
            return jsonify({"error": "Invalid or missing server_choice"}), 400

        cfg = SERVER_CONFIG[server_choice]
        host = cfg["host"]
        user = cfg["user"]
        password = cfg["password"]

        sensor_output = get_sensor_readings(host, user, password)

        return jsonify({"sensor_readings": sensor_output}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# -------------------------------------------------------------------
# Main
# -------------------------------------------------------------------

if __name__ == "__main__":
    # You can change host/port if you want
    app.run(host="0.0.0.0", port=5000, debug=True)
