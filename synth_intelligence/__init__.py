# SoundMondo Bridge | Performance planning | source signature: smbridge-intelligence-v1
"""Closed, offline v1 design vocabulary. No device or file format adapter."""

VERSION = "performance/1"
MODELS = {"MONTAGE M": "M-QG-B0", "MODX": "MODX-RM-C0"}
CONTROLS = ("super_knob", "mod_wheel", "ribbon", "switch_1", "switch_2",
            "pitch_bend", "sustain", "foot_1", "foot_2", "assign_knob")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, keys, where):
    require(type(obj) is dict and set(obj) == set(keys.split()),
            f"{where} requires exactly {keys}")


def label(value, where):
    require(type(value) is str and value.strip(), f"Missing {where}")


def integer(value, low, high, where):
    require(type(value) is int and low <= value <= high,
            f"{where} requires an integer in {low}..{high}")


def items(value, low, high, where):
    require(type(value) is list and low <= len(value) <= high,
            f"{where} needs {low}..{high} entries")
    return value


def evidence(obj):
    status = obj["status"]
    require(status in ("proposed", "programmed", "verified"), "Unknown status")
    if status == "proposed":
        require(obj["evidence"] is None, "Proposal cannot claim implementation")
        return
    proof = obj["evidence"]
    fields(proof, "source version readback audition", "Evidence")
    for key in ("source", "version", "readback"):
        label(proof[key], key)
    if status == "verified":
        label(proof["audition"], "hardware audition")
    else:
        require(proof["audition"] is None, "Review hardware result separately")


def engine(settings, model):
    require(type(settings) is dict, "Expected engine object")
    kind = settings.get("type")
    if kind == "AWM2":
        fields(settings, "type elements bank", kind)
        integer(settings["elements"], 1, 128 if model == "MONTAGE M" else 8, "Elements")
        require(settings["bank"] in ("preset", "user"), "Unknown waveform pool")
    elif kind == "FM-X":
        fields(settings, "type algorithm operators", kind)
        integer(settings["algorithm"], 1, 88, "Algorithm")
        integer(settings["operators"], 8, 8, "Operator slots")
    elif kind == "AN-X" and model == "MONTAGE M":
        fields(settings, "type oscillators noise", kind)
        integer(settings["oscillators"], 1, 3, "Active oscillators")
        require(type(settings["noise"]) is bool, "Expected noise switch")
    else:
        raise ValueError("Unsupported engine for model")


def check_calibration(part):
    calibration = part["calibration"]
    fields(calibration, "note velocities output controllers", "Calibration protocol")
    integer(calibration["note"], 0, 127, "Comparison note")
    strikes = items(calibration["velocities"], 3, 3, "Soft, medium and hard strikes")
    for velocity in strikes:
        integer(velocity, 1, 127, "Comparison velocity")
    require(strikes[0] < strikes[1] < strikes[2], "Expected increasing strikes")
    for key in ("output", "controllers"):
        label(calibration[key], key)

    require(part["notes"][0] <= calibration["note"] <= part["notes"][1]
            and part["velocities"][0] <= strikes[0]
            and strikes[-1] <= part["velocities"][1],
            "Calibration must reach the Part")


def validate(manifest):
    """Raise ValueError on invalid JSON-shaped data. Return no authorization token."""
    fields(manifest, "schema model reference common parts controls scenes dependencies", "Plan")
    require(manifest["schema"] == VERSION, "Unknown schema")
    model = manifest["model"]
    require(type(model) is str and model in MODELS and
            manifest["reference"] == MODELS[model], "Unknown model or reference")
    common = manifest["common"]
    fields(common, "name revision brief headroom_db polyphony_test portamento", "Common")
    for key in ("name", "revision", "brief", "polyphony_test"):
        label(common[key], key)
    integer(common["headroom_db"], 1, 24, "Target headroom")
    require(type(common["portamento"]) is bool, "Expected Common portamento switch")

    dependencies = {}
    for dep in items(manifest["dependencies"], 1, 16, "Dependencies"):
        fields(dep, "id kind", "Dependency")
        label(dep["id"], "dependency ID")
        require(dep["id"] not in dependencies, "Duplicate dependency")
        require(dep["kind"] in ("stock", "authorized_user"), "Unknown dependency kind")
        dependencies[dep["id"]] = dep["kind"]

    ids, used, playable = set(), set(), set()
    glide = False
    for part in items(manifest["parts"], 1, 16, "Parts"):
        fields(part, "id role keyboard engine notes velocities response envelope volume "
               "reference glide_reason calibration", "Part")
        number = part["id"]
        integer(number, 1, 16, "Part")
        require(number not in ids, "Duplicate Part")
        ids.add(number)
        require(type(part["keyboard"]) is bool, "Expected Keyboard Control switch")
        if part["keyboard"]:
            require(number <= 8, "Keyboard Control limited to Parts 1–8")
            playable.add(number)
        label(part["role"], "Part role")
        engine(part["engine"], model)
        for key, minimum in (("notes", 0), ("velocities", 1)):
            lo, hi = items(part[key], 2, 2, key)
            integer(lo, minimum, 127, key)
            integer(hi, lo, 127, key)
        check_calibration(part)
        require(part["response"] in ("dynamic", "gentle", "fixed"), "Unknown response")
        env = part["envelope"]
        fields(env, "attack_ms release_ms", "Amplitude envelope")
        for key in env:
            integer(env[key], 0, 30000, key)
        integer(part["volume"], 0, 127, "Part volume")
        ref = part["reference"]
        label(ref, "gain reference")
        require(ref in dependencies, "Missing gain reference")
        if part["engine"].get("bank") == "user":
            require(dependencies[ref] == "authorized_user", "User waveform needs user reference")
        used.add(ref)
        if part["glide_reason"] is not None:
            label(part["glide_reason"], "intentional glide reason")
            glide = True
    require(playable and used == set(dependencies), "Need playable Part and exact dependencies")
    require(common["portamento"] == glide, "Common and intentional Part glide must agree")

    controls = manifest["controls"]
    fields(controls, " ".join(CONTROLS), "Control map")
    for key, route in controls.items():
        if route is None:
            require(key != "super_knob", "Required Super Knob flow")
            continue
        require(key != "ribbon" or model == "MONTAGE M", "No onboard MODX ribbon")
        fields(route, "status evidence part destination purpose curve start low mid high", key)
        evidence(route)
        integer(route["part"], 1, 16, "Target Part")
        require(route["part"] in ids, "Missing target Part")
        require(route["destination"] in ("volume", "brightness", "pitch", "hold", "vibrato"),
                "Unknown design destination")
        require(route["curve"] in ("linear", "inverse", "switch"), "Unknown curve")
        integer(route["start"], 0, 100, "Rest percent")
        for name in ("purpose", "low", "mid", "high"):
            label(route[name], name)
    seen = set()
    for scene in items(manifest["scenes"], 0, 8, "Scenes"):
        fields(scene, "id name super_percent status evidence", "Scene")
        integer(scene["id"], 1, 8, "Scene")
        require(scene["id"] not in seen, "Duplicate scene")
        seen.add(scene["id"])
        label(scene["name"], "scene name")
        integer(scene["super_percent"], 0, 100, "Scene Super Knob percent")
        evidence(scene)
