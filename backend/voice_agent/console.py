"""Sound of the console mode, where a developer talks to the agent without a room."""

import logging
from collections.abc import Sequence
from typing import Any

logger = logging.getLogger(__name__)

# These pass sound between programs, so nobody's voice reaches them
VIRTUAL_DEVICES = (
    "aggregate",
    "blackhole",
    "loopback",
    "microsoft teams",
    "multi-output",
    "soundflower",
    "vb-cable",
    "virtual",
    "zoom",
)


def use_real_microphone(arguments: Sequence[str]) -> None:
    """LiveKit takes the default input of the computer, which can be a virtual device."""
    if "console" not in arguments or any(
        argument.startswith(("--input-device", "--list-devices", "--text"))
        for argument in arguments
    ):
        return
    # Here, because a server has no sound library
    import sounddevice

    devices = list(sounddevice.query_devices())
    default_input, default_output = sounddevice.default.device
    chosen = choose_microphone(devices, default_input, default_output)
    if chosen is None:
        print("No microphone found. Connect one, then start the console again.")
        return
    if chosen != default_input:
        sounddevice.default.device[0] = chosen
    print(f"Microphone: {devices[chosen]['name']}")
    print("For another one, use --list-devices and then --input-device NUMBER.")


def choose_microphone(
    devices: Sequence[dict[str, Any]], default_input: int, default_output: int
) -> int | None:
    """The default input when it is real, then the one of the headset in use."""
    real = [
        index
        for index, device in enumerate(devices)
        if device["max_input_channels"] > 0
        and not any(word in device["name"].lower() for word in VIRTUAL_DEVICES)
    ]
    if default_input in real:
        return default_input
    if 0 <= default_output < len(devices):
        # A headset is listed twice under one name: as microphone and as speaker
        headset = devices[default_output]["name"]
        for index in real:
            if devices[index]["name"] == headset:
                return index
    return real[0] if real else None


def stop_audio() -> None:
    """LiveKit leaves both streams running, and they then call a closed event loop."""
    # Not public, so check this after every update of livekit-agents
    from livekit.agents.cli._legacy import AgentsConsole

    try:
        console = AgentsConsole.get_instance()
        console.set_microphone_enabled(False)
        console.set_speaker_enabled(False)
    except Exception as exc:
        logger.warning("Console audio not stopped", extra={"error": type(exc).__name__})
